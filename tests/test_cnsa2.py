import subprocess
import unittest
from georf import tls_lab, release_signature_lab


def available():
    try:
        return b'MLKEM1024' in subprocess.check_output(['openssl','list','-tls-groups'], stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False


class CNSA2Lab(unittest.TestCase):
    def test_profile_is_local(self):
        with self.assertRaises(ValueError):
            tls_lab.validate(over_iq=True, security='cnsa2')
    def test_unknown_policy(self):
        with self.assertRaises(ValueError):
            tls_lab.validate(security='invalid')
    @unittest.skipUnless(available(), 'OpenSSL MLKEM1024 TLS unavailable')
    def test_strict_negotiation(self):
        report = tls_lab.validate(security='cnsa2')
        self.assertEqual(report['security_profile'], 'cnsa2')
        self.assertEqual(len(report['results']), 10)
        self.assertTrue(all(report['results'].values()))
    @unittest.skipUnless(available(), 'OpenSSL PQC unavailable')
    def test_signing(self):
        report = release_signature_lab.validate()
        self.assertTrue(report['valid_signature'])
        self.assertTrue(report['modified_manifest_rejected'])
        self.assertTrue(report['modified_signature_rejected'])
