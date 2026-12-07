"""Short polar mother-code reference, using the NR reliability order.
Not a full 5G channel: no CRC, rate matching or interleaving.
"""
import numpy as np
from .glued import GluedCode
from .delay import ml_channel
# Table 5.3.1.2-1, 38.212, restricted to indices <32; least reliable first.
ORDER=(0,1,2,4,8,16,3,5,9,6,17,10,18,12,20,24,7,11,19,13,14,21,26,25,22,28,15,23,27,29,30,31)
def polar_words():
    g=np.array([[1]],dtype=np.uint8)
    for _ in range(5):g=np.kron(g,np.array([[1,0],[1,1]],dtype=np.uint8))
    bits=((np.arange(256)[:,None]>>np.arange(7,-1,-1))&1)
    return (bits@g[sorted(ORDER[-8:])])%2

def books():
    bits=polar_words().astype(float)
    polar=((1-2*bits[:,::2])+1j*(1-2*bits[:,1::2]))/np.sqrt(2)
    geo=np.column_stack((GluedCode(affine=True).book[:256],np.ones(256)))
    return {'geo_5psk_padded':geo,'nr_order_polar_qpsk':polar}

def benchmark(frames=4000,seed=221):
    rng=np.random.default_rng(seed); b=books();results=[]
    for db in (-4,-2,0,2):
        for fading in (False,True):
            errs={k:0 for k in b}; discordance=[0,0]
            for start in range(0,frames,256):
                n=min(256,frames-start);ids=rng.integers(0,256,n);shape=(n,16)
                noise=(rng.normal(size=shape)+1j*rng.normal(size=shape))*np.sqrt(10**(-db/10)/2)
                h=(rng.normal(size=shape)+1j*rng.normal(size=shape))/np.sqrt(2) if fading else np.ones(shape)
                wrong=[]
                for key,book in b.items():
                    y=h*book[ids]+noise
                    # All candidate symbols have unit energy; identical energy terms cancel.
                    err=ml_channel(y*h.conj(),book)!=ids;errs[key]+=int(err.sum());wrong.append(err)
                discordance[0]+=int((wrong[0]&~wrong[1]).sum());discordance[1]+=int((wrong[1]&~wrong[0]).sum())
            results.append(dict(esn0_db=db,channel='rayleigh_oracle' if fading else 'awgn',frames=frames,errors=errs,geo_only_error=discordance[0],polar_only_error=discordance[1]))
    return dict(seed=seed,information_bits=8,complex_symbols=16,energy_per_block=16,results=results,scope='NR reliability-order mother code only; exact ML; no full NR, LDPC or OTFS comparison')
