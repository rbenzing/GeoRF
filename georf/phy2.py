"""Offline RHEC-derived byte transport. Explicit profile, no automatic negotiation.
CRC detects accidental corruption only; use a reviewed security transport for secrets.
"""
from functools import lru_cache
import struct,zlib
import numpy as np
from scipy.signal import upfirdn,correlate
from . import phy
from .glued import GluedCode
from .delay import ml_channel
SPS=phy.SPS
PRE=phy.P[np.random.default_rng(94).integers(0,3,96)]
WIDTH=15
MAX_PAYLOAD=phy.MAX_PAYLOAD
MAGIC=b'GR2\x01'
@lru_cache(maxsize=1)
def code():return GluedCode(affine=True)

def encode(data):
    return _encode(data,code().book[:256],MAGIC)

def _encode(data,book,magic):
    if not isinstance(data,bytes) or len(data)>MAX_PAYLOAD:raise ValueError('invalid payload')
    body=magic+struct.pack('>I',len(data))+data
    raw=body+struct.pack('>I',zlib.crc32(body)); ids=np.frombuffer(raw,dtype=np.uint8)
    return upfirdn(phy.rrc(),np.r_[PRE,book[ids].ravel()],up=SPS)

def max_samples():return ((MAX_PAYLOAD+12)*WIDTH+len(PRE))*SPS+4096

def decode(iq):
    return _decode(iq,code().book[:256],MAGIC)

def _decode(iq,basebook,magic,*,decision=None):
    iq=np.asarray(iq,dtype=complex)
    if iq.ndim!=1 or not len(iq) or len(iq)>max_samples() or not np.isfinite(iq).all():raise ValueError('invalid IQ')
    y=np.convolve(iq,phy.rrc());templ=np.zeros((len(PRE)-1)*SPS+1,complex);templ[::SPS]=PRE
    if len(y)<len(templ):raise ValueError('truncated preamble')
    corr=correlate(y,templ,mode='valid');energy=correlate(abs(y)**2,abs(templ)**2,mode='valid');metric=abs(corr)/np.sqrt(np.maximum(energy,1e-15)*len(PRE))
    pos=int(metric.argmax())
    if metric[pos]<.65:raise ValueError('preamble not acquired')
    sy=y[pos::SPS];h=np.vdot(PRE,sy[:len(PRE)])/len(PRE)
    if abs(h)<1e-8:raise ValueError('invalid channel')
    samples=sy[len(PRE):];available=len(samples)//WIDTH;book=h*basebook
    if available<12:raise ValueError('truncated frame')
    def get(lo,hi):
        block=samples[lo*WIDTH:hi*WIDTH].reshape(-1,WIDTH)
        ids=ml_channel(block,book) if decision is None else decision(block,h)
        return bytes(ids.tolist())
    header=get(0,8)
    if header[:4]!=magic:raise ValueError('profile mismatch')
    n=struct.unpack('>I',header[4:])[0]
    if n>MAX_PAYLOAD or available<n+12:raise ValueError('invalid length')
    raw=header+b''.join(get(i,min(i+128,n+12)) for i in range(8,n+12,128));body=raw[:-4]
    if zlib.crc32(body)!=struct.unpack('>I',raw[-4:])[0]:raise ValueError('CRC failed')
    return body[8:]

def loopback(data):
    from .session import fragments,reassemble
    return reassemble([decode(phy.channel(encode(f),db=23,seed=i+1)) for i,f in enumerate(fragments(data))])
