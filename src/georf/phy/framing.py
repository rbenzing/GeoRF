# SPDX-License-Identifier: Apache-2.0
"""Byte-level frame formats. The CRC detects accidental corruption only.

No format authenticates anything; use the authenticated session or TLS for
integrity against an adversary.

A framing builds the bytes of a frame and parses them back. `parse` takes two
readers from the demodulator: `read(count)` gives decided bytes and
`read_soft(count)` gives the likelihood of every byte value, which only a
soft-decision outer code uses.
"""

import zlib
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..coding import nbldpc
from ..coding.rs import ReedSolomon

MAX_PAYLOAD = 16384
Reader = Callable[[int], bytes]
SoftReader = Callable[[int], np.ndarray]


def _length(header: bytes) -> int:
    n = int.from_bytes(header[-4:], "big")
    if n > MAX_PAYLOAD:
        raise ValueError("invalid length")
    return n


@dataclass(frozen=True)
class CrcFraming:
    """Profiles v1 to v4: magic, 4-byte length, payload, CRC-32 over all of it.

    The header has no protection of its own. Kept for the frozen profiles.
    """

    magic: bytes
    rate = 1.0  # outer-code rate for long frames

    @property
    def max_frame_bytes(self) -> int:
        return len(self.magic) + 4 + MAX_PAYLOAD + 4

    def build(self, payload: bytes) -> bytes:
        body = self.magic + len(payload).to_bytes(4, "big") + payload
        return body + zlib.crc32(body).to_bytes(4, "big")

    def parse(self, read: Reader, read_soft: SoftReader | None = None) -> bytes:
        header = read(len(self.magic) + 4)
        if header[: len(self.magic)] != self.magic:
            raise ValueError("profile mismatch")
        rest = read(_length(header) + 4)
        if zlib.crc32(header + rest[:-4]) != int.from_bytes(rest[-4:], "big"):
            raise ValueError("CRC failed")
        return rest[:-4]


@dataclass(frozen=True)
class ConcatenatedFraming:
    """Profile v5: Reed-Solomon outer code over the byte-wise inner code.

    The header (magic and length) is its own shortened RS codeword, so it is
    protected more strongly than the payload and checked before it is used.
    The payload and its CRC-32 follow in RS(255, 255 - parity) codewords; the
    last one is shortened.
    """

    magic: bytes
    parity: int = 32

    @property
    def rate(self) -> float:
        return (255 - self.parity) / 255

    @property
    def max_frame_bytes(self) -> int:
        step = 255 - self.parity
        blocks = -(-(MAX_PAYLOAD + 4) // step)
        return len(self.magic) + 4 + self.parity + MAX_PAYLOAD + 4 + blocks * self.parity

    def build(self, payload: bytes) -> bytes:
        rs = ReedSolomon(self.parity)
        header = self.magic + len(payload).to_bytes(4, "big")
        stream = payload + zlib.crc32(header + payload).to_bytes(4, "big")
        step = rs.max_message
        return rs.encode(header) + b"".join(
            rs.encode(stream[i : i + step]) for i in range(0, len(stream), step)
        )

    def parse(self, read: Reader, read_soft: SoftReader | None = None) -> bytes:
        rs = ReedSolomon(self.parity)
        header = rs.decode(read(len(self.magic) + 4 + self.parity))
        if header[: len(self.magic)] != self.magic:
            raise ValueError("profile mismatch")
        total = _length(header) + 4
        step = rs.max_message
        stream = b"".join(rs.decode(read(min(step, total - i) + self.parity)) for i in range(0, total, step))
        if zlib.crc32(header + stream[:-4]) != int.from_bytes(stream[-4:], "big"):
            raise ValueError("CRC failed")
        return stream[:-4]


@dataclass(frozen=True)
class LdpcFraming:
    """Profile v6: a soft-decision LDPC outer code over GF(256).

    The header (magic and length) is a codeword of its own, at the low rate
    the code gives short blocks; it is decoded and its magic checked before
    the length is used. The payload and its CRC-32 are split into blocks of
    nearly equal size, at most `block` bytes each, and every block is a
    codeword of the `nbldpc` code for its size. Nothing is decided from hard
    decisions.
    """

    magic: bytes
    block: int = 1028  # a 1 KiB payload and its CRC fit in one block
    rate = nbldpc.RATE

    def _blocks(self, total: int) -> list[int]:
        count = -(-total // self.block)
        size, larger = divmod(total, count)
        return [size + 1] * larger + [size] * (count - larger)

    @property
    def max_frame_bytes(self) -> int:
        sizes = [len(self.magic) + 4, *self._blocks(MAX_PAYLOAD + 4)]
        return sum(k + nbldpc.checks(k) for k in sizes)

    def build(self, payload: bytes) -> bytes:
        header = self.magic + len(payload).to_bytes(4, "big")
        stream = payload + zlib.crc32(header + payload).to_bytes(4, "big")
        frame = [nbldpc.encode(header)]
        start = 0
        for k in self._blocks(len(stream)):
            frame.append(nbldpc.encode(stream[start : start + k]))
            start += k
        return b"".join(frame)

    def parse(self, read: Reader, read_soft: SoftReader | None = None) -> bytes:
        if read_soft is None:
            raise ValueError("this frame format needs soft decisions")

        def block(k: int) -> bytes:
            return nbldpc.decode(k, read_soft(k + nbldpc.checks(k)))

        header = block(len(self.magic) + 4)
        if header[: len(self.magic)] != self.magic:
            raise ValueError("profile mismatch")
        stream = b"".join(block(k) for k in self._blocks(_length(header) + 4))
        if zlib.crc32(header + stream[:-4]) != int.from_bytes(stream[-4:], "big"):
            raise ValueError("CRC failed")
        return stream[:-4]
