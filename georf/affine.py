"""Finite Heisenberg–Weyl reference; no cryptographic or RF gain claim.
This finite representation is inspired by the real affine Heisenberg group,
not a consequence of the real crystallographic classification theorem.
"""
import json
from pathlib import Path
import numpy as np
from .codes import generators, codebook
from .benchmark import constellation, ml


def weyl(x, a, b, c=0):
    """W(a,b,c) = omega**c M_b T_a, on the final array axis."""
    x = np.asarray(x, dtype=complex)
    if x.ndim == 0 or x.shape[-1] == 0:
        raise ValueError('nonempty vector required')
    n = x.shape[-1]
    return np.roll(x, a % n, axis=-1) * np.exp(2j*np.pi*((b*np.arange(n)+c)%n)/n)


def compose(g, h, n):
    a,b,c = g; d,e,f = h
    return ((a+d)%n,(b+e)%n,(c+f-a*e)%n)


def experiment(seed=412, frames=2048):
    rng=np.random.default_rng(seed); n=39
    x=rng.normal(size=n)+1j*rng.normal(size=n)
    errors=[]
    for _ in range(128):
        g,h=rng.integers(0,n,(2,3))
        errors.append(float(np.max(abs(weyl(weyl(x,*h),*g)-weyl(x,*compose(g,h,n))))))
    book=constellation()[codebook(generators()['nested_geometry'])[1]]
    rotated=weyl(book,5,7,1)
    ids=rng.integers(0,len(book),frames)
    noise=1.4*(rng.normal(size=(frames,n))+1j*rng.normal(size=(frames,n)))
    plain=ml(book[ids]+noise,book)
    transformed=ml(weyl(book[ids]+noise,5,7,1),rotated)
    result={'dimension':n,'group_law_trials':len(errors),'max_group_law_error':max(errors),
            'energy_max_error':float(np.max(abs(np.sum(abs(book)**2,axis=1)-np.sum(abs(rotated)**2,axis=1)))),
            'awgn_coupled_frames':frames,'decision_agreement':int(np.sum(plain==transformed)),
            'original_block_errors':int(np.sum(plain!=ids)), 'transformed_block_errors':int(np.sum(transformed!=ids)),
            'scope':'Unitary coordinate transformation with coupled AWGN and known transform; not a full OTFS modem or performance improvement.'}
    assert result['max_group_law_error']<1e-10 and result['decision_agreement']==frames
    return result

if __name__=='__main__':
    result=experiment();Path('research/affine.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
