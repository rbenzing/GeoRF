# SPDX-License-Identifier: Apache-2.0
"""Detached ML-DSA-87 signatures over canonical SHA-384 artifact manifests.

The caller supplies an independently trusted public-key fingerprint; no trust
root is embedded. For immutable staging directories only. Installation, key
custody and rollback state are outside this tool.
"""

import argparse
import hashlib
import hmac
import json
import re
import tempfile
from pathlib import Path

from . import openssl

SIGNATURE_BYTES = 4627  # ML-DSA-87, FIPS 204
MAX_MANIFEST = 16 * 1024 * 1024


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha384").hexdigest()


def key_fingerprint(key, private: bool = False) -> str:
    """SHA-384 over the DER SubjectPublicKeyInfo of an ML-DSA-87 key."""
    args = ["pkey", "-in", key]
    if not private:
        args.append("-pubin")
    der = openssl.run(*args, "-pubout", "-outform", "DER")
    description = openssl.run(*args, "-text_pub", "-noout").decode()
    if not description.startswith("ML-DSA-87"):
        raise ValueError("ML-DSA-87 key required")
    return hashlib.sha384(der).hexdigest()


def canonical(root, version: str) -> bytes:
    """Canonical manifest of every file under root: path, SHA-384 and size."""
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:rc[0-9]+)?", version):
        raise ValueError("invalid release version")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("invalid artifact root")
    entries = []
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("symlink not allowed")
        if p.is_dir():
            continue
        if not p.is_file():
            raise ValueError("nonregular artifact")
        name = p.relative_to(root).as_posix()
        if not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", name):
            raise ValueError("unsafe artifact name")
        entries.append({"path": name, "sha384": digest(p), "size": p.stat().st_size})
    if not entries:
        raise ValueError("empty release")
    manifest = {"format": "georf-release-v1", "version": version, "files": entries}
    return (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()


def sign(root, version: str, key, expected_pin: str) -> tuple[bytes, bytes]:
    if not hmac.compare_digest(key_fingerprint(key, True), expected_pin):
        raise ValueError("signing key pin mismatch")
    manifest = canonical(root, version)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "manifest"
        path.write_bytes(manifest)
        signature = openssl.run("pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", path)
    if len(signature) != SIGNATURE_BYTES:
        raise ValueError("unexpected signature length")
    return manifest, signature


def verify(root, version: str, public, expected_pin: str, manifest: bytes, signature: bytes) -> bool:
    """Check the key pin, the signature, and that the staged files match the manifest exactly."""
    if not hmac.compare_digest(key_fingerprint(public), expected_pin):
        raise ValueError("untrusted release key")
    if len(manifest) > MAX_MANIFEST or len(signature) != SIGNATURE_BYTES:
        raise ValueError("invalid signature input size")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "manifest").write_bytes(manifest)
        (p / "sig").write_bytes(signature)
        openssl.run(
            "pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", public,
            "-in", p / "manifest", "-sigfile", p / "sig",
        )  # fmt: skip
    if not hmac.compare_digest(canonical(root, version), manifest):
        raise ValueError("release content or version mismatch")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["sign", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("version")
    parser.add_argument("key", type=Path)
    parser.add_argument("pin")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("signature", type=Path)
    args = parser.parse_args()
    for output in (args.manifest, args.signature):
        if output.resolve().is_relative_to(args.root.resolve()):
            parser.error("manifest and signature must be outside artifact root")
    if args.operation == "sign":
        manifest, signature = sign(args.root, args.version, args.key, args.pin)
        with args.manifest.open("xb") as f:
            f.write(manifest)
        with args.signature.open("xb") as f:
            f.write(signature)
    else:
        verify(
            args.root, args.version, args.key, args.pin,
            args.manifest.read_bytes(), args.signature.read_bytes(),
        )  # fmt: skip
        print("Signature and staged artifact set verified")


if __name__ == "__main__":
    main()
