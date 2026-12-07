# SPDX-License-Identifier: Apache-2.0
"""Experimental mutually authenticated post-quantum handshake and ordered AEAD records.

Laboratory code. It is not a standardized or reviewed protocol and must not be
deployed. All cryptography runs in process through the `cryptography` package
(ML-KEM-1024, ML-DSA-87, HKDF-SHA-384, AES-256-GCM); no key or shared secret is
written to disk. `handshake` plays both parties in one process to exercise the
message flow over a link; real peers would each hold only their own keys.
"""

import hashlib
import os
import struct
import threading
from collections.abc import Callable

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .. import phy
from ..phy.channel import simulate

CONTEXT = b"GeoRF-PQ/3/ML-KEM-1024/ML-DSA-87/AES-256-GCM"
# Records per direction under one key. RFC 8446 section 5.5 allows about 2^24.5
# full-size (16 KiB) AES-GCM records; records here are at most 8 KiB. There is
# no rekey: at the limit the session refuses and a new handshake is required.
RECORD_LIMIT = 2**24
MAX_RECORD = 8192
FRAGMENT = 512
MAX_MESSAGE = 32768
KEM_CIPHERTEXT_BYTES = 1568  # ML-KEM-1024, FIPS 203

Link = Callable[[bytes], bytes]


def pack(*parts: bytes) -> bytes:
    return b"".join(struct.pack(">I", len(p)) + p for p in parts)


def unpack(raw: bytes, count: int) -> list[bytes]:
    if len(raw) > MAX_MESSAGE:
        raise ValueError("message too large")
    parts = []
    i = 0
    for _ in range(count):
        if i + 4 > len(raw):
            raise ValueError("truncated field")
        size = struct.unpack(">I", raw[i : i + 4])[0]
        i += 4
        if i + size > len(raw):
            raise ValueError("truncated value")
        parts.append(raw[i : i + size])
        i += size
    if i != len(raw):
        raise ValueError("trailing bytes")
    return parts


def fragments(data: bytes) -> list[bytes]:
    if not 0 < len(data) <= MAX_MESSAGE:
        raise ValueError("invalid message size")
    count = (len(data) + FRAGMENT - 1) // FRAGMENT
    message_id = os.urandom(8)
    return [
        message_id + struct.pack(">HHI", i, count, len(data)) + data[i * FRAGMENT : (i + 1) * FRAGMENT]
        for i in range(count)
    ]


def reassemble(parts: list[bytes]) -> bytes:
    if not parts or len(parts) > MAX_MESSAGE // FRAGMENT:
        raise ValueError("fragment count")
    seen: dict[int, bytes] = {}
    first = None
    for fragment in parts:
        if len(fragment) < 16:
            raise ValueError("fragment truncated")
        i, n, total = struct.unpack(">HHI", fragment[8:16])
        meta = (fragment[:8], n, total)
        if first is None:
            first = meta
        if (
            meta != first
            or not 0 < total <= MAX_MESSAGE
            or n != (total + FRAGMENT - 1) // FRAGMENT
            or i >= n
            or i in seen
            or len(fragment[16:]) != min(FRAGMENT, total - i * FRAGMENT)
        ):
            raise ValueError("invalid fragment")
        seen[i] = fragment[16:]
    if len(seen) != first[1]:
        raise ValueError("missing fragment")
    return b"".join(seen[i] for i in range(first[1]))


class Session:
    """One direction pair of AES-256-GCM record keys with strict in-order delivery.

    The 96-bit nonce is a 4-byte per-direction fixed field followed by the
    8-byte record sequence number, the deterministic construction of SP 800-38D.
    """

    def __init__(self, secret: bytes, transcript: bytes, initiator: bool):
        if (
            not isinstance(secret, bytes)
            or len(secret) != 32
            or not isinstance(transcript, bytes)
            or not transcript
        ):
            raise ValueError("invalid session material")
        self._send_lock = threading.Lock()
        self._recv_lock = threading.Lock()
        self.sid = hashlib.sha384(transcript).digest()
        material = HKDF(algorithm=hashes.SHA384(), length=72, salt=self.sid, info=CONTEXT).derive(secret)
        first, second = material[:36], material[36:]
        self.tx, self.rx = (first, second) if initiator else (second, first)
        self.send_seq = self.recv_seq = 0

    def __copy__(self):
        raise TypeError("session state cannot be copied")

    def __deepcopy__(self, memo):
        raise TypeError("session state cannot be copied")

    def __reduce_ex__(self, protocol):
        raise TypeError("session state cannot be serialized")

    def seal(self, data: bytes) -> bytes:
        with self._send_lock:
            if not isinstance(data, bytes):
                raise ValueError("invalid payload")
            if len(data) > MAX_RECORD or self.send_seq >= RECORD_LIMIT:
                raise ValueError("record limit; new handshake required")
            seq = self.send_seq.to_bytes(8, "big")
            ciphertext = AESGCM(self.tx[:32]).encrypt(self.tx[32:] + seq, data, self.sid + seq)
            self.send_seq += 1
            return seq + ciphertext

    def open(self, record: bytes) -> bytes:
        with self._recv_lock:
            if not isinstance(record, bytes):
                raise ValueError("invalid record type")
            if not 24 <= len(record) <= MAX_RECORD + 24:
                raise ValueError("invalid record")
            seq = record[:8]
            number = int.from_bytes(seq, "big")
            if number != self.recv_seq or number >= RECORD_LIMIT:
                raise ValueError("replay, reorder or record limit")
            plaintext = AESGCM(self.rx[:32]).decrypt(self.rx[32:] + seq, record[8:], self.sid + seq)
            self.recv_seq += 1
            return plaintext


def iq_link(profile: str = phy.DEFAULT_PROFILE, es_n0_db: float = 23.0) -> Link:
    """A link that carries each message through the simulated modem in 512-byte fragments."""

    def link(data: bytes) -> bytes:
        return reassemble(
            [
                phy.decode(simulate(phy.encode(fragment, profile), es_n0_db, seed=i + 1), profile)
                for i, fragment in enumerate(fragments(data))
            ]
        )

    return link


def handshake(link: Link | None = None) -> tuple[Session, Session]:
    """Run the three-message handshake over `link`; return (initiator, responder) sessions.

    Identities are generated here and treated as pre-provisioned. A corrupted
    message raises cryptography.exceptions.InvalidSignature or ValueError.
    """
    link = link or iq_link()
    initiator_key = mldsa.MLDSA87PrivateKey.generate()
    responder_key = mldsa.MLDSA87PrivateKey.generate()
    ephemeral = mlkem.MLKEM1024PrivateKey.generate()
    initiator_public = initiator_key.public_key().public_bytes_raw()
    responder_public = responder_key.public_key().public_bytes_raw()
    ephemeral_public = ephemeral.public_key().public_bytes_raw()

    challenge = os.urandom(32)
    received_challenge = link(challenge)
    if len(received_challenge) != 32:
        raise ValueError("challenge length")
    offer = pack(CONTEXT, received_challenge, initiator_public, responder_public, ephemeral_public)
    offer_signature = responder_key.sign(offer)

    seen_offer, seen_signature = unpack(link(pack(offer, offer_signature)), 2)
    mldsa.MLDSA87PublicKey.from_public_bytes(responder_public).verify(seen_signature, seen_offer)
    context, echoed, initiator_id, responder_id, kem_public = unpack(seen_offer, 5)
    if (context, echoed, initiator_id, responder_id) != (
        CONTEXT,
        challenge,
        initiator_public,
        responder_public,
    ):
        raise ValueError("offer mismatch")
    initiator_secret, ciphertext = mlkem.MLKEM1024PublicKey.from_public_bytes(kem_public).encapsulate()
    response = pack(seen_offer, seen_signature, ciphertext)
    response_signature = initiator_key.sign(response)

    seen_ciphertext, seen_response_signature = unpack(link(pack(ciphertext, response_signature)), 2)
    seen_response = pack(offer, offer_signature, seen_ciphertext)
    mldsa.MLDSA87PublicKey.from_public_bytes(initiator_public).verify(seen_response_signature, seen_response)
    if len(seen_ciphertext) != KEM_CIPHERTEXT_BYTES:
        raise ValueError("KEM size")
    responder_secret = ephemeral.decapsulate(seen_ciphertext)

    initiator = Session(initiator_secret, pack(response, response_signature), True)
    responder = Session(responder_secret, pack(seen_response, seen_response_signature), False)
    if responder.open(link(initiator.seal(b"initiator confirmation"))) != b"initiator confirmation":
        raise ValueError("key confirmation")
    if initiator.open(link(responder.seal(b"responder confirmation"))) != b"responder confirmation":
        raise ValueError("key confirmation")
    return initiator, responder
