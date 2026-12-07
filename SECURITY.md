# Security policy

## What this project is

GeoRF-PQ is research software. Its security components are laboratory exercises. No release is approved for production, and `python -m georf.security.assurance --require-production` always fails by design. Do not use this software to protect anything that matters.

Details and limits are in [docs/assurance/SECURITY-ASSURANCE.md](docs/assurance/SECURITY-ASSURANCE.md).

## Reporting a problem

Report suspected vulnerabilities privately to the repository owner, using the hosting platform's private vulnerability reporting if it is enabled. Do not open a public issue for something that could put a user at risk.

Please include what you found, how to reproduce it, the commit or version, and the versions of Python, `cryptography` and OpenSSL.

Useful reports include:

- a record or handshake message that is accepted when it should be rejected;
- nonce reuse, state rollback or key material reaching the filesystem or a log;
- a path by which the production gate could pass;
- a way to make release verification accept modified, missing or extra files;
- input that makes a parser or decoder consume unbounded memory or time.

Not vulnerabilities in the sense of this policy: the absence of a validated cryptographic module, an approved RNG, a deployment PKI or an independent review. Those are known, stated limits.

## Handling secrets

- Never commit keys, certificates, tokens or captures of real signals.
- Library code writes no key or secret to disk. The OpenSSL labs create ephemeral keys in a temporary directory that is removed on exit; do not reuse them.
- The CRC in the frame formats and the SigMF metadata are not authentication.

## Supported versions

Only the current development line receives fixes. Releases up to 3.2.0rc1 are historical.
