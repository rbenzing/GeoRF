"""Re-run new offline experiments. No live hardware or external service access."""
import json,time
import numpy as np
from georf import structured,shaping,rate_study,sample_lab
from georf.delay import ml_channel

def main():
    b=shaping.book();rng=np.random.default_rng(3102);n=20000
    ids=rng.integers(256,size=n);h=(rng.normal(size=(n,15))+1j*rng.normal(size=(n,15)))/np.sqrt(2)
    y=h*b[ids]+.6*(rng.normal(size=h.shape)+1j*rng.normal(size=h.shape))
    a=time.perf_counter();expected=np.concatenate([ml_channel(y[i:i+128]*h[i:i+128].conj(),b) for i in range(0,n,128)]);t1=time.perf_counter()-a
    a=time.perf_counter();actual=structured.decode(y,h);t2=time.perf_counter()-a
    r=dict(frames=n,agreement=int((expected==actual).sum()),dense_seconds=t1,structured_seconds=t2,dense_complex_products=3840,structured_complex_products=75,excludes_common_channel_multiply=True,rate_study=rate_study.study(),sample_lab=sample_lab.experiment())
    if r['agreement']!=n:raise AssertionError('decoder disagreement')
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
