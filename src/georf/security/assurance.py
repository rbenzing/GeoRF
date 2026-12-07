# SPDX-License-Identifier: Apache-2.0
"""Provider inventory and RNG liveness. Never an accreditation decision.

Production authorization is deliberately unavailable: `require_production`
always raises. The inventory lists what is installed; it is not evidence of a
validated module, an approved mode of operation or an approved RNG.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from . import openssl

BLOCKERS = [
    "CMVP certificate and exact operational environment review",
    "approved-mode operation and per-service indicators",
    "entropy-source/RBG validation evidence",
    "independent authorization and production key custody",
]


def rng_probe() -> dict:
    """Check that the OpenSSL random service answers. Not an entropy or DRBG test."""
    samples = [openssl.run("rand", "48") for _ in range(4)]
    if any(len(s) != 48 or not any(s) for s in samples) or len(set(samples)) != 4:
        raise RuntimeError("random service liveness failed")
    return {
        "requests": 4,
        "bytes_per_request": 48,
        "liveness": True,
        "approved_rng": False,
        "scope": "local OpenSSL CLI only; no entropy assessment",
    }


def inventory() -> dict:
    from cryptography.hazmat.backends.openssl.backend import backend

    exe = Path(openssl.executable()).resolve(strict=True)
    result = {
        "python_crypto_backend": backend.openssl_version_text(),
        "openssl": openssl.run("version", "-a").decode(),
        "executable_sha384": hashlib.sha384(exe.read_bytes()).hexdigest(),
        "providers": openssl.run("list", "-providers", "-verbose").decode(),
        "advertised_rngs": openssl.run("list", "-random-generators").decode(),
        "rng": rng_probe(),
        "module_validated": False,
        "production_authorized": False,
        "blockers": BLOCKERS,
    }
    try:
        probe = openssl.run("list", "-random-generators", "-provider", "fips", "-propquery", "fips=yes")
        result["fips_fetch_probe"] = probe.decode()
    except subprocess.CalledProcessError:
        result["fips_fetch_probe"] = "unavailable"
    return result


def require_production() -> None:
    raise RuntimeError(
        "Production mode blocked: externally reviewed module, RNG, PKI and signing "
        "authorization not established"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-production", action="store_true")
    args = parser.parse_args()
    if args.require_production:
        require_production()
    print(json.dumps(inventory(), indent=2))


if __name__ == "__main__":
    main()
