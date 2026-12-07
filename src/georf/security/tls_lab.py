# SPDX-License-Identifier: Apache-2.0
"""Localhost-only OpenSSL mutual TLS 1.3 check, optionally through the simulated modem.

Identities are ephemeral, pinned, self-signed leaf certificates made for the
test. This is not a deployment PKI and passing it is not a compliance result.
"""

import argparse
import json
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from .. import phy
from . import openssl
from .tls_bridge import BRIDGE_PROFILES, IQBridge

# name -> (TLS group, TLS signature algorithm, certificate key algorithm)
SECURITY_PROFILES = {
    "category3": ("X25519MLKEM768", "mldsa65", "ML-DSA-65"),
    "category5": ("SecP384r1MLKEM1024", "mldsa87", "ML-DSA-87"),
    "cnsa2": ("MLKEM1024", "mldsa87", "ML-DSA-87"),
}
CIPHER = "TLS_AES_256_GCM_SHA384"
DIRECT_TIMEOUT = 15
# A handshake with ML-DSA-87 certificates is about 65 kB: some 130 frames through the
# bridge, each decoded codeword by codeword. Direct connections finish in under a second.
BRIDGED_TIMEOUT = 90
REQUEST = b"GET / HTTP/1.0\r\n\r\n"
OK_RESPONSE = b"HTTP/1.0 200 ok"


def certificate(directory: Path, name: str, purpose: str, signature: str) -> tuple[Path, Path]:
    key = directory / (name + ".key")
    cert = directory / (name + ".pem")
    openssl.run(
        "req", "-x509", "-newkey", signature, "-noenc", "-keyout", key, "-out", cert,
        "-days", "1", "-subj", f"/CN={name}",
        "-addext", "basicConstraints=critical,CA:FALSE",
        "-addext", "keyUsage=critical,digitalSignature",
        "-addext", f"extendedKeyUsage={purpose}",
        "-addext", f"subjectAltName=DNS:{name}",
    )  # fmt: skip
    return key, cert


def wait_for_server(process: subprocess.Popen, log: Path, attempts: int = 100) -> None:
    for _ in range(attempts):
        if process.poll() is not None:
            raise RuntimeError("TLS server failed: " + log.read_text(errors="replace"))
        if "ACCEPT" in log.read_text(errors="replace"):
            return
        time.sleep(0.05)
    raise RuntimeError("TLS server startup timeout")


def stop(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def validate(over_iq: bool = False, profile: str = phy.DEFAULT_PROFILE, security: str = "cnsa2") -> dict:
    """Run one positive and several negative handshakes; raise if any check fails."""
    if security not in SECURITY_PROFILES:
        raise ValueError("unknown security profile")
    group_name, sig_name, signature = SECURITY_PROFILES[security]
    if security == "cnsa2" and over_iq:
        raise ValueError("strict profile is a localhost-only policy test")
    if profile not in BRIDGE_PROFILES:
        raise ValueError("unknown IQ profile")
    exe = openssl.executable()
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        server_key, server_cert = certificate(p, "localhost", "serverAuth", signature)
        client_key, client_cert = certificate(p, "georf-client", "clientAuth", signature)
        unknown_key, unknown_cert = certificate(p, "unknown-client", "clientAuth", signature)
        port = free_port()
        address = f"127.0.0.1:{port}"
        common = ["-tls1_3", "-groups", group_name, "-sigalgs", sig_name, "-ciphersuites", CIPHER]
        server = [
            exe, "s_server", "-accept", address, "-cert", str(server_cert), "-key", str(server_key),
            "-Verify", "1", "-verify_return_error", "-CAfile", str(client_cert),
            "-no-CApath", "-no-CAstore", "-www", *common,
        ]  # fmt: skip
        if security == "cnsa2":
            server += ["-num_tickets", "0", "-max_early_data", "0", "-recv_max_early_data", "0"]
        log_path = p / "server.log"
        with log_path.open("wb") as log:
            process = subprocess.Popen(server, stdout=log, stderr=log)
            try:
                wait_for_server(process, log_path)

                def client(
                    key=None,
                    cert=None,
                    host="localhost",
                    group=None,
                    endpoint=address,
                    override=None,
                    timeout=DIRECT_TIMEOUT,
                ):
                    options = common.copy()
                    if group:
                        options[options.index("-groups") + 1] = group
                    for flag, value in (override or {}).items():
                        if flag == "-tls1_3":
                            options = [
                                "-tls1_2", "-groups", "X25519",
                                "-sigalgs", "ecdsa_secp256r1_sha256:rsa_pss_rsae_sha256",
                            ]  # fmt: skip
                        else:
                            options[options.index(flag) + 1] = value
                    command = [
                        exe, "s_client", "-connect", endpoint, "-CAfile", str(server_cert),
                        "-no-CApath", "-no-CAstore", "-verify_return_error",
                        "-verify_hostname", host, "-brief", "-ign_eof", *options,
                    ]  # fmt: skip
                    if key:
                        command += ["-key", str(key), "-cert", str(cert)]
                    result = subprocess.run(command, input=REQUEST, capture_output=True, timeout=timeout)
                    return OK_RESPONSE in result.stdout, result.stderr.decode(errors="replace")

                def authenticated(ok: bool, detail: str) -> bool:
                    wanted = (group_name, "Signature type: " + sig_name, "Verification: OK")
                    return ok and all(item in detail for item in wanted)

                ok, detail = client(client_key, client_cert)
                if not authenticated(ok, detail) or "TLSv1.3" not in detail or CIPHER not in detail:
                    raise AssertionError("expected authenticated TLS 1.3: " + detail)
                results = {
                    "mutual_tls": ok,
                    "no_client_certificate_rejected": not client()[0],
                    "untrusted_client_rejected": not client(unknown_key, unknown_cert)[0],
                    "wrong_hostname_rejected": not client(client_key, client_cert, host="wrong.invalid")[0],
                    "classical_only_group_rejected": not client(client_key, client_cert, group="X25519")[0],
                }
                if security == "cnsa2":

                    def rejected(**kwargs) -> bool:
                        return not client(client_key, client_cert, **kwargs)[0]

                    results.update(
                        hybrid_group_rejected=rejected(group="SecP384r1MLKEM1024"),
                        lower_pqc_group_rejected=rejected(group="MLKEM768"),
                        lower_signature_rejected=rejected(override={"-sigalgs": "mldsa65"}),
                        alternate_cipher_rejected=rejected(
                            override={"-ciphersuites": "TLS_AES_128_GCM_SHA256"}
                        ),
                        tls12_rejected=rejected(override={"-tls1_3": "-tls1_2"}),
                    )
                if not all(results.values()):
                    raise AssertionError(results)
                bridge_metrics = None
                if over_iq:
                    with IQBridge(port, profile=profile) as bridge:
                        endpoint = f"127.0.0.1:{bridge.port}"
                        bridged = client(client_key, client_cert, endpoint=endpoint, timeout=BRIDGED_TIMEOUT)
                        if not authenticated(*bridged):
                            raise AssertionError("TLS over IQ failed")
                    bridge_metrics = bridge.metrics
                    if not bridge_metrics["frames"]:
                        raise AssertionError("no IQ frames")
                    results["tls_over_simulated_iq"] = True
                return {
                    "security_profile": security,
                    "results": results,
                    "negotiation": detail,
                    "openssl": openssl.run("version").decode().strip(),
                    "iq_bridge": bridge_metrics,
                    "iq_profile": profile if over_iq else None,
                    "scope": "localhost TLS with optional simulated IQ byte bridge; ephemeral pinned "
                    "leaf certificates; not production PKI or physical RF",
                }
            finally:
                stop(process)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iq", action="store_true", help="carry the handshake through the simulated modem")
    parser.add_argument("--profile", choices=BRIDGE_PROFILES, default=phy.DEFAULT_PROFILE)
    parser.add_argument("--security", choices=sorted(SECURITY_PROFILES), default="cnsa2")
    args = parser.parse_args()
    print(json.dumps(validate(args.iq, args.profile, args.security), indent=2))


if __name__ == "__main__":
    main()
