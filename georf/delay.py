"""Small finite delay-Doppler channel and pilot ambiguity experiment.
Ideal full-channel knowledge for data ML; not an OTFS implementation.
"""
import numpy as np

def weyl(x,delay,doppler):
    x=np.asarray(x,complex);n=x.shape[-1]
    return np.roll(x,int(delay),axis=-1)*np.exp(2j*np.pi*int(doppler)*np.arange(n)/n)

def channel(x,paths):
    return sum(g*weyl(x,a,b) for a,b,g in paths)

def acquire(y,pilot):
    y,pilot=np.asarray(y,complex),np.asarray(pilot,complex)
    if y.ndim!=1 or y.shape!=pilot.shape or not len(y) or not np.isfinite(y).all() or not np.isfinite(pilot).all() or np.linalg.norm(pilot)==0:raise ValueError('invalid pilot')
    candidates=[(abs(np.vdot(weyl(pilot,a,b),y)),a,b) for a in range(len(y)) for b in range(len(y))]
    score,a,b=max(candidates); template=weyl(pilot,a,b)
    return a,b,np.vdot(template,y)/np.vdot(template,template),float(score)

def unitary(x):
    return np.fft.ifft(x,axis=-1,norm='ortho')

def ml_channel(rx,book):
    # Non-unitary multipath requires candidate-specific energy term.
    return (2*(rx@book.conj().T).real-np.sum(abs(book)**2,axis=1)).argmax(axis=1)
