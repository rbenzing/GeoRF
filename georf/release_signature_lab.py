"""Local ephemeral ML-DSA-87 signature test. Not a release trust root."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from .tls_lab import run


def validate():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        key, pub, message, sig = (p / n for n in ('key.pem', 'pub.pem', 'manifest', 'sig'))
        manifest = hashlib.sha384(b'example release artifact').hexdigest().encode() + b'  example.bin\n'
        message.write_bytes(manifest)
        run('genpkey', '-algorithm', 'ML-DSA-87', '-out', key)
        run('pkey', '-in', key, '-pubout', '-out', pub)
        run('pkeyutl', '-sign', '-rawin', '-inkey', key, '-in', message, '-out', sig)
        def verifies():
            result = subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-inkey',str(pub),'-in',str(message),'-sigfile',str(sig)], capture_output=True, timeout=20)
            return result.returncode == 0
        valid = verifies()
        size = sig.stat().st_size
        message.write_bytes(manifest + b'tampered')
        tamper = not verifies()
        message.write_bytes(manifest)
        damaged = bytearray(sig.read_bytes()); damaged[0] ^= 1; sig.write_bytes(damaged)
        damaged_rejected = not verifies()
        if not (valid and tamper and damaged_rejected):
            raise AssertionError('signature laboratory check failed')
        return dict(algorithm='ML-DSA-87', manifest_digest='SHA-384', signature_bytes=size, valid_signature=valid, modified_manifest_rejected=tamper, modified_signature_rejected=damaged_rejected, scope='ephemeral localhost test only; no release trust root or release authorization')

if __name__ == '__main__':
    print(json.dumps(validate(), indent=2))
