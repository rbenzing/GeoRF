"""Finite release certificates and offline waveform overhead, not a formal proof audit."""
from itertools import combinations
import json,platform,subprocess
from pathlib import Path
import numpy as np
from .glued import GluedCode
from .codes import rank
from . import phy,phy2

def run():
    c=GluedCode(affine=True);d=c.invariants()['d'];checked=0
    # Rank of every maximal guaranteed surviving coordinate set; monotonicity covers fewer erasures.
    for removed in combinations(range(c.n),d-1):
        keep=[i for i in range(c.n) if i not in removed]
        if rank(c.G[:,keep],5)!=c.k:raise AssertionError('rank certificate failed')
        checked+=1
    rng=np.random.default_rng(1024);frames=[]
    for n in (16,256,1024):
        data=rng.integers(0,256,n,dtype=np.uint8).tobytes();x=phy.encode(data);y=phy2.encode(data)
        old=new=0
        for seed in range(10):
            for modem,iq,label in [(phy,x,'old'),(phy2,y,'new')]:
                try:ok=modem.decode(phy.channel(iq,db=15,seed=seed,delay=13))==data
                except ValueError:ok=False
                if label=='old':old+=int(ok)
                else:new+=int(ok)
        frames.append(dict(payload_bytes=n,old_samples=len(x),new_samples=len(y),sample_reduction=1-len(y)/len(x),trials_per_profile=10,old_pass=old,new_pass=new))
    return dict(erasure_patterns_checked=checked,erasure_count=d-1,codewords=len(c.words),all_single_erasure_cases=len(c.words)*c.n,iq_frames=frames,channel='flat AWGN simulation, 15 dB sample-domain channel parameter, no hardware',python=platform.python_version(),numpy=np.__version__,openssl=subprocess.check_output(['openssl','version'],text=True).strip())
if __name__=='__main__':
    out=run();Path('research/v2-audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
