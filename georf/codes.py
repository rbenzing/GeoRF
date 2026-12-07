"""Explicit Veronese cone blowups over prime fields; small-code research tools."""
from itertools import product
from functools import lru_cache
import numpy as np

def projective(q, m):
    if q < 2 or any(q % i == 0 for i in range(2, int(q**.5)+1)) or m < 1: raise ValueError('prime q and positive dimension required')
    return np.array([(0,)*i+(1,)+tail for i in range(m) for tail in product(range(q), repeat=m-i-1)], dtype=np.int64)

def blowup(q, m):
    """Total space of O(-2) over P^(m-1), normalized chart coordinates."""
    p=projective(q,m); a=np.repeat(p,q,axis=0); t=np.tile(np.arange(q),len(p))
    pairs=[(i,j) for i in range(m) for j in range(i,m)]
    image=np.array([t*a[:,i]*a[:,j]%q for i,j in pairs]).T
    return a,t,image

def rank(A,q):
    return rref(A,q)[1]

def rref(A,q):
    A=np.array(A,dtype=np.int64,copy=True)%q; r=0
    for j in range(A.shape[1]):
        piv=next((i for i in range(r,len(A)) if A[i,j]),None)
        if piv is None: continue
        A[[r,piv]]=A[[piv,r]]; A[r]=A[r]*pow(int(A[r,j]),-1,q)%q
        for i in range(len(A)):
            if i!=r: A[i]=(A[i]-A[i,j]*A[r])%q
        r+=1
        if r==len(A): break
    return A,r

def messages(q,k):
    if q**k>1000000: raise ValueError('exhaustive codebook limit')
    return np.array(list(product(range(q),repeat=k)),dtype=np.int64)

def codebook(G,q=3):
    m=messages(q,len(G)); w=m@G%q
    if rank(G,q)!=len(G): raise ValueError('noninjective generator')
    return m,w

def distance(G,q=3):
    _,w=codebook(G,q); weights=np.count_nonzero(w[1:],axis=1)
    return int(weights.min()), np.bincount(weights,minlength=G.shape[1]+1).tolist()

def generators():
    a,t,_=blowup(3,3); A=a.T; n=len(t); rng=np.random.default_rng(20261207)
    # Full tensor baseline: linear sections on P2, affine-linear fiber.
    tensor=np.vstack((A,A*t))%3
    # Nested fiber section spaces, degree-two homogeneous evaluations.
    V=np.array([a[:,i]*a[:,j]%3 for i in range(3) for j in range(i,3)])
    # Search deterministic candidates on P2: base U dim 4, slope W dim 2 subset U.
    best=None
    for _ in range(96):
        B=rng.integers(0,3,(4,6)); W=rng.integers(0,3,(2,4)); G=np.vstack((B@V,(W@B@V)*t))%3
        if rank(G,3)!=6: continue
        d,h=distance(G); key=(d,-h[d],-h[d+1])
        if best is None or key>best[0]: best=(key,G)
    if best is None: raise RuntimeError('no code')
    # Matched random linear code, selected by same objective and candidate budget.
    control=None
    for _ in range(96):
        G=np.concatenate((np.eye(6,dtype=int),rng.integers(0,3,(6,n-6))),axis=1)
        d,h=distance(G); key=(d,-h[d],-h[d+1]);
        if control is None or key>control[0]: control=(key,G)
    # Sparse ternary LDGM control (not standardized LDPC).
    sparse=np.concatenate((np.eye(6,dtype=int),np.zeros((6,n-6),dtype=int)),axis=1)
    for j in range(6,n):
        rows=rng.choice(6,3,replace=False); sparse[rows,j]=rng.integers(1,3,3)
    return {'nested_geometry':best[1], 'tensor_geometry':tensor,'random_search':control[1],'sparse_ldgm':sparse}

def recover_local(word):
    """All candidate fiber sections affine-linear; -1 denotes erasure."""
    x=np.array(word,dtype=int,copy=True).reshape(-1,3)
    if np.any((x< -1)|(x>2)): raise ValueError('invalid trit')
    for row in x:
        missing=np.flatnonzero(row==-1)
        if len(missing)==1: row[missing[0]]=(-row[row!=-1].sum())%3
    return x.ravel()

def recover_global(G,word,q=3):
    word=np.asarray(word); known=word>=0
    if len(word)!=G.shape[1] or np.any((word< -1)|(word>=q)): raise ValueError('invalid word')
    A=G[:,known].T; aug=np.column_stack((A,word[known])); R,r=rref(aug,q); k=len(G)
    if np.any((np.all(R[:,:k]==0,axis=1)) & (R[:,k]!=0)): raise ValueError('inconsistent symbols')
    if rank(A,q)<k: return None
    m=R[:k,k]; return m@G%q

def locality_two(G,q=3):
    """Find two distinct helper coordinates with nonzero coefficients for each target."""
    G=np.asarray(G)%q; n=G.shape[1]; helpers=[None]*n
    lookup={}
    for j in range(n): lookup.setdefault(tuple(G[:,j]),[]).append(j)
    for a in range(n):
        for b in range(a+1,n):
            for u in range(1,q):
                for v in range(1,q):
                    for target in lookup.get(tuple((u*G[:,a]+v*G[:,b])%q),[]):
                        if target not in (a,b) and helpers[target] is None: helpers[target]=(a,b,u,v)
    return helpers

def scale_four(seed=971):
    a,t,image=blowup(3,4); A=a.T; V=np.array([a[:,i]*a[:,j]%3 for i in range(4) for j in range(i,4)])
    rng=np.random.default_rng(seed); best=None; control=None
    for _ in range(24):
        B=rng.integers(0,3,(5,10)); W=rng.integers(0,3,(3,5)); G=np.vstack((B@V,(W@B@V)*t))%3
        if rank(G,3)!=8: continue
        d,h=distance(G); key=(d,-h[d]);
        if best is None or key>best[0]: best=key,G
        R=np.c_[np.eye(8,dtype=int),rng.integers(0,3,(8,len(t)-8))]; d,h=distance(R); key=(d,-h[d]);
        if control is None or key>control[0]: control=key,R
    return {'nested_geometry_4d':best[1],'tensor_geometry_4d':np.vstack((A,A*t))%3,'random_search_4d':control[1]}
