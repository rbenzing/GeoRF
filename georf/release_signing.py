"""Detached ML-DSA-87 signatures over canonical SHA-384 artifact manifests.
Caller must supply an independently trusted public-key fingerprint. No embedded trust root.
For immutable staging directories only; installation and rollback state are external.
"""
import argparse, hashlib, hmac, json, re, tempfile
from pathlib import Path, PurePosixPath
from .assurance import openssl


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha384').hexdigest()


def key_fingerprint(key, private=False):
    args = ['pkey','-in',key]
    if not private: args.append('-pubin')
    der = openssl(*args,'-pubout','-outform','DER')
    # ML-DSA-87 OID 2.16.840.1.101.3.4.3.19, exact SPKI algorithm via text output.
    desc = openssl(*args,'-text_pub','-noout').decode()
    if not desc.startswith('ML-DSA-87'):
        raise ValueError('ML-DSA-87 key required')
    return hashlib.sha384(der).hexdigest()


def canonical(root, version):
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:rc[0-9]+)?',version):
        raise ValueError('invalid release version')
    root = Path(root)
    if root.is_symlink() or not root.is_dir(): raise ValueError('invalid artifact root')
    entries=[]
    for p in sorted(root.rglob('*')):
        if p.is_symlink(): raise ValueError('symlink not allowed')
        if p.is_dir(): continue
        if not p.is_file(): raise ValueError('nonregular artifact')
        name=p.relative_to(root).as_posix()
        if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',name):
            raise ValueError('unsafe artifact name')
        entries.append({'path':name,'sha384':digest(p),'size':p.stat().st_size})
    if not entries: raise ValueError('empty release')
    return (json.dumps({'format':'georf-release-v1','version':version,'files':entries},sort_keys=True,separators=(',',':'))+'\n').encode()


def sign(root, version, key, expected_pin):
    if not hmac.compare_digest(key_fingerprint(key,True),expected_pin):
        raise ValueError('signing key pin mismatch')
    manifest=canonical(root,version)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'manifest';p.write_bytes(manifest)
        sig=openssl('pkeyutl','-sign','-rawin','-inkey',key,'-in',p)
    if len(sig)!=4627: raise ValueError('unexpected signature length')
    return manifest,sig


def verify(root, version, public, expected_pin, manifest, signature):
    if not hmac.compare_digest(key_fingerprint(public),expected_pin):
        raise ValueError('untrusted release key')
    if len(manifest)>16*1024*1024 or len(signature)!=4627: raise ValueError('invalid signature input size')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);(p/'manifest').write_bytes(manifest);(p/'sig').write_bytes(signature)
        openssl('pkeyutl','-verify','-rawin','-pubin','-inkey',public,'-in',p/'manifest','-sigfile',p/'sig')
    if not hmac.compare_digest(canonical(root,version),manifest):
        raise ValueError('release content or version mismatch')
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=['sign','verify']);p.add_argument('root',type=Path);p.add_argument('version');p.add_argument('key',type=Path);p.add_argument('pin');p.add_argument('manifest',type=Path);p.add_argument('signature',type=Path);a=p.parse_args()
    for output in (a.manifest,a.signature):
        if output.resolve().is_relative_to(a.root.resolve()): p.error('manifest and signature must be outside artifact root')
    if a.operation=='sign':
        m,s=sign(a.root,a.version,a.key,a.pin)
        with a.manifest.open('xb') as f:f.write(m)
        with a.signature.open('xb') as f:f.write(s)
    else:
        verify(a.root,a.version,a.key,a.pin,a.manifest.read_bytes(),a.signature.read_bytes());print('Signature and staged artifact set verified')

if __name__=='__main__':main()
