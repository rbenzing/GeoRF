# 3.2.0rc1

- Migrate experimental session to Category 5 algorithms and SHA-384; incompatible session version 2.
- Make standalone ML-KEM-1024 strict localhost TLS default; historical profiles require explicit selection.
- Add detached ML-DSA-87 signed manifest workflow, trusted public key pin, version and exact staged files verification.
- Add ephemeral CA, CRL validation and live localhost revocation check; document old-CRL rollback limitation.
- Add OpenSSL/Python provider inventory, RNG liveness test and hard production denial. No accredited module or RNG approval claimed.
- 72 tests passed, one H3 skip. External GA gates remain open.

# 3.1.0rc1

- Standalone ML-KEM-1024 localhost TLS policy test, distinct from hybrid Category 5; strict negotiation and nine rejection checks.
- Ephemeral ML-DSA-87 release-signature laboratory test, SHA-384 package manifest, and CNSA alignment assessment; no certification or signed production release.
- 66 regression cases executed: 65 passed, one optional H3 test skipped.

- Explicit category-5 hybrid TLS lab profile and negative negotiation tests.
- Opt-in exact factorized v4 decoder; dense remains default.
- Offline complete-fiber puncturing study and aligned sample-domain FIR identification.
- Privacy-first optional H3 location context and bounded telemetry stream framing.
- Additional unit tests, reproducibility script, CI definition and updated release gates.
- No live SDR, complete standards comparison, external review, Lean compilation or GA approval. Intermediate versions are milestone labels, not independent releases.

# 2.3.0-rc.1

- Joint public coordinate labeling and nonlinear byte codebook search; 16 label candidates and 54 accepted constrained swaps.
- Frozen v4 wire profile, preserving v2/v3; minimum squared distance 16.90983 versus 15, 6 nearest pairs versus 22.
- Held-out matched 300,000 decoding decisions; mixed comparative results and analytic union-bound objective.
- Eight new regression tests (52 total); v4 simulated IQ hybrid TLS success; reproducibility script and research manuscript addendum.
- External GA gates remain open. Next priority: scalable structured decoder.

# 2.2.0-rc.1

- Deterministic farthest-point selection of a nonlinear byte subcode, with pinned index digest and inherited fiber checks.
- Opt-in v3 IQ profile with separate magic, v2 compatibility, and local hybrid TLS bridge integration.
- 96,000 matched decoding decisions and pilot-budget experiment; mixed comparisons against polar and random subsets explicitly retained.
- 44 local tests, expanded release evidence and reproducibility script. Not production GA; external blockers unchanged.

# 2.1.0-rc.1

- Added NR-order polar reference and matched benchmarks; polar outperformed GeoRF.
- Added pilot-based cyclic multipath estimation and oracle comparison.
- Validated local mutually authenticated hybrid TLS, four negative cases, and a successful TLS session carried through the simulated IQ modem.
- Added seven regression tests, strict erasure validation and session copy prevention.
- Added proposed CI matrix and uncompiled core Lean proof. External GA gates remain open.

# 2.0.0-rc.1 — 2026-12-07

- 1.2 milestone: explicit marked-point cross-coefficient kernel and puncturing variants; no claim of nonseparable sheaf construction.
- 1.3: independent parent matrix-product generator, exact weight enumerators and rank certificates; universal code equivalence unresolved.
- 1.4: exact fiber metric decoder and paired decision checks.
- 1.5: rate sweep and 15-symbol byte modem, IQ overhead comparison.
- 1.6: finite delay-Doppler oracle channel and separate pilot acquisition; no full OTFS or RF multipath integration.
- 1.7: matched random and RS direct-sum controls; standard LDPC/polar/OTFS still outstanding.
- 1.8: finite certificates, not compiled Lean.
- 1.9: documented external review gates, not external review completion.
- 2.0 RC: new-profile authenticated demo, session concurrency protection, local test run, wheel build and research package. GA blocked; see docs/GA-CHECKLIST.md.

# Changelog

## 1.1.0 — explicit mathematical research release
- Added bounded-section RHEC construction, distance witnesses, local recovery and finite Weyl covariance.
- Documented exact matrix-product equivalence, synchronization obstruction and rate limitations.
- Added working manuscript, bibliography, prior-art review, guides, diagrams, test workflow and regression tests.
- RHEC remains a standalone mathematical module; no new RF performance claim.

## 1.0.0 — offline research release
- Added resolved 3D and 4D code families, matched random controls and exhaustive distance/locality certificates.
- Added AWGN and IID Rayleigh experiments and short custom polar/sparse parity controls.
- Added exact chart-based decoder and runtime/operation-count measurements.
- Added reference baseband framing, IQ file CLI, RRC shaping and synchronization.
- Added laboratory authenticated PQC key exchange, fragmentation and ordered AES-GCM records.
- Added finite Heisenberg–Weyl group operator control and tests.
- Added candidate Lean statements (uncompiled) and 17 passing regression tests.
- Documented negative results and gaps in standardized FEC, production security, formal verification and SDR hardware.
