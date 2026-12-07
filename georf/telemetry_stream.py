"""Bounded record framing for an already authenticated, confidential byte stream.
Caller must establish and verify TLS and supply timeout/lifecycle policy.
The framing itself provides NO authentication or confidentiality.
"""
import struct
from .geopnt import pack, unpack, Context, MAX_PAYLOAD, _HEADER

_MAX=MAX_PAYLOAD+_HEADER.size

def _read(stream,n):
    data=bytearray()
    while len(data)<n:
        chunk=stream.recv(n-len(data))
        if not chunk: raise EOFError('incomplete record')
        data.extend(chunk)
    return bytes(data)

def send(stream,payload,context=Context()):
    raw=pack(payload,context)
    stream.sendall(struct.pack('>I',len(raw))+raw)

def receive(stream):
    length=struct.unpack('>I',_read(stream,4))[0]
    if not _HEADER.size<=length<=_MAX: raise ValueError('invalid record length; close stream')
    return unpack(_read(stream,length))
