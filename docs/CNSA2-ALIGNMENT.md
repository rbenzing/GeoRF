# v3.2 update — NOT APPROVED

See [V32-ASSURANCE.md](V32-ASSURANCE.md) for updated migration, release signing, PKI/CRL, provider and RNG evidence. No production authorization. Earlier assessments follow.

# CNSA 2.0 alignment assessment — 3.1.0rc1

**Decision: partial algorithm-policy alignment, not certified or production GA.**
This is a civilian offline research package. No NSS authorization, validated cryptographic module claim, deployment PKI, or physical RF qualification is implied.

## Source baseline (reviewed 2026-12-07)

- NSA, Commercial National Security Algorithm Suite 2.0 and Quantum Computing FAQ, October 2026 version 2.2: https://www.nsa.gov/Cybersecurity/Post-Quantum-Cryptography-Resource-Hub/
- Becker and Jenkins, CNSA Suite 2.0 Profile for TLS 1.3, revision 07: https://datatracker.ietf.org/doc/html/draft-becker-cnsa2-tls-profile-07 (Internet-Draft, not a final standard).
- Certificate and CRL profile, revision 08: https://datatracker.ietf.org/doc/html/draft-jenkins-cnsa2-pkix-profile-08 (Internet-Draft).
- FIPS 203: https://doi.org/10.6028/NIST.FIPS.203 ; FIPS 204: https://doi.org/10.6028/NIST.FIPS.204
- FIPS 197: https://doi.org/10.6028/NIST.FIPS.197-upd1 ; FIPS 180-4: https://doi.org/10.6028/NIST.FIPS.180-4
- SP 800-208: https://doi.org/10.6028/NIST.SP.800-208 ; CMVP: https://csrc.nist.gov/projects/cryptographic-module-validation-program

## Requirement-to-evidence matrix

| Requirement | Evidence | Decision |
|---|---|---|
| Standalone ML-KEM-1024 | Local strict profile negotiates MLKEM1024, rejects hybrid and lower groups | Local pass |
| ML-DSA-87 authentication | Pinned ephemeral X.509 peers; rejects weaker signature negotiation, absent or unknown client identity, incorrect server name | Local pass; not complete PKIX |
| AES-256-GCM / SHA-384 TLS | TLS_AES_256_GCM_SHA384; alternate cipher rejected | Local negotiation pass |
| TLS 1.3 only | TLS 1.2 probe rejected | Local pass |
| Early data prohibition | Not enabled, server advertises zero early data, zero tickets | Configured; no wire-level early-data attack test |
| KEM validation / alert semantics | Delegated to OpenSSL | No independent malformed-KEM or conformance suite |
| SHA-384 or SHA-512 general-purpose hashing | SHA384SUMS source package manifest; legacy SHA-256 codebook fingerprints and lab protocol retained | Partial; not project-wide |
| Software signing | Pure ML-DSA-87 signature on example SHA-384 manifest, verification and two tamper tests | Local primitive demonstration; no release signing authority |
| Production certificates and revocation | No CA issuance lifecycle, OCSP or CRL publication | Blocked |
| Approved RNG / module | Default OpenSSL installation; no module certificate and operational environment verification | Blocked |
| Keys and lifecycle | Ephemeral lab files deleted on exit; no protected persistent key storage | Blocked |
| Independent evaluation | No independent audit or product evaluation | Blocked |

## Separation of profiles

`category3` and hybrid `category5` are historical research profiles, not strict CNSA profiles. `cnsa2` is a localhost-only negotiation test with no fallback. It refuses the IQ bridge. The historical custom session implementation uses ML-KEM-768, ML-DSA-65 and SHA-256 and is not CNSA-aligned. It must not be represented as such. Hashes used for historical experiment reproducibility are not signatures. No release keys are distributed. No production security or military deployment claims are made.

## Reproduce

```sh
python -m georf.tls_lab --security cnsa2
python -m georf.release_signature_lab
python -m unittest discover -s tests -p test_cnsa2.py -v
```

OpenSSL 3.5.5 was tested locally. `research/tls-cnsa2-v31.json` and `research/signature-cnsa2-v31.json` are the recorded results. Missing algorithm support fails the direct lab command; the regression suite may skip on unsupported environments. A skipped test is not validation. The current release's SHA384SUMS is unsigned; a checksum cannot establish provenance. Real approval requires the appropriate validated module and configuration, independently reviewed implementation, key management, PKI and revocation, release signing policy, product and deployment assessment. Recheck the draft as it evolves.
