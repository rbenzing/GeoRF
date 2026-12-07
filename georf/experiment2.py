"""Reproducible small-block experiments; no standardized-FEC claim."""
import json, time
from pathlib import Path
import numpy as np
from .glued import GluedCode,independent_parent_generator,rs_control
from .rhec import RHEC
from .codes import codebook,rank
from .delay import channel,unitary,acquire,weyl,ml_channel
from .benchmark import ci

def run(frames=1000):
    rng=np.random.default_rng(20261207)
    assert np.array_equal(independent_parent_generator(),RHEC(5,2).generator())
    variants={}
    for af in (False,True):
        for w in (3,4,5):
            c=GluedCode(tuple(range(w)),af);variants[f'{"affine" if af else "projective"}_{w}']=c.invariants()
    c=GluedCode(affine=True); random=np.c_[np.eye(c.k,dtype=int),rng.integers(0,5,(c.k,c.n-c.k))];rs=rs_control(c.n,c.k)
    controls={'glued':c.book,'random':c.const[codebook(random,5)[1]],'rs_direct_sum':c.const[codebook(rs,5)[1]]}
    distances={name:int(np.min(np.count_nonzero(abs(b[1:]-b[0])>1e-8,axis=1))) for name,b in controls.items()}
    results=[]; agreement=0
    for model in ('awgn','delay_doppler'):
      for db in (0,3,6):
        paths=[(0,0,1)] if model=='awgn' else [(0,0,np.sqrt(.65)),(2,1,np.sqrt(.35)*1j)]
        cb={name:channel(b,paths) for name,b in controls.items()};cb['glued_unitary']=channel(unitary(c.book),paths)
        # Normalize average codebook energy to same average Es, not per-word energy.
        cb={name:b/np.sqrt(np.mean(abs(b)**2)) for name,b in cb.items()}
        err=dict.fromkeys(cb,0)
        for start in range(0,frames,64):
            n=min(64,frames-start);ids=rng.integers(len(c.words),size=n);shape=(n,c.n)
            z=np.sqrt(10**(-db/10)/2)*(rng.normal(size=shape)+1j*rng.normal(size=shape))
            for name,b in cb.items():
                y=b[ids]+z; decision=ml_channel(y,b);err[name]+=int((decision!=ids).sum())
                if name=='glued' and model=='awgn':
                    d=c.decode(y);assert np.array_equal(d,decision);agreement+=n
        results.append(dict(channel=model,es_n0_db=db,eb_n0_db=float(db-10*np.log10(c.k*np.log2(5)/c.n)),frames=frames,codes={name:dict(errors=e,bler=e/frames,ci95=ci(e,frames)) for name,e in err.items()}))
    pilot=np.exp(2j*np.pi*rng.random(c.n)); correct=0; trials=200
    for _ in range(trials):
        a,b=rng.integers(c.n,size=2);y=weyl(pilot,a,b)+.1*(rng.normal(size=c.n)+1j*rng.normal(size=c.n));aa,bb,_,_=acquire(y,pilot);correct+=int((a,b)==(aa,bb))
    return dict(parent_matrix_product_exact=True,variants=variants,distances=distances,comparisons=results,exact_decoder_agreement=agreement,pilot=dict(trials=trials,correct=correct,pilot_symbols=c.n,data_symbols=c.n,model='single cyclic integer shift, separate pilot, noise std .1 per component'),limitations='Oracle full channel for data decoding, finite cyclic model, RS direct sum not optimized, no standardized LDPC/polar/OTFS, no RF or novelty claim.')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--frames',type=int,default=1000);p.add_argument('--output',default='research/v2-experiment.json');a=p.parse_args()
    if not 1<=a.frames<=100000: p.error('frames outside 1..100000')
    result=run(a.frames);Path(a.output).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
