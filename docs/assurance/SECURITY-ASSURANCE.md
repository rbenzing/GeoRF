# Security assurance: not production authorized

## Decision

Local implementation and local validation only. The repository is not an accredited cryptographic module, a CA service or an approved random-number generator. No defence or field deployment approval is asserted.

`python -m georf.security.assurance --require-production` always fails closed. It is the production gate, and nothing in this repository can open it.

| Area | What exists | What is still missing |
|---|---|---|
| Algorithms | The session uses ML-KEM-1024, ML-DSA-87, HKDF-SHA-384 and AES-256-GCM, in process. Strict TLS 1.3 with ML-KEM-1024 and ML-DSA-87 is the default lab profile | Independent review; an approved module boundary across every code path |
| Software signing | Canonical SHA-384 manifest, detached ML-DSA-87 signature, pinned public-key fingerprint, expected version, exact file-set comparison | A protected signer, approved keys, authorization, rollback state, trust-root distribution, a signing ceremony |
| PKI | Ephemeral ML-DSA-87 root and leaf issuance, usage and hostname checks, signed CRLs, and rejection of a revoked peer in localhost mutual TLS | A persistent CA, enrollment, issuance authorization, revocation publication with trusted freshness, protected CA keys, a certificate-profile audit |
| Validated module | Inventory of the OpenSSL tool and the Python backend, provider probe, SHA-384 of the executable | A current CMVP certificate for the exact binary, platform, configuration and services, with its security policy and operational evidence |
| RNG | A liveness probe of the OpenSSL random service and a failure test. No samples are kept | SP 800-90A/B/C validation, entropy evidence, approved-mode indicators, startup and health-test evidence |

## The custom session

`georf.security.session` is a laboratory handshake and record layer. It is not a standard protocol and has had no independent review.

- **Handshake.** Three messages: a challenge; an offer signed by the responder that carries both identities and an ephemeral ML-KEM-1024 key; and a KEM ciphertext signed by the initiator over the whole exchange. Both sides then confirm the key.
- **Keys.** HKDF-SHA-384 over the KEM secret, salted with the SHA-384 of the transcript, gives one AES-256-GCM key and one 4-byte nonce prefix per direction.
- **Records.** The 96-bit nonce is the prefix and the 8-byte sequence number, the deterministic construction of SP 800-38D. Records are accepted strictly in order; a replayed, reordered or altered record is rejected and does not advance the state.
- **Limit.** 2²⁴ records per direction per key, inside the 2^24.5 full-size records that RFC 8446 section 5.5 allows. There is no rekey; at the limit the session refuses.
- **In process.** All of it runs through the `cryptography` package. No key or secret is written to disk and no subprocess is started. A test enforces this.
- **Context.** The protocol context is `GeoRF-PQ/3/…`. Version 3 changed the public-key encoding, so earlier transcripts are intentionally incompatible.
- **Limits of the demo.** `handshake` plays both parties in one process. Session objects refuse to be copied or pickled, which guards against accidental nonce reuse but not against deliberate state rollback, fork or restart.

## Two module boundaries

The session uses the `cryptography` wheel and its bundled library. The TLS, PKI and signing labs use the OpenSSL tool on `PATH`, through `security/openssl.py`. These are separate cryptographic modules. They must be inventoried and assessed separately; matching version strings prove nothing. Neither is claimed to be validated.

No application-level reseeding, GPS entropy, statistical randomness claim or home-made DRBG exists. Four random requests show only that the service answers. The advertised generator list is not evidence of which mechanism was used.

## Standards

- NSA CNSA 2.0: see [CNSA2-ALIGNMENT.md](CNSA2-ALIGNMENT.md) for the documents and revisions.
- NIST FIPS 203: <https://doi.org/10.6028/NIST.FIPS.203>; FIPS 204: <https://doi.org/10.6028/NIST.FIPS.204>
- NIST SP 800-38D (GCM); SP 800-90A Rev. 1, 800-90B and 800-90C (random bit generation): <https://csrc.nist.gov/pubs/sp/800/90/a/r1/final>, <https://csrc.nist.gov/pubs/sp/800/90/b/final>, <https://csrc.nist.gov/pubs/sp/800/90/c/final>
- CMVP validated modules and entropy validations: <https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules>, <https://csrc.nist.gov/projects/cryptographic-module-validation-program/entropy-validations>
- RFC 5280 (certificates and CRLs): <https://www.rfc-editor.org/rfc/rfc5280>; RFC 8446 (TLS 1.3): <https://www.rfc-editor.org/rfc/rfc8446>
- OpenSSL 3.5 verification options and FIPS provider guidance: <https://docs.openssl.org/3.5/man1/openssl-verification-options/>, <https://docs.openssl.org/3.5/man7/OSSL_PROVIDER-FIPS/>

## Reproduce

```sh
python -m georf secure-demo                              # in-process session over the simulated modem
python -m georf.security.tls_lab                         # strict localhost TLS 1.3
python -m georf.security.tls_lab --iq --security category5
python -m georf.security.pki_lab
python -m georf.security.assurance
python -m georf.security.assurance --require-production  # expected to fail
python -m unittest discover -s tests -p "test_security_*.py" -v
```

The lab commands need OpenSSL 3.5 or later on `PATH`.

The PKI lab exercises the positive paths before revocation; wrong purpose, wrong name, missing CRL and expired CRL; and live local TLS. It also shows that an old but unexpired CRL still accepts the revoked client. That is deliberate: a deployment must enforce authenticated CRL distribution, a maximum CRL age and increasing CRL numbers with persistent rollback protection. Do not reuse the ephemeral CA keys. No CRL publishing or revocation service is provided.

## Release signing: operator guide

The tool works on an immutable staging directory. The manifest and the signature are detached and must be outside it.

```sh
python -m georf.security.release_signing sign STAGE X.Y.Z SIGNER_KEY.pem TRUSTED_SHA384_SPKI_PIN manifest.json manifest.sig
python -m georf.security.release_signing verify STAGE X.Y.Z SIGNER_PUBLIC.pem TRUSTED_SHA384_SPKI_PIN manifest.json manifest.sig
```

- Obtain the trusted ML-DSA-87 public-key fingerprint through an independent, authorized channel. Never accept a pin that arrives only with the artifact.
- The fingerprint is SHA-384 over the DER SubjectPublicKeyInfo, not over the PEM text. For a laboratory key: `python -c "from georf.security.release_signing import key_fingerprint; print(key_fingerprint('SIGNER_PUBLIC.pem'))"`.
- The expected version must come from a trusted update policy.
- Verification rejects missing, extra, modified, unsafely named or symlinked files, and a wrong version. It does not manage update state, give atomic deployment or protect against a concurrent writer.
- The tool reads a PEM key through the OpenSSL tool. HSM integration, production authorization and key lifecycle are not provided. Protect file permissions, avoid plaintext production keys, and never commit a key.
- Do not extract untrusted archives without safe-extraction controls.
- A checksum is not proof of origin. No release of this project has been signed by a production identity.

## External acceptance

A reviewer must record the CMVP certificate and its status, the approved operational environment, the identity of the provider binary and configuration, the security policy, the RNG validation identifiers and the approved-mode evidence, and must review the actual deployment and not this inventory. An owner of signing and PKI must approve trust anchors, key custody, incident response, revocation and rollback protection. Production authorization stays blocked until that is done. No external approval was performed here.
