"""Short, non-standard polar-family and sparse parity-check baselines at equal payload/baud."""
import json
from pathlib import Path
import numpy as np
from .codes import codebook,generators,messages,rank,rref
from .benchmark import constellation,ml,ci

def polar():
    F=np.array([[1,0],[1,1]],dtype=int); G=F.copy()
    for _ in range(5): G=np.kron(G,F)%2
    # Puncture fixed bit-reversed sequence; choose independent rows greedily by weight.
    order=np.array([int(f'{i:06b}'[::-1],2) for i in range(64)])[:39]; A=G[:,order]; chosen=[]
    for i in sorted(range(64),key=lambda i:(-int(A[i].sum()),-i)):
        candidate=chosen+[i]
        if rank(A[candidate],2)==len(candidate): chosen=candidate
        if len(chosen)==9: break
    return A[chosen]

def sparse_check(seed=203):
    rng=np.random.default_rng(seed); best=None
    for _ in range(64):
        H=np.zeros((30,39),dtype=int)
        for j in range(39): H[rng.choice(30,3,replace=False),j]=1
        R,r=rref(H,2)
        if r!=30:continue
        piv=[int(np.flatnonzero(row)[0]) for row in R[:r]]; free=[i for i in range(39) if i not in piv]; G=np.zeros((9,39),dtype=int);G[:,free]=np.eye(9,dtype=int); G[:,piv]=R[:r,free].T
        if np.any(G@H.T%2):raise AssertionError('parity')
        w=messages(2,9)@G%2; weights=w[1:].sum(axis=1); d=int(weights.min()); key=(d,-int((weights==d).sum()))
        if best is None or key>best[0]: best=key,G
    if best is None:raise RuntimeError('no full rank sparse parity matrix')
    return best[1]

def main(frames=10000):
    rng=np.random.default_rng(818); b=messages(2,9); p=constellation(); books={name:p[codebook(g)[1][:512]] for name,g in generators().items() if name!='sparse_ldgm'}
    for name,G in [('punctured_polar',polar()),('sparse_parity_check',sparse_check())]: books[name]=(1-2*(b@G%2)).astype(complex)
    results=[]
    for channel in ('awgn','iid_rayleigh'):
        for db in (-6,-5,-4,-3):
            errs=dict.fromkeys(books,0)
            for start in range(0,frames,128):
                n=min(128,frames-start); ids=rng.integers(0,512,n); shape=(n,39); z=np.sqrt(10**(-db/10)/2)*(rng.normal(size=shape)+1j*rng.normal(size=shape)); h=1 if channel=='awgn' else (rng.normal(size=shape)+1j*rng.normal(size=shape))/np.sqrt(2)
                for name,book in books.items():errs[name]+=int(np.sum(ml(h*book[ids]+z,book,h)!=ids))
            results.append({'channel':channel,'es_n0_db':db,'eb_n0_db':db-10*np.log10(9/39),'frames':frames,'codes':{n:{'errors':e,'bler':e/frames,'ci95':ci(e,frames)} for n,e in errs.items()}})
    out={'payload_bits':9,'symbols':39,'results':results,'caveat':'Small custom punctured polar transform (greedy row selection, not 3GPP) and custom sparse parity-check code (not 5G LDPC). ML, same symbol energy/baud, different modulation. No claim versus optimized standards.'};Path('research/modern.json').write_text(json.dumps(out,indent=2)+'\n'); print([(r['channel'],r['es_n0_db'],{k:v['errors'] for k,v in r['codes'].items()}) for r in results])
if __name__=='__main__':main()
