# SPDX-License-Identifier: Apache-2.0
"""The one place that invokes the OpenSSL command-line tool.

The TLS, PKI and release-signing labs need OpenSSL 3.5 or later on PATH, with
ML-KEM and ML-DSA. The custom session does not: it uses the `cryptography`
package in process. The two are separate cryptographic module boundaries.
"""

import shutil
import subprocess
from functools import cache

MINIMUM_VERSION = "3.5"


def executable() -> str:
    path = shutil.which("openssl")
    if not path:
        raise RuntimeError(f"OpenSSL unavailable: version {MINIMUM_VERSION} or later is required on PATH")
    return path


def run(*args, data: bytes | None = None, timeout: float = 30) -> bytes:
    """Run `openssl args` and return stdout; raise CalledProcessError on failure."""
    command = [executable(), *map(str, args)]
    return subprocess.run(command, input=data, capture_output=True, timeout=timeout, check=True).stdout


def succeeds(*args, data: bytes | None = None, timeout: float = 30) -> bool:
    command = [executable(), *map(str, args)]
    return subprocess.run(command, input=data, capture_output=True, timeout=timeout).returncode == 0


@cache
def supports_pqc() -> bool:
    """True when the tool on PATH offers ML-KEM-1024 for TLS and ML-DSA-87 signatures."""
    try:
        groups = run("list", "-tls-groups", timeout=10)
        signatures = run("list", "-signature-algorithms", timeout=10)
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return False
    return b"MLKEM1024" in groups and b"ML-DSA-87" in signatures
