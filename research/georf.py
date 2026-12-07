"""GeoRF-PQ v0.1: finite-field geometry + symbol-level 3-PSK experiment."""
import argparse, itertools, json, math
from pathlib import Path
import numpy as np

Q=3
DIRECTIONS=[(1,b) for b in range(Q)]+[(0,1)]
MESSAGES=np.array(list(itertools.product(range(Q),repeat=4)),dtype=np.int64)
PSK=np.exp(2j*np.pi*np.arange(Q)/Q)

def generators():
    points=[(a,b,t) for a,b in DIRECTIONS for t in range(Q)]
    resolved=np.array([(a,b,a*t,b*t) for a,b,t in points]).T%Q
    pullback=np.array([(1,t*a*a,t*b*b,t*a*b) for a,b,t in points]).T%Q
    random=np.concatenate([np.eye(4,dtype=int),np.random.default_rng(17).integers(0,3,(4,8))],axis=1)
    strong=np.concatenate([np.eye(4,dtype=int),np.random.default_rng(13).integers(0,3,(4,8))],axis=1)
    return {'resolved_product':resolved,'cone_pullback':pullback,'random_linear_seed17':random,'random_linear_seed13_d6':strong}

def book(G): return MESSAGES@G%Q

def distance(G):
    words=book(G)
    if len(np.unique(words,axis=0))!=81: raise ValueError('rank deficient')
    return int(np.count_nonzero(words[1:],axis=1).min())

def decode(rx,G):
    # All codewords have equal energy; maximum real correlation is ML in AWGN.
    scores=rx@PSK[book(G)].conj().T
    return scores.real.argmax(axis=1)

def check_geometry():
    pts={(t*a*a%Q,t*b*b%Q,t*a*b%Q) for a,b in DIRECTIONS for t in range(Q)}
    cone={(x,y,z) for x,y,z in itertools.product(range(Q),repeat=3) if (x*y-z*z)%Q==0}
    assert pts==cone and len(cone)==9
    assert len(DIRECTIONS)*Q==12
    assert distance(generators()['resolved_product'])==6
    for G in generators().values():
        assert np.array_equal(decode(PSK[book(G)],G),np.arange(81))
    return {'cone_points':len(cone),'resolved_points':12,'exceptional_points':4}

def simulate(frames=10000,seed=20261207):
    rng=np.random.default_rng(seed); gs=generators(); result=[]
    for db in [-2,0,2,4,6]:
        ids=rng.integers(0,81,frames); errors={k:0 for k in gs}
        # Unit symbol energy, complex AWGN, N0=1/(Es/N0).
        sigma=math.sqrt(10**(-db/10)/2)
        for start in range(0,frames,500):
            m=ids[start:start+500]; noise=sigma*(rng.normal(size=(len(m),12))+1j*rng.normal(size=(len(m),12)))
            for name,G in gs.items():
                rx=PSK[book(G)[m]]+noise
                errors[name]+=int(np.count_nonzero(decode(rx,G)!=m))
        result.append({'es_n0_db':db,'frames':frames,'codes':{name:{'errors':v,'bler':v/frames} for name,v in errors.items()}})
    return {'geometry':check_geometry(),'seed':seed,'n':12,'k':4,'field':3,'modulation':'3-PSK','decoder':'exhaustive ML','minimum_distances':{k:distance(G) for k,G in gs.items()},'results':result}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--frames',type=int,default=10000); p.add_argument('--output',default='results.json'); args=p.parse_args()
    if args.frames<1: p.error('frames must be positive')
    out=simulate(args.frames); Path(args.output).write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
