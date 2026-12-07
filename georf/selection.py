"""Deterministic finite codebook selection for offline coded-modulation research.
The nonlinear byte subcode preserves parent fiber identities, not linearity.
"""
from functools import lru_cache
import numpy as np
from .glued import GluedCode
from .delay import ml_channel
from .polar_ref import books as prior_books

@lru_cache(maxsize=1)
def selected_ids():
    words=GluedCode(affine=True).words
    # Integer approximations to squared chord lengths; fixed tie rule portable.
    chord=np.array([0,1381966,3618034,3618034,1381966],dtype=np.int64)
    nearest=np.full(len(words),np.iinfo(np.int64).max,dtype=np.int64)
    ids=[]; idx=0
    for _ in range(256):
        ids.append(idx)
        d=chord[(words-words[idx])%5].sum(axis=1)
        nearest=np.minimum(nearest,d); nearest[ids]=-1
        idx=int(nearest.argmax())
    return tuple(ids)

@lru_cache(maxsize=1)
def book():
    out=GluedCode(affine=True).book[list(selected_ids())];out.flags.writeable=False
    return out

def distances(b):
    d=np.sum(abs(b[:,None,:]-b[None,:,:])**2,axis=-1)
    v=d[np.triu_indices(len(b),1)]
    return dict(min_squared_distance=float(v.min()),mean_squared_distance=float(v.mean()),nearest_pairs=int(np.isclose(v,v.min(),atol=1e-9,rtol=0).sum()))

def benchmark(frames=3000,seed=2202):
    if frames<1:raise ValueError('frames must be positive')
    rng=np.random.default_rng(seed); b=prior_books(); full=GluedCode(affine=True).book
    b['geo_selected']=np.column_stack((book(),np.ones(256)))
    random_ids=np.random.default_rng(701).choice(len(full),256,replace=False)
    b['geo_random_subset']=np.column_stack((full[random_ids],np.ones(256)))
    results=[]
    for db in (-4,-2,0,2):
        for fading in (False,True):
            errors={k:0 for k in b};pairs={k:[0,0] for k in b if k!='geo_selected'}
            for start in range(0,frames,256):
                n=min(256,frames-start); ids=rng.integers(256,size=n);shape=(n,16)
                w=(rng.normal(size=shape)+1j*rng.normal(size=shape))*np.sqrt(10**(-db/10)/2)
                h=(rng.normal(size=shape)+1j*rng.normal(size=shape))/np.sqrt(2) if fading else np.ones(shape)
                bad={}
                for k,c in b.items():
                    bad[k]=ml_channel((h*c[ids]+w)*h.conj(),c)!=ids;errors[k]+=int(bad[k].sum())
                for k,p in pairs.items():
                    p[0]+=int((bad['geo_selected']&~bad[k]).sum());p[1]+=int((bad[k]&~bad['geo_selected']).sum())
            results.append(dict(esn0_db=db,channel='rayleigh_oracle' if fading else 'awgn',frames=frames,errors=errors,discordant_selected_only_other_only=pairs))
    return dict(seed=seed,information_bits=8,complex_slots=16,distances={k:distances(c) for k,c in b.items()},results=results,selected_ids=list(selected_ids()),scope='offline exact ML, fixed equal-energy slots, polar mother code reference; no full standard implementation')
