"""Resolved Heisenberg evaluation code (prime fields, explicit cone resolution).
Reference implementation; no new cryptographic primitive or RF gain claim.
"""
from itertools import product
from math import comb, isqrt
import numpy as np


def homogeneous(m,d):
    if m == 1:
        yield (d,)
    else:
        for i in range(d+1):
            for tail in homogeneous(m-1,d-i):
                yield (i,)+tail


def directions(q,m,affine=False):
    return np.asarray([(0,)*i+(1,)+tail for i in range(1 if affine else m)
                       for tail in product(range(q),repeat=m-i-1)],dtype=np.int64)


def rank_mod(matrix,q):
    a=np.asarray(matrix,dtype=np.int64).copy()%q
    r=0
    for j in range(a.shape[1]):
        idx=np.flatnonzero(a[r:,j])
        if not len(idx): continue
        i=r+int(idx[0]); a[[i,r]]=a[[r,i]]
        a[r]=a[r]*pow(int(a[r,j]),-1,q)%q
        for i in range(r+1,len(a)):
            a[i]=(a[i]-a[i,j]*a[r])%q
        r+=1
        if r==len(a): break
    return r


class RHEC:
    def __init__(self,q,m,D=1,r=1,affine=False):
        if q<5 or any(q%i==0 for i in range(2,isqrt(q)+1)) or m<2 or D<1 or r<1 or D+2*r>=q:
            raise ValueError('require prime q>=5, m>=2, D,r>=1, D+2r<q')
        self.q,self.m,self.D,self.r,self.affine=q,m,D,r,affine
        self.exponents=[list(homogeneous(m,D+2*j)) for j in range(r+1)]
        self.k=sum(map(len,self.exponents))
        self.base=q**(m-1) if affine else (q**m-1)//(q-1)
        self.n=q*self.base
        self.d_lower=(q-r)*(q-D-2*r+(not affine))*q**(m-2)

    def points(self): return directions(self.q,self.m,self.affine)

    def evaluate(self,coeff,points=None):
        q=self.q; coeff=np.asarray(coeff,dtype=np.int64)
        if coeff.shape!=(self.k,) or np.any(coeff<0) or np.any(coeff>=q): raise ValueError('invalid message')
        a=self.points() if points is None else np.asarray(points,dtype=np.int64)
        if a.ndim!=2 or a.shape[1]!=self.m: raise ValueError('invalid points')
        powers=[np.ones_like(a)]
        for _ in range(self.D+2*self.r): powers.append(powers[-1]*a%q)
        out=np.zeros((len(a),q),dtype=np.int64); offset=0
        t=np.arange(q,dtype=np.int64)
        for j,exps in enumerate(self.exponents):
            v=np.zeros(len(a),dtype=np.int64)
            for c,e in zip(coeff[offset:offset+len(exps)],exps):
                if not c: continue
                term=np.full(len(a),c,dtype=np.int64)
                for i,p in enumerate(e):
                    if p: term=term*powers[p][:,i]%q
                v=(v+term)%q
            out=(out+v[:,None]*(t**j%q)[None,:])%q
            offset+=len(exps)
        return out

    def generator(self):
        if self.k*self.n>5_000_000: raise ValueError('dense generator too large; use evaluate')
        return np.array([self.evaluate(row).ravel() for row in np.eye(self.k,dtype=np.int64)])

    def recover_fiber(self,t,known):
        return interpolate(self.q,t,known,self.r+1)

    def recover_chart_line(self,t,known):
        return interpolate(self.q,t,known,self.D+2*self.r+1)

    def phase(self,coeff):
        return np.exp(2j*np.pi*self.evaluate(coeff)/self.q)


def interpolate(q,t,known,count):
    pairs=list(known)
    if len(pairs)!=count or len({int(a)%q for a,b in pairs})!=count: raise ValueError('need distinct helpers')
    total=0
    for i,(a,y) in enumerate(pairs):
        w=1
        for j,(b,_) in enumerate(pairs):
            if i!=j: w=w*(t-b)*pow(int((a-b)%q),-1,q)%q
        total=(total+y*w)%q
    return int(total)


def weyl_phase_grid(grid,a,b,c,q):
    """W(a,b,c) acts on affine base F_q^(m-1), with fiber last axis."""
    a,b=np.asarray(a,dtype=int),np.asarray(b,dtype=int)
    if a.shape!=b.shape or grid.shape!=(q,)*(len(a)+1): raise ValueError('shape mismatch')
    x=np.indices(grid.shape[:-1],dtype=int)
    phase=(np.einsum('i,i...->...',b,x)+c)%q
    return np.roll(grid,tuple(a),axis=tuple(range(len(a))))*np.exp(2j*np.pi*phase[...,None]/q)


def compose(g,h,q):
    a,b,c=g; d,e,f=h
    return ((np.asarray(a)+d)%q,(np.asarray(b)+e)%q,int((c+f-np.dot(a,e))%q))


def translate_message(code,coeff,a,b,c):
    """Coefficient-space action x->x-a followed by addition of b*x+c to A."""
    if not code.affine: raise ValueError("Weyl covariance is defined on the affine restriction")
    q=code.q; a=np.asarray(a,dtype=int); b=np.asarray(b,dtype=int)
    if a.shape!=(code.m-1,) or b.shape!=a.shape: raise ValueError('shape mismatch')
    out=np.zeros(code.k,dtype=np.int64); offset=0
    for j,exps in enumerate(code.exponents):
        idx={e:i+offset for i,e in enumerate(exps)}
        deg=code.D+2*j
        for i,e in enumerate(exps):
            val=int(coeff[offset+i]);
            if not val: continue
            for tail in product(*(range(z+1) for z in e[1:])):
                v=val
                for z,h,s in zip(e[1:],tail,a): v=v*comb(z,h)*pow(int(-s)%q,z-h,q)%q
                key=(deg-sum(tail),)+tail
                out[idx[key]]=(out[idx[key]]+v)%q
        if j==0:
            out[idx[(deg,)+(0,)*(code.m-1)]]+=c
            for h,s in enumerate(b):
                e=[0]*code.m;e[0]=deg-1;e[h+1]=1;out[idx[tuple(e)]]+=s
        offset+=len(exps)
    return out%q


def experiment():
    import json
    rng=np.random.default_rng(941)
    result={}
    for affine in (False,True):
        code=RHEC(5,2,affine=affine); G=code.generator()
        msgs=np.asarray(list(product(range(5),repeat=code.k)),dtype=np.int64)
        words=msgs@G%5; weights=np.count_nonzero(words,axis=1)
        assert rank_mod(G,5)==code.k and min(weights[1:])==code.d_lower
        result['affine' if affine else 'projective']={'n':code.n,'k':code.k,'d_exact':int(min(weights[1:])), 'words_checked':len(words),'slice_ranks':[rank_mod(G[:,t::5],5) for t in range(5)]}
    code=RHEC(7,6); coeff=rng.integers(0,7,code.k); word=code.evaluate(coeff)
    for _ in range(1000):
        i=int(rng.integers(0,code.base)); t=int(rng.integers(0,7)); u,v=rng.choice([x for x in range(7) if x!=t],2,replace=False)
        assert code.recover_fiber(t,[(int(u),word[i,u]),(int(v),word[i,v])])==word[i,t]
    # Explicit minimum-weight witness, B=a0*(a1-a0)*(a1-2a0).
    witness=np.zeros(code.k,dtype=int); idx={e:i+len(code.exponents[0]) for i,e in enumerate(code.exponents[1])}
    for e,c in [((1,2,0,0,0,0),1),((2,1,0,0,0,0),-3),((3,0,0,0,0,0),2)]: witness[idx[e]]=c%7
    assert np.count_nonzero(code.evaluate(witness))==code.d_lower
    result['six_dimensional']={'n':code.n,'k':code.k,'d_exact_by_bound_and_witness':code.d_lower,'witness_weight':int(np.count_nonzero(code.evaluate(witness))),'fiber_checks':1000}
    code=RHEC(7,3,affine=True); shape=(7,)*3
    maxerr=0.; checks=0
    for _ in range(128):
        coeff=rng.integers(0,7,code.k);g=(rng.integers(0,7,2),rng.integers(0,7,2),int(rng.integers(0,7)));h=(rng.integers(0,7,2),rng.integers(0,7,2),int(rng.integers(0,7)))
        s=code.phase(coeff).reshape(shape); transformed=weyl_phase_grid(s,*g,7)
        predicted=code.phase(translate_message(code,coeff,*g)).reshape(shape)
        err=max(np.max(abs(transformed-predicted)),np.max(abs(weyl_phase_grid(weyl_phase_grid(s,*h,7),*g,7)-weyl_phase_grid(s,*compose(g,h,7),7))))
        maxerr=max(maxerr,float(err)); assert err<1e-10
        x=rng.integers(0,7,2);v=rng.integers(0,7,2)
        if not np.any(v):v[0]=1
        t=int(rng.integers(0,7)); pts=np.column_stack([np.ones(7,dtype=int),(x+np.arange(7)[:,None]*v)%7]); values=code.evaluate(coeff,pts)[:,t]
        assert code.recover_chart_line(0,[(i,int(values[i])) for i in (1,2,3,4)])==values[0];checks+=1
    result['weyl']={'closure_and_group_trials':128,'max_error':maxerr,'chart_line_checks':checks}
    print(json.dumps(result,indent=2));return result

if __name__=='__main__': experiment()
