"""Bounded file-based IQ exchange for offline laboratory interoperability."""
from pathlib import Path
import numpy as np
from . import phy,phy4

def write_frame(path,payload):
    if type(payload) is not bytes: raise ValueError('bytes required')
    p=Path(path)
    data=np.asarray(phy4.encode(payload),dtype='<c8')
    # Exclusive creation avoids destroying existing captures.
    with p.open('xb') as f: data.tofile(f)

def read_frame(path):
    return phy4.decode(phy.load_iq(path))
