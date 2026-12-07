# SPDX-License-Identifier: Apache-2.0
"""Bounded record framing for an already authenticated, confidential byte stream.

The framing provides NO authentication or confidentiality. The caller must
establish and verify TLS first and supply timeouts and lifecycle policy.
"""

import struct

from .geopnt import HEADER, MAX_PAYLOAD, Context, pack, unpack

_MAX_RECORD = MAX_PAYLOAD + HEADER.size


def _read(stream, count: int) -> bytes:
    data = bytearray()
    while len(data) < count:
        chunk = stream.recv(count - len(data))
        if not chunk:
            raise EOFError("incomplete record")
        data.extend(chunk)
    return bytes(data)


def send(stream, payload: bytes, context: Context | None = None) -> None:
    raw = pack(payload, context)
    stream.sendall(struct.pack(">I", len(raw)) + raw)


def receive(stream) -> tuple[Context, bytes]:
    length = struct.unpack(">I", _read(stream, 4))[0]
    if not HEADER.size <= length <= _MAX_RECORD:
        raise ValueError("invalid record length; close stream")
    return unpack(_read(stream, length))
