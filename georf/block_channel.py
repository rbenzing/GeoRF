"""Offline pilot-based cyclic block channel identification. Integer grid only.
No radio hardware, no acquisition of unknown external signals, no full OTFS.
"""
import numpy as np
from .delay import weyl,channel,ml_channel
from .glued import GluedCode

def pilot():
    rng=np.random.default_rng(1122)
    return np.exp(1j*2*np.pi*rng.random(15))

def dictionary(p,grid):
    return np.column_stack([weyl(p,a,b) for a,b in grid])

def estimate(received,p,grid,max_paths):
    p=np.asarray(p,complex);y=np.asarray(received,complex);grid=list(grid)
    if p.ndim!=1 or p.shape!=y.shape or not 0<max_paths<=len(grid) or len(set(grid))!=len(grid) or not np.isfinite(p).all() or not np.isfinite(y).all() or np.linalg.norm(p)==0:raise ValueError('invalid pilot or grid')
    D=dictionary(p,grid);res=y.copy();selected=[]
    for _ in range(max_paths):
        score=abs(D.conj().T@res);score[selected]=-1
        j=int(score.argmax());selected.append(j);A=D[:,selected];g=np.linalg.lstsq(A,y,rcond=None)[0];res=y-A@g
    return [(grid[j][0],grid[j][1],complex(v)) for j,v in zip(selected,g)]

def benchmark(frames=1000,seed=611):
    rng=np.random.default_rng(seed);p=pilot();grid=[(a,b) for a in range(3) for b in range(-1,2)];book=GluedCode(affine=True).book[:256];out=[]
    for db in (0,6,12,18):
        errors=[0,0];support=0;nmse=0.
        for _ in range(frames):
            idx=rng.choice(len(grid),2,replace=False);g=np.array([1.,.45])*np.exp(2j*np.pi*rng.random(2));g/=np.linalg.norm(g);paths=[(*grid[j],v) for j,v in zip(idx,g)];i=int(rng.integers(256));sigma=np.sqrt(10**(-db/10)/2)
            noise=lambda: sigma*(rng.normal(size=15)+1j*rng.normal(size=15))
            # Four pilots averaged; overhead explicitly counted (60 pilot symbols / 15 data symbols).
            yp=channel(p,paths)+sum(noise() for _ in range(4))/4
            est=estimate(yp,p,grid,2);yp0=channel(p,paths);nmse+=np.linalg.norm(channel(p,est)-yp0)**2/np.linalg.norm(yp0)**2;support+=int({(a,b) for a,b,_ in est}=={(a,b) for a,b,_ in paths})
            y=channel(book[i],paths)+noise()
            for j,model in enumerate((est,paths)):errors[j]+=int(ml_channel(y[None,:],channel(book,model))[0]!=i)
        out.append(dict(esn0_db=db,frames=frames,estimated_errors=errors[0],oracle_errors=errors[1],support_correct=support,mean_pilot_prediction_nmse=nmse/frames))
    return dict(seed=seed,pilot_symbols=60,data_symbols=15,grid=grid,known_path_count=2,results=out,scope='cyclic symbol blocks, assumed timing and grid, no sample-domain integration')
