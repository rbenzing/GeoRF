"""Finite, explicit cross-chart constrained subcode of RHEC.
No novelty or equivalence claim. All coordinates use normalized representatives.
"""
from itertools import combinations
import numpy as np
from .rhec import RHEC
from .codes import rref, rank, codebook, recover_global


def nullspace(H,q):
    H=np.asarray(H,dtype=np.int64)
    R,r=rref(H,q); piv=[int(np.flatnonzero(row)[0]) for row in R[:r]]
    free=[i for i in range(H.shape[1]) if i not in piv]
    B=np.zeros((len(free),H.shape[1]),dtype=np.int64)
    B[:,free]=np.eye(len(free),dtype=np.int64)
    B[:,piv]=-R[:r,free].T%q
    return B


class GluedCode:
    """RHEC(5,2,1,1) with A([1:0]) = B([0:1]).
    Restrict each fiber to a common subset of t; default three points.
    This is a marked-point coefficient constraint, not a new resolution theorem.
    """
    q=5
    def __init__(self, fiber=(0,1,2), affine=False):
        self.parent=RHEC(5,2,affine=False)
        self.fiber=tuple(fiber)
        if len(self.fiber)<2 or len(set(self.fiber))!=len(self.fiber) or any(t not in range(5) for t in self.fiber):
            raise ValueError('invalid fiber')
        p=self.parent.points(); G=self.parent.generator().reshape(self.parent.k,len(p),5)
        i=int(np.flatnonzero((p==[1,0]).all(axis=1))[0]); j=int(np.flatnonzero((p==[0,1]).all(axis=1))[0])
        H=(G[:,i,0]-G[:,j,1]+G[:,j,0])[None,:]%5
        self.H=H; self.basis=nullspace(H,5)
        self.points=p[:5] if affine else p
        self.G=(self.basis@G[:,:len(self.points),:][:,:,self.fiber].reshape(self.parent.k,-1))%5
        self.k,self.n=self.G.shape
        if rank(self.G,5)!=self.k: raise ValueError('puncturing loses injectivity')
        self.messages,self.words=codebook(self.G,5)
        self.const=np.exp(2j*np.pi*np.arange(5)/5)
        self.book=self.const[self.words]
        self.nfib=len(self.points); self.width=len(self.fiber)
        # Exact local metric factorization, using all 25 affine fiber polynomials.
        pairs=np.indices((5,5)).reshape(2,-1).T
        local=(pairs[:,0,None]+pairs[:,1,None]*np.array(self.fiber))%5
        self.local=self.const[local]
        lookup={tuple(row):i for i,row in enumerate(local)}
        self.map=np.array([[lookup[tuple(x)] for x in w] for w in self.words.reshape(-1,self.nfib,self.width)])
    def encode(self,message):
        m=np.asarray(message)
        if m.shape!=(self.k,) or not np.issubdtype(m.dtype,np.integer) or np.any((m<0)|(m>=5)):raise ValueError('invalid message')
        return m@self.G%5
    def decode(self,rx,h=1):
        y=np.atleast_2d(np.asarray(rx,complex)); h=np.broadcast_to(h,y.shape)
        if y.shape[1]!=self.n or not np.isfinite(y).all() or not np.isfinite(h).all():raise ValueError('invalid samples')
        z=(y*h.conj()).reshape(-1,self.nfib,self.width)
        local=(z@self.local.conj().T).real
        score=np.zeros((len(y),len(self.words)))
        for i in range(self.nfib):score+=local[:,i,self.map[:,i]]
        return score.argmax(axis=1)
    def recover(self,word):
        raw=np.asarray(word)
        if raw.shape!=(self.n,) or not np.issubdtype(raw.dtype,np.integer) or np.any((raw< -1)|(raw>=5)):raise ValueError('invalid erasures')
        w=raw.astype(np.int64,copy=True)
        from .rhec import interpolate
        for row in w.reshape(self.nfib,self.width):
            known=[(t,int(v)) for t,v in zip(self.fiber,row) if v>=0]
            if len(known)>=2:
                for i,t in enumerate(self.fiber):
                    v=interpolate(5,t,known[:2],2)
                    if row[i]>=0 and row[i]!=v:raise ValueError('inconsistent fiber')
                    row[i]=v
        return recover_global(self.G,w,5)
    def invariants(self):
        weights=np.count_nonzero(self.words[1:],axis=1); d=int(weights.min())
        return dict(n=self.n,k=self.k,d=d,rate=self.k/self.n,minimum_weight_words=int((weights==d).sum()),weight_distribution=np.bincount(weights,minlength=self.n+1).tolist(),cross_constraint_rank=rank(self.H,5),basis_rank=rank(self.basis,5))


def independent_parent_generator():
    """Matrix-product form evaluated without RHEC.evaluate."""
    p=RHEC(5,2).points(); a,b=p.T;t=np.arange(5)
    A=np.stack([b,a]); B=np.stack([b**3,a*b*b,a*a*b,a**3])%5
    return np.concatenate([np.repeat(A,5,axis=1),(B[:,:,None]*t).reshape(4,-1)])%5


def rs_control(n,k,q=5):
    """Direct sum of ordinary RS evaluation codes, balanced block dimensions."""
    sizes=[q]*(n//q)+([n%q] if n%q else []); dims=[k//len(sizes)+(i<k%len(sizes)) for i in range(len(sizes))]
    G=np.zeros((k,n),dtype=int);r=c=0
    for s,d in zip(sizes,dims):
        G[r:r+d,c:c+s]=np.array([np.arange(s)**j%q for j in range(d)])
        r+=d;c+=s
    return G
