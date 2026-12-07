"""Opt-in selected-codebook IQ file profile. No automatic downgrade or negotiation."""
from . import phy2
from .selection import book
MAGIC=b'GR3\x01'

def encode(data):return phy2._encode(data,book(),MAGIC)
def decode(iq):return phy2._decode(iq,book(),MAGIC)
