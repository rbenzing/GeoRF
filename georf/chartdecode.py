"""Exact ML metric factorization on three-point affine fibers."""
import json,time
from pathlib import Path
import numpy as np
from .codes import generators,scale_four,codebook
from .benchmark import constellation,ml

class ChartDecoder:
    def __init__(self,G):
        _,w=codebook(G); self.n=G.shape[1];self.nfib=self.n//3;self.size=len(w)
        if self.n%3 or np.any(w.reshape(-1,self.nfib,3).sum(axis=2)%3):raise ValueError('non-affine fiber')
        self.map=(3*w[:,::3]+w[:,1::3]).astype(np.intp)
        pairs=np.array([(a,b,(-a-b)%3) for a in range(3) for b in range(3)])
        self.local=constellation()[pairs]
    def decode(self,rx,h=1):
        z=rx*np.conj(h);z=z.reshape(-1,self.nfib,3);local=(z@self.local.conj().T).real
        scores=np.zeros((len(z),self.size))
        for j in range(self.nfib):scores+=local[:,j,self.map[:,j]]
        return scores.argmax(axis=1)

def main():
    rng=np.random.default_rng(509); out={}
    for name,G in [('3d',generators()['nested_geometry']),('4d',scale_four()['nested_geometry_4d'])]:
        _,words=codebook(G); book=constellation()[words];dec=ChartDecoder(G);frames=256;ids=rng.integers(0,len(book),frames);h=(rng.normal(size=(frames,dec.n))+1j*rng.normal(size=(frames,dec.n)))/np.sqrt(2);rx=h*book[ids]+.65*(rng.normal(size=h.shape)+1j*rng.normal(size=h.shape));a=ml(rx,book,h);b=dec.decode(rx,h);assert np.array_equal(a,b)
        times={}
        for label,fn in [('dense',lambda:ml(rx,book,h)),('chart',lambda:dec.decode(rx,h))]:
            runs=[]
            for _ in range(5):
                start=time.perf_counter();fn();runs.append(time.perf_counter()-start)
            times[label]=float(np.median(runs))
        dense=dec.n*dec.size;chart=dec.nfib*9*3
        out[name]={'frames':frames,'exact_decision_agreement':int(np.sum(a==b)),'dense_complex_products_per_frame':dense,'chart_complex_products_per_frame':chart,'chart_score_additions_per_frame':dec.nfib*dec.size,'median_seconds':times,'complex_product_reduction':dense/chart}
    Path('research/chart_decoder.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
if __name__=='__main__':main()
