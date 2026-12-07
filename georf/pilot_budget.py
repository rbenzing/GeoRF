"""Pilot overhead accounting for an explicitly stationary synthetic block channel."""
import numpy as np
from .block_channel import pilot,estimate
from .delay import channel,ml_channel
from .selection import book

def benchmark(groups=250,blocks=4,seed=223):
    if groups<1 or blocks<1:raise ValueError('positive counts required')
    rng=np.random.default_rng(seed); p=pilot();grid=[(a,b) for a in range(3) for b in range(-1,2)];b=book();out=[]
    for db in (0,6,12):
        errors={str(k):0 for k in (1,2,4)};oracle=0
        sigma=np.sqrt(10**(-db/10)/2)
        def noise(shape):return sigma*(rng.normal(size=shape)+1j*rng.normal(size=shape))
        for _ in range(groups):
            idx=rng.choice(len(grid),2,replace=False);g=np.array([1.,.45])*np.exp(2j*np.pi*rng.random(2));g/=np.linalg.norm(g)
            paths=[(*grid[j],v) for j,v in zip(idx,g)];truth=channel(b,paths)
            ids=rng.integers(len(b),size=blocks);y=truth[ids]+noise((blocks,15));oracle+=int((ml_channel(y,truth)!=ids).sum())
            yp=channel(p,paths)+noise((4,15))
            for k in (1,2,4):
                est=estimate(yp[:k].mean(axis=0),p,grid,2)
                errors[str(k)]+=int((ml_channel(y,channel(b,est))!=ids).sum())
        out.append(dict(esn0_db=db,groups=groups,data_blocks=groups*blocks,oracle_errors=oracle,errors=errors))
    return dict(seed=seed,blocks_per_stationary_group=blocks,pilot_fraction={str(k):k/(k+blocks) for k in (1,2,4)},results=out,scope='integer cyclic channel, shared exact timing and fixed coefficients across each group; overhead excludes synchronization, guard, and framing; no hardware or full OTFS')
