# SPDX-License-Identifier: Apache-2.0
"""TLS, PKI, release-signing and assurance labs. Most need the OpenSSL command-line tool."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from georf.security import assurance, openssl, pki_lab, release_signature_lab, tls_lab
from georf.security import release_signing as signing

# A skipped test is not validation. CI sets GEORF_REQUIRE_OPENSSL=1 so that a
# missing or too-old OpenSSL fails the run instead of being skipped.
requires_openssl_pqc = unittest.skipUnless(
    os.environ.get("GEORF_REQUIRE_OPENSSL") == "1" or openssl.supports_pqc(),
    f"OpenSSL {openssl.MINIMUM_VERSION}+ with ML-KEM-1024 and ML-DSA-87 is not on PATH",
)


class PolicyTests(unittest.TestCase):
    """Checks that need no external tool."""

    def test_production_gate_always_fails_closed(self):
        with self.assertRaises(RuntimeError):
            assurance.require_production()

    def test_rng_probe_rejects_a_stuck_generator(self):
        with patch.object(openssl, "run", return_value=b"\x00" * 48), self.assertRaises(RuntimeError):
            assurance.rng_probe()

    def test_strict_profile_refuses_the_iq_bridge(self):
        with self.assertRaises(ValueError):
            tls_lab.validate(over_iq=True, security="cnsa2")

    def test_unknown_policy_or_profile(self):
        with self.assertRaises(ValueError):
            tls_lab.validate(security="invalid")
        with self.assertRaises(ValueError):
            tls_lab.validate(over_iq=True, profile="v1", security="category3")

    def test_missing_openssl_is_reported_clearly(self):
        with patch("shutil.which", return_value=None), self.assertRaises(RuntimeError) as caught:
            openssl.run("version")
        self.assertIn("3.5", str(caught.exception))


@requires_openssl_pqc
class OpenSSLLabTests(unittest.TestCase):
    def test_rng_liveness(self):
        report = assurance.rng_probe()
        self.assertTrue(report["liveness"])
        self.assertFalse(report["approved_rng"])

    def test_inventory_never_authorizes(self):
        report = assurance.inventory()
        self.assertFalse(report["production_authorized"])
        self.assertFalse(report["module_validated"])
        self.assertEqual(len(report["executable_sha384"]), 96)

    def test_strict_tls_negotiation(self):
        report = tls_lab.validate(security="cnsa2")
        self.assertEqual(report["security_profile"], "cnsa2")
        self.assertEqual(len(report["results"]), 10)
        self.assertTrue(all(report["results"].values()))

    def test_tls_through_the_simulated_modem(self):
        report = tls_lab.validate(over_iq=True, profile="v5", security="category5")
        self.assertTrue(report["results"]["tls_over_simulated_iq"])
        self.assertGreater(report["iq_bridge"]["frames"], 0)

    def test_pki_and_revocation(self):
        self.assertTrue(all(pki_lab.validate()["checks"].values()))

    def test_signature_lab(self):
        report = release_signature_lab.validate()
        self.assertTrue(report["valid_signature"])
        self.assertTrue(report["modified_manifest_rejected"])
        self.assertTrue(report["modified_signature_rejected"])
        self.assertEqual(report["signature_bytes"], signing.SIGNATURE_BYTES)

    def test_release_signing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            root = p / "stage"
            root.mkdir()
            artifact = root / "app.bin"
            artifact.write_bytes(b"example")
            key, public, wrong = p / "key", p / "pub", p / "wrong"
            openssl.run("genpkey", "-algorithm", "ML-DSA-87", "-out", key)
            openssl.run("pkey", "-in", key, "-pubout", "-out", public)
            pin = signing.key_fingerprint(public)
            manifest, signature = signing.sign(root, "3.2.0rc1", key, pin)
            self.assertTrue(signing.verify(root, "3.2.0rc1", public, pin, manifest, signature))
            with self.assertRaises(ValueError):
                signing.verify(root, "3.1.0rc1", public, pin, manifest, signature)
            with self.assertRaises(ValueError):
                signing.verify(root, "3.2.0rc1", public, "0" * 96, manifest, signature)
            damaged = signature[:-1] + bytes([signature[-1] ^ 1])
            with self.assertRaises(subprocess.CalledProcessError):
                signing.verify(root, "3.2.0rc1", public, pin, manifest, damaged)
            with self.assertRaises(subprocess.CalledProcessError):
                signing.verify(root, "3.2.0rc1", public, pin, manifest + b" ", signature)
            artifact.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                signing.verify(root, "3.2.0rc1", public, pin, manifest, signature)
            artifact.write_bytes(b"example")
            (root / "extra").touch()
            with self.assertRaises(ValueError):
                signing.verify(root, "3.2.0rc1", public, pin, manifest, signature)
            (root / "extra").unlink()
            artifact.unlink()
            with self.assertRaises(ValueError):
                signing.verify(root, "3.2.0rc1", public, pin, manifest, signature)
            openssl.run("genpkey", "-algorithm", "ML-DSA-65", "-out", wrong)
            with self.assertRaises(ValueError):
                signing.key_fingerprint(wrong, True)


class ManifestTests(unittest.TestCase):
    def test_canonical_manifest_rules(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "stage"
            root.mkdir()
            with self.assertRaises(ValueError):
                signing.canonical(root, "3.2.0rc1")  # empty release
            (root / "a.bin").write_bytes(b"a")
            first = signing.canonical(root, "3.2.0rc1")
            self.assertEqual(first, signing.canonical(root, "3.2.0rc1"))
            self.assertIn(b'"format":"georf-release-v1"', first)
            for version in ("3.2", "v3.2.0", "3.2.0-rc1", "../3.2.0"):
                with self.assertRaises(ValueError):
                    signing.canonical(root, version)
            (root / "bad name").write_bytes(b"x")
            with self.assertRaises(ValueError):
                signing.canonical(root, "3.2.0rc1")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            root = p / "stage"
            root.mkdir()
            (p / "outside").touch()
            try:
                (root / "symlink").symlink_to(p / "outside")
            except OSError:
                self.skipTest("symlink creation is not permitted on this system")
            with self.assertRaises(ValueError):
                signing.canonical(root, "3.2.0rc1")


if __name__ == "__main__":
    unittest.main()
