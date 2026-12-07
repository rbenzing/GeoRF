"""Offline complex baseband reference: RRC, preamble timing, flat-channel estimate."""
import zlib,struct
from functools import lru_cache
import numpy as np
from scipy.signal import upfirdn, correlate
from .codes import generators,codebook
from .benchmark import constellation,ml
SPS=4; SPAN=8; BETA=.35; P=constellation(); PRE=P[np.random.default_rng(39).integers(0,3,96)]
MAX_PAYLOAD=16384

def rrc(sps=SPS,span=SPAN,beta=BETA):
    t=np.arange(-span*sps//2,span*sps//2+1)/sps; h=np.empty_like(t,dtype=float)
    for i,x in enumerate(t):
        if abs(x)<1e-12: h[i]=1-beta+4*beta/np.pi
        elif abs(abs(x)-1/(4*beta))<1e-12: h[i]=beta/np.sqrt(2)*((1+2/np.pi)*np.sin(np.pi/(4*beta))+(1-2/np.pi)*np.cos(np.pi/(4*beta)))
        else: h[i]=(np.sin(np.pi*x*(1-beta))+4*beta*x*np.cos(np.pi*x*(1+beta)))/(np.pi*x*(1-(4*beta*x)**2))
    return h/np.linalg.norm(h)
@lru_cache(maxsize=1)
def tables():
    g=generators()['nested_geometry']; m,w=codebook(g); return g,m,w,P[w]
def encode(data):
    if len(data)>MAX_PAYLOAD: raise ValueError('payload too large')
    body=struct.pack('>I',len(data))+data; body+=struct.pack('>I',zlib.crc32(body)); ids=np.frombuffer(body,dtype=np.uint8)
    return upfirdn(rrc(),np.r_[PRE,tables()[3][ids].ravel()],up=SPS)
def decode(iq):
    iq=np.asarray(iq,dtype=complex)
    if iq.ndim!=1 or not np.isfinite(iq).all() or len(iq)>((MAX_PAYLOAD+8)*39+len(PRE))*SPS+4096: raise ValueError('invalid IQ')
    y=np.convolve(iq,rrc()); templ=np.zeros((len(PRE)-1)*SPS+1,dtype=complex);templ[::SPS]=PRE
    if len(y)<len(templ): raise ValueError('truncated IQ')
    corr=correlate(y,templ,mode='valid'); energy=correlate(abs(y)**2,abs(templ)**2,mode='valid'); metric=abs(corr)/np.sqrt(np.maximum(energy,1e-15)*len(PRE)); pos=int(np.argmax(metric))
    if metric[pos]<.6: raise ValueError('preamble not acquired')
    sy=y[pos::SPS]; h=np.vdot(PRE,sy[:len(PRE)])/len(PRE)
    if abs(h)<1e-8: raise ValueError('invalid channel')
    payload=sy[len(PRE):]; count=min(len(payload)//39,MAX_PAYLOAD+8)
    if count<8: raise ValueError('truncated frame')
    book=tables()[3][:256]; out=[]
    for start in range(0,count,128):
        stop=min(count,start+128); out.extend(ml(payload[start*39:stop*39].reshape(-1,39),book,h).tolist())
    raw=bytes(out); n=struct.unpack('>I',raw[:4])[0]
    if n>MAX_PAYLOAD or len(raw)<n+8: raise ValueError('invalid frame length')
    body=raw[:4+n]; crc=struct.unpack('>I',raw[4+n:8+n])[0]
    if zlib.crc32(body)!=crc: raise ValueError('frame CRC failed')
    return body[4:]
def channel(iq,db=20,phase=.8,delay=17,seed=5):
    rng=np.random.default_rng(seed); x=np.r_[np.zeros(delay),iq*np.exp(1j*phase),np.zeros(32)]; noise=np.sqrt(10**(-db/10)/2)*(rng.normal(size=len(x))+1j*rng.normal(size=len(x))); return x+noise
def save_iq(path,iq): np.asarray(iq,dtype='<c8').tofile(path)
def load_iq(path):
    from pathlib import Path
    size=Path(path).stat().st_size
    maximum=((MAX_PAYLOAD+8)*39+len(PRE))*SPS+4096
    if size%8 or size>8*maximum: raise ValueError('invalid IQ file size')
    return np.fromfile(path,dtype='<c8')
