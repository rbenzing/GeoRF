# SPDX-License-Identifier: Apache-2.0
"""Ephemeral ML-DSA-87 CA, issuance and fail-closed CRL verification exercise.

Not an operational CA: there is no persistent key custody, enrollment or CRL
publishing. The exercise also shows that an old but unexpired CRL still accepts
a revoked peer, which is why deployments need trusted CRL freshness.
"""

import json
import subprocess
import tempfile
import time
from pathlib import Path

from . import openssl
from .tls_lab import OK_RESPONSE, REQUEST, free_port, stop, wait_for_server

CA_CONFIG = """[ca]
default_ca = CA
[CA]
dir = {directory}
database = $dir/index
new_certs_dir = $dir/newcerts
certificate = $dir/ca.pem
private_key = $dir/ca.key
serial = $dir/serial
crlnumber = $dir/crlnumber
default_md = sha384
default_days = 2
default_crl_days = 1
policy = policy
unique_subject = no
copy_extensions = none
[policy]
commonName = supplied
[server]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
subjectAltName = DNS:localhost
[client]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
"""


def validate() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "newcerts").mkdir()
        (p / "index").touch()
        (p / "serial").write_text("1000\n")
        (p / "crlnumber").write_text("1000\n")
        config = p / "ca.cnf"
        config.write_text(CA_CONFIG.format(directory=p.as_posix()))
        openssl.run(
            "req", "-x509", "-newkey", "ML-DSA-87", "-noenc", "-keyout", p / "ca.key", "-out", p / "ca.pem",
            "-days", "3", "-subj", "/CN=GeoRF ephemeral lab CA",
            "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-addext", "subjectKeyIdentifier=hash",
        )  # fmt: skip

        def issue(name: str, role: str) -> None:
            openssl.run(
                "req", "-new", "-newkey", "ML-DSA-87", "-noenc",
                "-keyout", p / (name + ".key"), "-out", p / (name + ".csr"), "-subj", "/CN=" + name,
            )  # fmt: skip
            openssl.run(
                "ca", "-batch", "-config", config, "-extensions", role,
                "-in", p / (name + ".csr"), "-out", p / (name + ".pem"), "-notext",
            )  # fmt: skip

        def make_crl(name: str) -> None:
            openssl.run("ca", "-config", config, "-gencrl", "-out", p / name)

        def check(
            name: str, role: str, crl: str | None = "fresh.crl", host: str | None = None, extra=()
        ) -> bool:
            args = ["verify", "-trusted", p / "ca.pem", "-x509_strict", "-check_ss_sig", "-crl_check_all"]
            args += ["-purpose", role]
            if crl:
                args += ["-CRLfile", p / crl]
            if host:
                args += ["-verify_hostname", host]
            return openssl.succeeds(*args, *extra, p / (name + ".pem"))

        issue("server", "server")
        issue("client", "client")
        issue("other", "client")
        make_crl("fresh.crl")
        checks = {
            "server_chain": check("server", "sslserver", host="localhost"),
            "client_chain": check("client", "sslclient"),
            "wrong_hostname_rejected": not check("server", "sslserver", host="wrong.invalid"),
            "wrong_purpose_rejected": not check("client", "sslserver"),
            "missing_crl_rejected": not check("client", "sslclient", None),
        }
        # Move the clock past the one-day CRL lifetime but inside the two-day certificate lifetime.
        later = ("-attime", str(int(time.time()) + 90000))
        checks["expired_crl_rejected"] = not check("client", "sslclient", extra=later)
        openssl.run("ca", "-config", config, "-revoke", p / "client.pem", "-crl_reason", "keyCompromise")
        make_crl("revoked.crl")
        checks["revoked_client_rejected"] = not check("client", "sslclient", "revoked.crl")
        checks["unrevoked_client_accepted"] = check("other", "sslclient", "revoked.crl")
        checks["previous_crl_still_accepts_client"] = check("client", "sslclient", "fresh.crl")

        # The same CRL policy in a real localhost TLS handshake.
        common = [
            "-tls1_3", "-groups", "MLKEM1024", "-sigalgs", "mldsa87",
            "-ciphersuites", "TLS_AES_256_GCM_SHA384",
            "-CAfile", str(p / "ca.pem"), "-no-CApath", "-no-CAstore",
            "-crl_check_all", "-CRL", str(p / "revoked.crl"), "-verify_return_error",
        ]  # fmt: skip
        exe = openssl.executable()
        address = f"127.0.0.1:{free_port()}"
        log_path = p / "server.log"
        with log_path.open("wb") as log:
            server = [
                exe, "s_server", "-accept", address, "-cert", str(p / "server.pem"),
                "-key", str(p / "server.key"), "-Verify", "1", "-www", "-num_tickets", "0", *common,
            ]  # fmt: skip
            process = subprocess.Popen(server, stdout=log, stderr=log)
            try:
                wait_for_server(process, log_path)

                def connect(name: str) -> bool:
                    command = [
                        exe, "s_client", "-connect", address, "-verify_hostname", "localhost",
                        "-cert", str(p / (name + ".pem")), "-key", str(p / (name + ".key")),
                        "-brief", "-ign_eof", *common,
                    ]  # fmt: skip
                    result = subprocess.run(command, input=REQUEST, capture_output=True, timeout=10)
                    return OK_RESPONSE in result.stdout

                checks["tls_unrevoked_peer_accepted"] = connect("other")
                checks["tls_revoked_peer_rejected"] = not connect("client")
            finally:
                stop(process)
        if not all(checks.values()):
            raise AssertionError(checks)
        return {
            "checks": checks,
            "scope": "ephemeral CA, offline path validation and localhost mutual TLS; no production "
            "enrollment, custody, CRL distribution or rollback protection",
        }


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
