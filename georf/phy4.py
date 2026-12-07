"""Opt-in jointly shaped byte codebook; explicit version, no negotiation."""
from . import phy2
from .shaping import book
MAGIC=b'GR4\x01'

def encode(data):return phy2._encode(data,book(),MAGIC)
def decode(iq,*,structured=False):
    if structured:
        from .structured import decode as decide
        return phy2._decode(iq,book(),MAGIC,decision=decide)
    return phy2._decode(iq,book(),MAGIC)
