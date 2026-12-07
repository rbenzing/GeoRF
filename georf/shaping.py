"""Offline constant-energy label shaping and frozen byte-profile design.
The labeling is public; it contributes no cryptographic security.
"""
from functools import lru_cache
import numpy as np
from scipy.special import erfc
from scipy.stats import binomtest
from .glued import GluedCode
from .selection import selected_ids,book as previous_book,distances
from .polar_ref import books as polar_books
from .delay import ml_channel
from .shape_profile import MULTIPLIERS, IDS

CHORD=np.array([0,1381966,3618034,3618034,1381966],dtype=np.int64)
DESIGN_DB=2.0
FLOOR=16909830

def metric(a,b):
    return CHORD[(a-b)%5].sum(axis=-1)

def cost(d):
    return erfc(np.sqrt(d/1e6*10**(DESIGN_DB/10)/4))/2

def greedy(words):
    near=np.full(len(words),10**12,dtype=np.int64); ids=[]; idx=0; accum=np.zeros(len(words))
    for _ in range(256):
        ids.append(idx); d=metric(words,words[idx]);near=np.minimum(near,d);near[ids]=-1
        accum+=cost(d);cand=np.flatnonzero(near==near.max());idx=int(cand[accum[cand].argmin()])
    return np.array(ids)

def refine(words,ids,steps=96,floor=FLOOR):
    """One-word swaps minimizing unordered pairwise union-bound objective.
    Constraints are evaluated with fixed-point chord lengths, not noisy samples.
    """
    ids=np.array(ids,dtype=int,copy=True)
    d=metric(words[:,None,:],words[ids][None,:,:]); c=cost(d)
    if np.min(d[ids]+np.eye(len(ids),dtype=int)*10**12)<floor:raise ValueError('initial code below floor')
    history=[]
    for _ in range(steps):
        # Delta for replacing selected column j with candidate i.
        # c[ids].sum includes self-cost 1/2; remove it from old contribution.
        delta=c.sum(axis=1)[:,None]-c-(c[ids].sum(axis=0)-.5)[None,:]
        bad=d<floor; forbidden=(bad.sum(axis=1)[:,None]-bad)>0
        delta[forbidden]=np.inf; delta[ids]=np.inf
        i,j=np.unravel_index(delta.argmin(),delta.shape)
        gain=float(delta[i,j])
        if gain>=-1e-13:break
        history.append(gain);ids[j]=i; d[:,j]=metric(words,words[i]);c[:,j]=cost(d[:,j])
    return ids,history

def design():
    """Reproduce bounded design search; independent of benchmark seeds."""
    w=GluedCode(affine=True).words; rng=np.random.default_rng(2303)
    candidates=[np.ones(15,dtype=int),np.tile([1,2,1],5),np.tile([1,1,2],5),np.repeat([1,2,1,2,1],3)]+[rng.integers(1,3,size=15) for _ in range(12)]
    # Require at least FLOOR and select the lowest analytic objective among
    # eligible initial candidates; the identity mapping is a control.
    best=None; reports=[]
    for m in candidates:
        z=w*m%5; ids=greedy(z);d=metric(z[ids,None,:],z[None,ids,:])[np.triu_indices(256,1)]
        objective=float(cost(d).sum()*2/256);dmin=int(d.min())
        reports.append(dict(multipliers=m.tolist(),objective=objective,minimum_fixed_point=dmin))
        if dmin>=FLOOR and (best is None or objective<best[0]):best=(objective,m,ids)
    if best is None:raise RuntimeError('no feasible candidate')
    _,m,ids=best; ids,history=refine(w*m%5,ids)
    return m,ids,reports,history

@lru_cache(maxsize=1)
def book():
    c=GluedCode(affine=True); b=c.const[(c.words[list(IDS)]*np.array(MULTIPLIERS))%5];b.flags.writeable=False;return b

def pair_bound(b,db):
    d=np.sum(abs(b[:,None,:]-b[None,:,:])**2,axis=-1)[np.triu_indices(len(b),1)]
    return float(erfc(np.sqrt(d*10**(db/10)/4)).sum()/len(b))

def benchmark(frames=10000,seed=230701):
    if frames<1:raise ValueError('frames must be positive')
    rng=np.random.default_rng(seed)
    # Keep exactly 16 unit-energy complex uses (one known symbol on GeoRF).
    b={'v3':np.column_stack((previous_book(),np.ones(256))), 'v4':np.column_stack((book(),np.ones(256))), 'polar':polar_books()['nr_order_polar_qpsk']}
    rows=[]
    for db in (-4,-2,0,2,4):
        for fading in (False,True):
            errors={k:0 for k in b}; pairs={k:[0,0] for k in b if k!='v4'}
            for start in range(0,frames,256):
                n=min(256,frames-start); ids=rng.integers(256,size=n);shape=(n,16)
                noise=(rng.normal(size=shape)+1j*rng.normal(size=shape))*np.sqrt(10**(-db/10)/2)
                h=(rng.normal(size=shape)+1j*rng.normal(size=shape))/np.sqrt(2) if fading else np.ones(shape)
                bad={k:ml_channel((h*c[ids]+noise)*h.conj(),c)!=ids for k,c in b.items()}
                for k,e in bad.items():errors[k]+=int(e.sum())
                for k,p in pairs.items():p[0]+=int((bad['v4']&~bad[k]).sum());p[1]+=int((bad[k]&~bad['v4']).sum())
            rows.append(dict(esn0_db=db,channel='rayleigh_oracle' if fading else 'awgn',frames=frames,errors=errors,discordant_v4_only_control_only=pairs,paired_exact_p_unadjusted={k:float(binomtest(p[0],sum(p),.5).pvalue) if sum(p) else 1.0 for k,p in pairs.items()}))
    return dict(seed=seed,information_bits=8,complex_slots=16,energy_per_block=16,design_db=DESIGN_DB,distances={k:distances(c) for k,c in b.items()},awgn_union_bound_at_design_db={k:pair_bound(c,DESIGN_DB) for k,c in b.items()},results=rows,scope='equal-energy short offline blocks; exact ML; oracle fading; not full NR')
