# v3.2 cryptographic assurance — NOT PRODUCTION AUTHORIZED

## Decision

Local implementation and validation only. The repository is not an accredited cryptographic module, a CA service, or an approved RNG. No defense or field deployment approval is asserted. `python -m georf.assurance --require-production` always fails closed; the historical research entry points remain available and must not be used as production endpoints.

| Gate | Implementation | Remaining evidence |
|---|---|---|
| Cryptographic migration | Custom research session upgraded to ML-KEM-1024, ML-DSA-87, SHA-384/HKDF-SHA384, AES-256-GCM; strict TLS now default | Independent review, retire or isolate historical compatibility modes, enforce approved module boundary across all code paths |
| Software signing | Canonical SHA-384 manifest, detached ML-DSA-87 signature, explicit trusted SPKI fingerprint and expected version, exact artifact-set comparison | Operator-controlled HSM or appropriate protected signer, approved keys, authorization, rollback state, trust-root distribution, signed release ceremony |
| PKI | Ephemeral ML-DSA-87 root and leaf issuance, usage and hostname verification, signed CRLs and localhost strict mutual TLS rejection of revoked peer | Persistent CA infrastructure, enrollment, issuance authorization, revocation publication and trusted freshness, protected CA keys, certificate profile audit and operations |
| Validated module | CLI and Python backend inventory, provider probe, SHA-384 executable fingerprint, hard production gate | Current CMVP certificate covering exact provider binary, platform, configuration and services; security policy and operational evidence. Local FIPS fetch unavailable |
| RNG assurance | OpenSSL RNG liveness and failure tests; no samples retained, algorithm inventory | SP 800-90A/B/C applicable validation, entropy and RBG evidence, approved-mode service indicators and module-specific startup/health-test evidence |

## Standards

- NSA CNSA suite: https://www.nsa.gov/resources/cnsa-suite/
- NIST FIPS 203: https://doi.org/10.6028/NIST.FIPS.203
- NIST FIPS 204: https://doi.org/10.6028/NIST.FIPS.204
- NIST SP 800-90A Rev 1: https://csrc.nist.gov/pubs/sp/800/90/a/r1/final
- NIST SP 800-90B: https://csrc.nist.gov/pubs/sp/800/90/b/final
- NIST SP 800-90C: https://csrc.nist.gov/pubs/sp/800/90/c/final
- CMVP entropy validation: https://csrc.nist.gov/projects/cryptographic-module-validation-program/entropy-validations
- CMVP validated modules: https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules
- OpenSSL certificate verification: https://docs.openssl.org/3.5/man1/openssl-verification-options/
- OpenSSL provider security policy guidance: https://docs.openssl.org/3.5/man7/OSSL_PROVIDER-FIPS/
- RFC 5280: https://www.rfc-editor.org/rfc/rfc5280

## Migration scope

The custom session protocol context changes from version 1 to version 2. Prior custom session transcripts are intentionally incompatible. Public IQ profiles, CRCs, simulation PRNGs and historical SHA-256 codebook fingerprints are not cryptographic trust mechanisms and remain unchanged for reproducibility. Explicit category3 and category5 TLS research profiles remain available. The default is strict standalone MLKEM1024 TLS with ML-DSA-87 and AES-256-GCM/SHA-384. This is still a localhost lab, not a deployment protocol. The Python cryptography package, OS RNG and OpenSSL CLI must be separately inventoried and assessed rather than assumed to share an approved module simply because version strings agree. No application RNG reseeding scheme, GPS entropy, statistical randomness claim or homegrown DRBG is introduced. Four random requests only show API liveness; the advertised RNG list is not evidence of which mechanism was actually used.

## Reproduce

```
python -m georf.tls_lab
python -m georf.pki_lab
python -m georf.assurance
python -m unittest discover -s tests -v
python -m georf.assurance --require-production  # expected nonzero
```

PKI tests exercise positive paths before revocation, negative purpose, name, missing and expired CRL cases, and live local TLS. The still-valid old CRL accepts the revoked client, a deliberate negative finding: deployments must enforce authenticated distribution, maximum CRL age and monotonically increasing CRL numbers with persistent rollback protection. Do not reuse ephemeral CA keys. No CRL publishing server or revocation state service is provided.

## Release signing operator guide

The signing utility operates on an immutable staging directory; manifest and signature are detached and must be outside that directory. Obtain a trusted ML-DSA-87 public-key fingerprint through an independent authorized channel. Do not accept a pin delivered solely by the untrusted artifact. Use an externally provisioned key. The tool currently reads a PEM key via OpenSSL CLI; HSM integration, production authorization and key lifecycle are not provided. Protect file permissions, avoid plaintext production keys and do not commit keys. Sign/verify commands (placeholder values):

```
python -m georf.release_signing sign STAGE 3.2.0rc1 SIGNER_KEY.pem TRUSTED_SHA384_SPKI_PIN manifest.json manifest.sig
python -m georf.release_signing verify STAGE 3.2.0rc1 SIGNER_PUBLIC.pem TRUSTED_SHA384_SPKI_PIN manifest.json manifest.sig
```

For a laboratory public-key fingerprint only: `python -c "from georf.release_signing import key_fingerprint; print(key_fingerprint('SIGNER_PUBLIC.pem'))"`. The fingerprint is SHA-384 over DER SPKI, not PEM text. Version must be supplied from a trusted update policy. Verification is for immutable content; it does not provide atomic deployment or protection against a concurrent writer. It rejects missing, extra, modified, unsafe-name or symlink artifacts and incorrect versions; it does not manage trusted update state. Do not extract untrusted archives without safe extraction controls. The distributed release ZIP itself is unsigned by a production identity. SHA384SUMS is a checksum, not proof of provenance.

## External acceptance

A reviewer must record the CMVP certificate ID and status, approved operational environment, provider binary/config identity, security policy, RNG validation identifiers and approved-mode evidence; review the actual deployment rather than this inventory. A signing and PKI owner must approve trust anchors, key custody, incident response, revocation and rollback protections. Production authorization remains blocked until separately reviewed. Physical RF, Lean, H3 dependency, hosted CI and owner license gates remain open. No external approval was performed here.
