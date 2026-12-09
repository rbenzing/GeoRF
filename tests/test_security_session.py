# SPDX-License-Identifier: Apache-2.0
"""Custom session: record protection, parsing, fragmentation and the in-process handshake.

Nothing in this file needs the OpenSSL command-line tool.
"""

import copy
import pickle
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np
from cryptography.exceptions import InvalidSignature, InvalidTag

from georf.security import session
from georf.security.session import Session, fragments, handshake, iq_link, pack, reassemble, unpack


class RecordTests(unittest.TestCase):
    def pair(self):
        return Session(b"x" * 32, b"transcript", True), Session(b"x" * 32, b"transcript", False)

    def test_seal_open_replay_and_tamper(self):
        a, b = self.pair()
        record = a.seal(b"hello")
        self.assertEqual(b.open(record), b"hello")
        with self.assertRaises(ValueError):
            b.open(record)
        record = a.seal(b"new")
        with self.assertRaises(InvalidTag):
            b.open(record[:-1] + bytes([record[-1] ^ 1]))
        self.assertEqual(b.open(record), b"new")
        self.assertEqual(a.open(b.seal(b"ack")), b"ack")
        with self.assertRaises(ValueError):
            a.seal(bytes(session.MAX_RECORD + 1))

    def test_state_does_not_advance_on_failure(self):
        a, b = self.pair()
        one, two = a.seal(b"first"), a.seal(b"second")
        with self.assertRaises(ValueError):
            b.open(two)
        with self.assertRaises(InvalidTag):
            b.open(one[:-1] + bytes([one[-1] ^ 1]))
        self.assertEqual(b.recv_seq, 0)
        self.assertEqual(b.open(one), b"first")
        self.assertEqual(b.open(two), b"second")

    def test_state_cannot_be_duplicated(self):
        a, _ = self.pair()
        for duplicate in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                duplicate(a)

    def test_record_limit_follows_tls_guidance(self):
        # Finding D2: RFC 8446 section 5.5 allows about 2^24.5 full-size AES-GCM records.
        self.assertLessEqual(session.RECORD_LIMIT, 2**24.5)
        a, b = self.pair()
        a.send_seq = session.RECORD_LIMIT
        with self.assertRaises(ValueError):
            a.seal(b"a")
        b.recv_seq = session.RECORD_LIMIT
        with self.assertRaises(ValueError):
            b.open(session.RECORD_LIMIT.to_bytes(8, "big") + bytes(16))

    def test_directions_use_different_keys(self):
        a, b = self.pair()
        self.assertNotEqual(a.tx, a.rx)
        self.assertEqual((a.tx, a.rx), (b.rx, b.tx))
        self.assertEqual(len(a.sid), 48)

    def test_concurrent_senders_get_unique_sequence_numbers(self):
        a, b = self.pair()
        with ThreadPoolExecutor(max_workers=8) as pool:
            records = list(pool.map(a.seal, [b"m"] * 128))
        self.assertEqual(len({r[:8] for r in records}), 128)
        for record in sorted(records):
            self.assertEqual(b.open(record), b"m")

    def test_invalid_material(self):
        for secret, transcript in ((b"short", b"t"), (b"x" * 32, b""), ("x" * 32, b"t")):
            with self.assertRaises(ValueError):
                Session(secret, transcript, True)


class ParsingTests(unittest.TestCase):
    def test_fragments(self):
        for data in (bytes(range(256)) * 13, b"Z" * 1025):
            parts = fragments(data)
            self.assertEqual(reassemble(parts[::-1]), data)
            for bad in (parts[:-1], [*parts, parts[0]], [*parts[:-1], parts[-1][:-1]], [b""], []):
                with self.assertRaises(ValueError):
                    reassemble(bad)

    def test_pack_unpack(self):
        self.assertEqual(unpack(pack(b"", b"abc", b"123"), 3), [b"", b"abc", b"123"])
        with self.assertRaises(ValueError):
            unpack(pack(b"a") + b"x", 1)
        rng = np.random.default_rng(121)
        for _ in range(500):
            with self.assertRaises(ValueError):
                unpack(rng.bytes(int(rng.integers(0, 100))), 3)


class HandshakeTests(unittest.TestCase):
    def test_context_names_the_algorithms(self):
        self.assertIn(b"ML-KEM-1024/ML-DSA-87/AES-256-GCM", session.CONTEXT)

    def test_direct_link(self):
        a, b = handshake(lambda data: data)
        self.assertEqual(b.open(a.seal(b"hello")), b"hello")
        self.assertEqual(a.open(b.seal(b"ack")), b"ack")
        self.assertEqual(a.sid, b.sid)

    def test_each_handshake_derives_fresh_keys(self):
        a, _ = handshake(lambda data: data)
        c, _ = handshake(lambda data: data)
        self.assertNotEqual(a.tx, c.tx)

    def test_over_the_simulated_modem(self):
        for profile in ("v2", "v5", "v6"):
            link = iq_link(profile)
            a, b = handshake(link)
            self.assertEqual(b.open(link(a.seal(b"over IQ"))), b"over IQ")
            self.assertEqual(a.open(link(b.seal(b"ack"))), b"ack")

    def test_tampered_messages_are_rejected(self):
        for target in (2, 3):
            count = 0

            def link(message, target=target):
                nonlocal count
                count += 1
                return message[:-1] + bytes([message[-1] ^ 1]) if count == target else message

            with self.subTest(message=target), self.assertRaises(InvalidSignature):
                handshake(link)

    def test_substituted_identity_or_challenge_is_rejected(self):
        with self.assertRaises(ValueError):
            handshake(lambda data: data[:31] if len(data) == 32 else data)

    def test_no_key_material_touches_the_filesystem(self):
        # Finding D3: the handshake must not write keys or shared secrets to disk.
        written = []
        original = Path.write_bytes

        def record(self, data):
            written.append(self)
            return original(self, data)

        with (
            patch.object(Path, "write_bytes", record),
            patch("tempfile.TemporaryDirectory", side_effect=AssertionError("temp directory used")),
            patch("subprocess.run", side_effect=AssertionError("subprocess used")),
        ):
            handshake(lambda data: data)
        self.assertEqual(written, [])


if __name__ == "__main__":
    unittest.main()
