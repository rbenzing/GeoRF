# SPDX-License-Identifier: Apache-2.0
"""Local ephemeral ML-DSA-87 signature test with the OpenSSL tool. Not a release trust root."""

import hashlib
import json
import tempfile
from pathlib import Path

from . import openssl


def validate() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        key, public, message, signature = (p / n for n in ("key.pem", "pub.pem", "manifest", "sig"))
        manifest = hashlib.sha384(b"example release artifact").hexdigest().encode() + b"  example.bin\n"
        message.write_bytes(manifest)
        openssl.run("genpkey", "-algorithm", "ML-DSA-87", "-out", key)
        openssl.run("pkey", "-in", key, "-pubout", "-out", public)
        openssl.run("pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", message, "-out", signature)

        def verifies() -> bool:
            return openssl.succeeds(
                "pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", public,
                "-in", message, "-sigfile", signature,
            )  # fmt: skip

        valid = verifies()
        size = signature.stat().st_size
        message.write_bytes(manifest + b"tampered")
        manifest_rejected = not verifies()
        message.write_bytes(manifest)
        damaged = bytearray(signature.read_bytes())
        damaged[0] ^= 1
        signature.write_bytes(damaged)
        signature_rejected = not verifies()
        if not (valid and manifest_rejected and signature_rejected):
            raise AssertionError("signature laboratory check failed")
        return {
            "algorithm": "ML-DSA-87",
            "manifest_digest": "SHA-384",
            "signature_bytes": size,
            "valid_signature": valid,
            "modified_manifest_rejected": manifest_rejected,
            "modified_signature_rejected": signature_rejected,
            "scope": "ephemeral localhost test only; no release trust root or release authorization",
        }


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
