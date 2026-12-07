"""One-shot authenticated PQC transport demonstration; not a production protocol."""
import hashlib, json, subprocess, tempfile
from pathlib import Path
import numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from georf import generators,book,PSK,decode

def run(*args):
    subprocess.run(['openssl',*map(str,args)],check=True,capture_output=True)

def pack(*fields):
    return b''.join(len(x).to_bytes(4,'big')+x for x in fields)

def sign(key,data,sig): run('pkeyutl','-sign','-rawin','-inkey',key,'-in',data,'-out',sig)
def verify(pub,data,sig): run('pkeyutl','-verify','-rawin','-pubin','-inkey',pub,'-in',data,'-sigfile',sig)

def radio_link(data):
    # Each byte -> two base-81 indices -> two four-trit codewords.
    b=np.frombuffer(data,dtype=np.uint8).astype(int)
    indices=np.stack((b//81,b%81),axis=1).reshape(-1)
    G=generators()['resolved_product']; tx=PSK[book(G)[indices]]
    # Noiseless symbol-level test only, independent AWGN experiment in georf.py.
    received=decode(tx,G).reshape(-1,2)
    values=received[:,0]*81+received[:,1]
    if np.any(values>255): raise ValueError('invalid byte')
    return values.astype(np.uint8).tobytes(),tx.size

def main():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        # Both signing public keys are provisioned out of band in this local demo.
        for name,alg in [('receiver','ML-DSA-65'),('sender','ML-DSA-65'),('ephemeral','ML-KEM-768')]:
            run('genpkey','-algorithm',alg,'-out',p/(name+'.key'))
            run('pkey','-in',p/(name+'.key'),'-pubout','-out',p/(name+'.pub'))
        context=b'GeoRF-PQ/v0.1/ML-KEM-768/ML-DSA-65/AES-256-GCM'
        offer=pack(context,(p/'receiver.pub').read_bytes(),(p/'sender.pub').read_bytes(),(p/'ephemeral.pub').read_bytes())
        (p/'offer').write_bytes(offer)
        sign(p/'receiver.key',p/'offer',p/'offer.sig'); verify(p/'receiver.pub',p/'offer',p/'offer.sig')
        run('pkeyutl','-encap','-pubin','-inkey',p/'ephemeral.pub','-out',p/'kem.ct','-secret',p/'sender.secret')
        ct=(p/'kem.ct').read_bytes(); transcript=pack(offer,(p/'offer.sig').read_bytes(),ct)
        (p/'transcript').write_bytes(transcript)
        sign(p/'sender.key',p/'transcript',p/'sender.sig'); verify(p/'sender.pub',p/'transcript',p/'sender.sig')
        run('pkeyutl','-decap','-inkey',p/'ephemeral.key','-in',p/'kem.ct','-out',p/'receiver.secret')
        aad=hashlib.sha256(pack(transcript,(p/'sender.sig').read_bytes())).digest()
        def key(path): return HKDF(algorithm=hashes.SHA256(),length=32,salt=aad,info=context).derive(path.read_bytes())
        from os import urandom
        nonce=urandom(12); msg=b'GeoRF-PQ authenticated test packet'
        encrypted=AESGCM(key(p/'sender.secret')).encrypt(nonce,msg,aad)
        recovered,symbols=radio_link(nonce+encrypted)
        assert AESGCM(key(p/'receiver.secret')).decrypt(recovered[:12],recovered[12:],aad)==msg
        from cryptography.exceptions import InvalidTag
        bad=bytearray(recovered); bad[-1]^=1
        try: AESGCM(key(p/'receiver.secret')).decrypt(bad[:12],bad[12:],aad)
        except InvalidTag: pass
        else: raise AssertionError('tamper not rejected')
        print(json.dumps({'kem':'ML-KEM-768','signature':'ML-DSA-65 (both identities)','aead':'AES-256-GCM','kem_ciphertext_bytes':len(ct),'receiver_signature_bytes':(p/'offer.sig').stat().st_size,'sender_signature_bytes':(p/'sender.sig').stat().st_size,'payload_bytes':len(msg),'coded_payload_symbols':int(symbols),'noiseless_roundtrip':'PASS','tamper_rejection':'PASS','handshake_transport':'local only'},indent=2))
if __name__=='__main__': main()
