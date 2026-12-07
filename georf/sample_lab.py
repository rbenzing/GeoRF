"""Offline sample-domain FIR identification using a known training vector.
Known aligned training samples, stationary linear convolution; not live RF.
"""
import numpy as np

def fit(training, observation, taps):
    x=np.asarray(training,dtype=complex);y=np.asarray(observation,dtype=complex)
    if x.ndim!=1 or y.ndim!=1 or type(taps) is not int or not 1<=taps<=32 or not taps<=len(x)<=65536 or len(y)!=len(x)+taps-1 or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('invalid training')
    a=np.zeros((len(y),taps),complex)
    for i in range(taps):a[i:i+len(x),i]=x
    h,_,rank,_=np.linalg.lstsq(a,y,rcond=None)
    if rank!=taps:raise ValueError('unidentifiable channel')
    return h

def experiment(seed=3101):
    from .phy import rrc,SPS
    from scipy.signal import upfirdn
    rng=np.random.default_rng(seed)
    x=upfirdn(rrc(),np.exp(2j*np.pi*rng.integers(0,4,256)/4),up=SPS)
    h=np.array([.8+.2j,0,.3-.15j,0,.12j]);y=np.convolve(x,h)
    fitted=fit(x,y,len(h)); noisy=fit(x,y+.01*(rng.normal(size=len(y))+1j*rng.normal(size=len(y))),len(h))
    return dict(known_timing=True,training_samples=len(x),taps=len(h),noiseless_max_error=float(abs(fitted-h).max()),noisy_nmse=float(np.linalg.norm(noisy-h)**2/np.linalg.norm(h)**2),scope='aligned simulated FIR estimation only; no integrated equalizer or hardware validation')
