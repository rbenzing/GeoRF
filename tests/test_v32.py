import tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from georf import assurance, release_signing as signing, pki_lab, session
from georf.tls_lab import validate

class AssuranceTests(unittest.TestCase):
    def test_rng(self):
        r=assurance.rng_probe();self.assertTrue(r['liveness']);self.assertFalse(r['approved_rng'])
    def test_rng_failure(self):
        with patch.object(assurance,'openssl',return_value=b'\x00'*48):
            with self.assertRaises(RuntimeError):assurance.rng_probe()
    def test_gate(self):
        with self.assertRaises(RuntimeError):assurance.require_production()
    def test_session_migrated(self):
        self.assertIn(b'ML-KEM-1024/ML-DSA-87',session.CTX)
        a,b=session.handshake(lambda data:data)
        self.assertEqual(len(a.sid),48);self.assertEqual(b.open(a.seal(b'hello')),b'hello')
    def test_pki(self):
        self.assertTrue(all(pki_lab.validate()['checks'].values()))
    def test_signing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);root=p/'stage';root.mkdir();artifact=root/'app.bin';artifact.write_bytes(b'example')
            key=p/'key';pub=p/'pub';wrong=p/'wrong'
            assurance.openssl('genpkey','-algorithm','ML-DSA-87','-out',key)
            assurance.openssl('pkey','-in',key,'-pubout','-out',pub)
            pin=signing.key_fingerprint(pub)
            m,s=signing.sign(root,'3.2.0rc1',key,pin)
            self.assertTrue(signing.verify(root,'3.2.0rc1',pub,pin,m,s))
            with self.assertRaises(ValueError):signing.verify(root,'3.1.0rc1',pub,pin,m,s)
            with self.assertRaises(ValueError):signing.verify(root,'3.2.0rc1',pub,'0'*96,m,s)
            with self.assertRaises(subprocess.CalledProcessError):signing.verify(root,'3.2.0rc1',pub,pin,m,s[:-1]+bytes([s[-1]^1]))
            with self.assertRaises(subprocess.CalledProcessError):signing.verify(root,'3.2.0rc1',pub,pin,m+b' ',s)
            artifact.write_bytes(b'modified')
            with self.assertRaises(ValueError):signing.verify(root,'3.2.0rc1',pub,pin,m,s)
            artifact.write_bytes(b'example');(root/'extra').touch()
            with self.assertRaises(ValueError):signing.verify(root,'3.2.0rc1',pub,pin,m,s)
            (root/'extra').unlink();artifact.unlink()
            with self.assertRaises(ValueError):signing.verify(root,'3.2.0rc1',pub,pin,m,s)
            assurance.openssl('genpkey','-algorithm','ML-DSA-65','-out',wrong)
            with self.assertRaises(ValueError):signing.key_fingerprint(wrong,True)
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);root=p/'stage';root.mkdir();(p/'outside').touch()
            try:(root/'symlink').symlink_to(p/'outside')
            except OSError:self.skipTest('symlink not supported')
            with self.assertRaises(ValueError):signing.canonical(root,'3.2.0rc1')
