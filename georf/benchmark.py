"""Matched length/rate comparisons with identical channel realizations."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from .codes import generators,codebook,distance,recover_local,recover_global,blowup

def constellation(q=3): return np.exp(2j*np.pi*np.arange(q)/q)
def ml(rx,book,channel=1): return ((rx*np.conj(channel))@book.conj().T).real.argmax(axis=1)
def ci(err,n):
    c=binomtest(err,n).proportion_ci(confidence_level=.95,method='exact'); return [float(c.low),float(c.high)]
def run(frames=4000,seed=67206):
    if frames<1: raise ValueError('frames')
    rng=np.random.default_rng(seed); gs=generators(); p=constellation(); books={k:p[codebook(g)[1]] for k,g in gs.items()}; n=39; k=6; results=[]
    for channel in ('awgn','iid_rayleigh'):
        for db in (-3,-1,1,3):
            counts=dict.fromkeys(gs,0)
            for start in range(0,frames,128):
                b=min(128,frames-start); ids=rng.integers(0,3**k,b); shape=(b,n)
                noise=np.sqrt(10**(-db/10)/2)*(rng.normal(size=shape)+1j*rng.normal(size=shape))
                h=1 if channel=='awgn' else (rng.normal(size=shape)+1j*rng.normal(size=shape))/np.sqrt(2)
                for name,book in books.items(): counts[name]+=int(np.count_nonzero(ml(h*book[ids]+noise,book,h)!=ids))
            results.append({'channel':channel,'es_n0_db':db,'eb_n0_db':db-10*np.log10(k*np.log2(3)/n),'frames':frames,'codes':{name:{'errors':v,'bler':v/frames,'ci95':ci(v,frames)} for name,v in counts.items()}})
    erasures=[]
    for prob in (.05,.15,.3,.5):
        count=500; masks=rng.random((count,n))<prob; ids=rng.integers(0,729,count); local_total=0; total=int(masks.sum()); local_blocks=0
        g=gs['nested_geometry']; w=codebook(g)[1][ids]
        for row,mask in zip(w,masks):
            x=row.copy(); x[mask]=-1; y=recover_local(x); assert np.array_equal(y[y>=0],row[y>=0]); local_total+=int(np.sum(mask & (y>=0))); local_blocks+=int(np.all(y>=0))
        recover={}
        for name,g in gs.items():
            words=codebook(g)[1][ids]; ok=0
            for row,mask in zip(words,masks):
                x=row.copy();x[mask]=-1; z=recover_global(g,x); ok+=int(z is not None and np.array_equal(z,row))
            recover[name]=ok/count
        erasures.append({'probability':prob,'frames':count,'missing_symbols':total,'local_repaired':local_total,'local_fraction':local_total/max(total,1),'local_full_blocks':local_blocks/count,'global_success':recover})
    a,t,image=blowup(3,3)
    return {'seed':seed,'n':n,'k':k,'q':3,'code_rate':k/n,'geometry':{'dimension':3,'exceptional_points':int((t==0).sum()),'cone_points':len(np.unique(image,axis=0)),'resolved_points':len(t)},'codes':{name:{'distance':distance(g)[0],'weight_enumerator':distance(g)[1],'generator':g.tolist()} for name,g in gs.items()},'results':results,'erasures':erasures,'limitations':'Perfect synchronization and CSI; exhaustive ML; sparse LDGM not LDPC; no standardized long-block FEC comparisons.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--frames',type=int,default=4000);p.add_argument('--output',default='research/benchmark.json');a=p.parse_args();Path(a.output).write_text(json.dumps(run(a.frames),indent=2)+'\n');print(a.output)
