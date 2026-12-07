"""Exact constant-envelope byte decoding with symbol-metric factorization.
Public wire profile unchanged; no secret or location-dependent mapping.
"""
from functools import lru_cache
import numpy as np
from .glued import GluedCode
from .shape_profile import IDS, MULTIPLIERS

@lru_cache(maxsize=1)
def labels():
    w=(GluedCode(affine=True).words[list(IDS)]*np.array(MULTIPLIERS))%5
    w.flags.writeable=False
    return w

def decode(received, h=1, batch=128):
    """Return byte indices under equal-variance complex Gaussian noise.
    h is the known per-symbol complex channel, not an estimate. First tie wins.
    """
    y=np.asarray(received,dtype=np.complex128)
    if y.ndim!=2 or y.shape[1]!=15 or not np.isfinite(y).all():
        raise ValueError('expected finite Nx15 samples')
    h=np.broadcast_to(np.asarray(h,dtype=complex),y.shape)
    if not np.isfinite(h).all() or type(batch) is not int or not 1<=batch<=1024:
        raise ValueError('invalid channel or batch')
    result=np.empty(len(y),dtype=np.int64); lab=labels()
    alphabet=np.exp(2j*np.pi*np.arange(5)/5)
    for i in range(0,len(y),batch):
        z=y[i:i+batch]*h[i:i+batch].conj()
        metric=(z[:,:,None]*alphabet.conj()).real
        score=np.zeros((len(z),256))
        for j in range(15): score+=metric[:,j,lab[:,j]]
        result[i:i+len(z)]=score.argmax(axis=1)
    return result
