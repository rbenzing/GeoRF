# CNSA 2.0 alignment assessment

**Decision: partial algorithm-policy alignment. Not certified, not compliant, not approved for production.**

This is a civilian offline research package. No national-security-system authorization, validated cryptographic module, deployment PKI or radio qualification is implied. See [SECURITY-ASSURANCE.md](SECURITY-ASSURANCE.md) for what the labs show and [STATUS.md](STATUS.md) for the open gates.

## Source baseline

All entries were re-read on 2026-12-07. Internet-Drafts change; re-check the revision before relying on this page.

| Document | Revision read | Where |
|---|---|---|
| NSA, Commercial National Security Algorithm Suite 2.0 and Quantum Computing Frequently Asked Questions | Version 2.2, October 2026 (PP-26-3194) | <https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0__FAQ_v2.2.PDF> |
| Becker and Jenkins, CNSA Suite 2.0 Profile for TLS 1.3 | draft-becker-cnsa2-tls-profile-07, 2026-12-06. Internet-Draft in the RFC Editor queue; not yet an RFC | <https://datatracker.ietf.org/doc/draft-becker-cnsa2-tls-profile/> |
| Jenkins and Becker, CNSA Suite 2.0 Profile for Certificates and CRLs | draft-jenkins-cnsa2-pkix-profile-08, 2026-12-02. Internet-Draft in the RFC Editor queue; not yet an RFC | <https://datatracker.ietf.org/doc/draft-jenkins-cnsa2-pkix-profile/> |
| FIPS 203, FIPS 204 | 2024 | <https://doi.org/10.6028/NIST.FIPS.203>, <https://doi.org/10.6028/NIST.FIPS.204> |
| FIPS 197, FIPS 180-4 | Current | <https://doi.org/10.6028/NIST.FIPS.197-upd1>, <https://doi.org/10.6028/NIST.FIPS.180-4> |
| SP 800-208; CMVP | Current | <https://doi.org/10.6028/NIST.SP.800-208>, <https://csrc.nist.gov/projects/cryptographic-module-validation-program> |

The 2026-12 audit first reported that the two draft revisions and the FAQ version could not be confirmed. That was an error of the audit's search, not of this page: a direct check of the IETF datatracker and of the NSA document confirmed all three. See finding D1 in [AUDIT-2026-12.md](AUDIT-2026-12.md).

## Requirement-to-evidence matrix

| Requirement | Evidence | Decision |
|---|---|---|
| Standalone ML-KEM-1024 | The strict profile negotiates MLKEM1024 and rejects hybrid and lower groups | Local pass |
| ML-DSA-87 authentication | Pinned ephemeral X.509 peers; rejects weaker signature negotiation, a missing or unknown client identity, and a wrong server name | Local pass; not complete PKIX |
| AES-256-GCM with SHA-384 | TLS_AES_256_GCM_SHA384; an alternate cipher suite is rejected | Local negotiation pass |
| TLS 1.3 only | A TLS 1.2 probe is rejected | Local pass |
| No early data | Not enabled; the server advertises zero early data and zero tickets | Configured; no wire-level early-data attack test |
| KEM validation and alert semantics | Delegated to OpenSSL | No independent malformed-KEM or conformance suite |
| SHA-384 or SHA-512 for general hashing | Release manifests use SHA-384; SigMF recordings carry SHA-512. The SHA-256 digests in the test suite pin public tables and are not a trust mechanism | Partial |
| Software signing | Detached ML-DSA-87 signature over a canonical SHA-384 manifest, with a pinned key and an exact file-set check | Local tool; no signing authority, key custody or ceremony |
| Production certificates and revocation | No CA lifecycle, OCSP or CRL publication | Blocked |
| Approved RNG and module | Default OpenSSL installation and the `cryptography` wheel; no module certificate or operational-environment review | Blocked |
| Keys and lifecycle | The session keeps keys in memory only. The labs write ephemeral keys to a temporary directory that is deleted on exit. No protected persistent storage | Blocked |
| Independent evaluation | None | Blocked |

## Separation of profiles

- `cnsa2` is a localhost-only negotiation test with no fallback. It refuses the IQ bridge.
- `category3` and hybrid `category5` are research profiles, not strict CNSA profiles.
- The custom session uses the CNSA 2.0 algorithm set (ML-KEM-1024, ML-DSA-87, SHA-384, AES-256-GCM). It is still a nonstandard, unreviewed protocol. Choosing approved algorithms does not make a protocol compliant, and it must not be described as such.
- No release keys are distributed. No production or military deployment claim is made.

## Reproduce

```sh
python -m georf.security.tls_lab --security cnsa2
python -m georf.security.release_signature_lab
python -m unittest discover -s tests -p "test_security_labs.py" -v
```

These need OpenSSL 3.5 or later on `PATH`. Without it the lab commands fail and the tests skip with a stated reason; a skipped test is not validation. The recorded runs for 3.1 are `research/archive/tls-cnsa2-v31.json` and `research/archive/signature-cnsa2-v31.json`, made with OpenSSL 3.5.5. The suite was re-run on 2026-12-07 with OpenSSL 3.5.9.

Real approval needs a validated module in its approved configuration, an independently reviewed implementation, key management, PKI and revocation, a release-signing policy, and an assessment of the product and its deployment.
