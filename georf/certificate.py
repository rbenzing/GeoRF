"""Independent finite certificate checks, not a general proof assistant."""
import json
from pathlib import Path
from itertools import product
import numpy as np
from .codes import generators,scale_four,codebook,blowup

def verify():
    # Check the entire finite identity, independently of the encoder.
    for a,b in product(range(3),repeat=2):
        assert sum((a+b*t)%3 for t in range(3))%3==0
    out={}
    for name,G in {'3d':generators()['nested_geometry'],'4d':scale_four()['nested_geometry_4d']}.items():
        _,w=codebook(G); fibers=w.reshape(len(w),-1,3)
        assert len(np.unique(w,axis=0))==len(w)
        assert np.all(fibers.sum(axis=2)%3==0)
        for j in range(3):
            other=[i for i in range(3) if i!=j]
            assert np.array_equal(fibers[:,:,j],(-fibers[:,:,other].sum(axis=2))%3)
        d=int(np.count_nonzero(w[1:],axis=1).min())
        out[name]={'codewords':len(w),'coordinates':w.shape[1],'minimum_distance':d,'single_erasure_cases':len(w)*w.shape[1],'injective':True,'fiber_parity':True}
    return out
if __name__=='__main__':print(json.dumps(verify(),indent=2))
