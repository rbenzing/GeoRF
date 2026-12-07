"""Experimental mutually authenticated PQC handshake and ordered AEAD records.
Not a standardized protocol; only for laboratory evaluation.
"""
import hashlib,os,struct,subprocess,tempfile,threading
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from . import phy
CTX=b'GeoRF-PQ/2/ML-KEM-1024/ML-DSA-87/AES-256-GCM'
LIMIT=2**32; MAX_RECORD=8192; FRAG=512; MAX_MESSAGE=32768

def pack(*parts): return b''.join(struct.pack('>I',len(p))+p for p in parts)
def unpack(raw,n):
    if len(raw)>MAX_MESSAGE:raise ValueError('message too large')
    parts=[]; i=0
    for _ in range(n):
        if i+4>len(raw):raise ValueError('truncated field')
        k=struct.unpack('>I',raw[i:i+4])[0]; i+=4
        if i+k>len(raw):raise ValueError('truncated value')
        parts.append(raw[i:i+k]);i+=k
    if i!=len(raw):raise ValueError('trailing bytes')
    return parts

def run(*args): subprocess.run(['openssl',*map(str,args)],check=True,capture_output=True,timeout=30)
def keygen(p,name,alg):
    key=p/(name+'.key');pub=p/(name+'.pub');run('genpkey','-algorithm',alg,'-out',key);run('pkey','-in',key,'-pubout','-out',pub);return key,pub.read_bytes()
def sign(p,key,data):
    (p/'data').write_bytes(data);run('pkeyutl','-sign','-rawin','-inkey',key,'-in',p/'data','-out',p/'sig');return (p/'sig').read_bytes()
def verify(p,pub,data,sig):
    for name,val in [('pub',pub),('data',data),('sig',sig)]: (p/name).write_bytes(val)
    run('pkeyutl','-verify','-rawin','-pubin','-inkey',p/'pub','-in',p/'data','-sigfile',p/'sig')

def fragments(data):
    if not 0<len(data)<=MAX_MESSAGE:raise ValueError('invalid message size')
    count=(len(data)+FRAG-1)//FRAG;mid=os.urandom(8)
    return [mid+struct.pack('>HHI',i,count,len(data))+data[i*FRAG:(i+1)*FRAG] for i in range(count)]
def reassemble(parts):
    if not parts or len(parts)>MAX_MESSAGE//FRAG:raise ValueError('fragment count')
    seen={};first=None
    for f in parts:
        if len(f)<16:raise ValueError('fragment truncated')
        i,n,total=struct.unpack('>HHI',f[8:16]);meta=(f[:8],n,total)
        if first is None:first=meta
        if meta!=first or not 0<total<=MAX_MESSAGE or n!=(total+FRAG-1)//FRAG or i>=n or i in seen or len(f[16:])!=min(FRAG,total-i*FRAG):raise ValueError('invalid fragment')
        seen[i]=f[16:]
    if len(seen)!=first[1]:raise ValueError('missing fragment')
    return b''.join(seen[i] for i in range(first[1]))

class Session:
    def __init__(self,secret,transcript,initiator):
        if not isinstance(secret,bytes) or len(secret)!=32 or not isinstance(transcript,bytes) or not transcript:raise ValueError("invalid session material")
        self._send_lock=threading.Lock();self._recv_lock=threading.Lock()
        self.sid=hashlib.sha384(transcript).digest(); km=HKDF(algorithm=hashes.SHA384(),length=72,salt=self.sid,info=CTX).derive(secret)
        a,b=km[:36],km[36:];self.tx,self.rx=(a,b) if initiator else (b,a);self.send_seq=self.recv_seq=0
    def __copy__(self):raise TypeError("session state cannot be copied")
    def __deepcopy__(self,memo):raise TypeError("session state cannot be copied")
    def __reduce_ex__(self,protocol):raise TypeError("session state cannot be serialized")
    def seal(self,data):
        with self._send_lock:return self._seal(data)
    def _seal(self,data):
        if not isinstance(data,bytes):raise ValueError("invalid payload")
        if len(data)>MAX_RECORD or self.send_seq>=LIMIT:raise ValueError('record limit; new handshake required')
        seq=self.send_seq.to_bytes(8,'big');ct=AESGCM(self.tx[:32]).encrypt(self.tx[32:]+seq,data,self.sid+seq);self.send_seq+=1;return seq+ct
    def open(self,record):
        with self._recv_lock:return self._open(record)
    def _open(self,record):
        if not isinstance(record,bytes):raise ValueError("invalid record type")
        if not 24<=len(record)<=MAX_RECORD+24:raise ValueError('invalid record')
        seq=record[:8];n=int.from_bytes(seq,'big')
        if n!=self.recv_seq or n>=LIMIT:raise ValueError('replay, reorder or record limit')
        out=AESGCM(self.rx[:32]).decrypt(self.rx[32:]+seq,record[8:],self.sid+seq);self.recv_seq+=1;return out

def loopback(data): return reassemble([phy.decode(phy.channel(phy.encode(f),db=23,seed=i+1)) for i,f in enumerate(fragments(data))])
def handshake(link=loopback):
    # Local identities are preprovisioned in this demo; all protocol messages traverse link.
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);ik,ip=keygen(p,'initiator','ML-DSA-87');rk,rp=keygen(p,'responder','ML-DSA-87');ek,ep=keygen(p,'ephemeral','ML-KEM-1024')
        challenge=os.urandom(32);got=link(challenge)
        if len(got)!=32:raise ValueError('challenge length')
        offer=pack(CTX,got,ip,rp,ep);sig=sign(p,rk,offer);o,s=unpack(link(pack(offer,sig)),2);verify(p,rp,o,s)
        ctx,ch,ip2,rp2,ep2=unpack(o,5)
        if (ctx,ch,ip2,rp2)!=(CTX,challenge,ip,rp):raise ValueError('offer mismatch')
        (p/'kem.pub').write_bytes(ep2);run('pkeyutl','-encap','-pubin','-inkey',p/'kem.pub','-out',p/'ct','-secret',p/'is');ct=(p/'ct').read_bytes()
        response=pack(o,s,ct);rs=sign(p,ik,response);ct2,rs2=unpack(link(pack(ct,rs)),2);response2=pack(offer,sig,ct2);verify(p,ip,response2,rs2)
        if len(ct2)!=1568:raise ValueError('KEM size')
        (p/'ct2').write_bytes(ct2);run('pkeyutl','-decap','-inkey',ek,'-in',p/'ct2','-out',p/'rs')
        i=Session((p/'is').read_bytes(),pack(response,rs),True);r=Session((p/'rs').read_bytes(),pack(response2,rs2),False)
        if r.open(link(i.seal(b'initiator confirmation')))!=b'initiator confirmation':raise ValueError('key confirmation')
        if i.open(link(r.seal(b'responder confirmation')))!=b'responder confirmation':raise ValueError('key confirmation')
        return i,r
