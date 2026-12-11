# Changelog

Entries under "Unreleased" describe the working tree. Releases up to 3.2.0rc1 are historical; their reports are in `docs/history/`.

## Unreleased: 4.0.0.dev0

A restructuring release that resolves the findings of the 2026-12 engineering and standards audit (`docs/assurance/AUDIT-2026-12.md`). Import paths and the command line changed. The transmitted waveform of profiles v1 to v4 did not: it is bit-identical to 3.2.0rc1.

### Added

- Wire profile **v5**: Reed-Solomon RS(255, 223) outer code across the frame, a header protected by its own shortened codeword, and a 127-chip PN preamble with a -24 dB autocorrelation sidelobe. For a 1 KiB payload it works at about 0 dB Es/N0, against about 4 dB for v4.
- Wire profile **v6**: a low-density parity-check outer code over GF(256), decoded iteratively from the likelihood of every inner codeword, with the header protected by the same code. For a 1 KiB payload it holds 10 % frame errors at about -3 dB Es/N0, against about 0 dB for v5, which is about 2 dB from the Shannon limit at its rate. No error floor is visible down to about 1e-4 per frame, with ideal synchronization or through the full receiver; the payload codes have minimum distance at most 5. It is the default profile (ADR-0009). See ADR-0008 and `docs/theory/OUTER-CODE.md`.
- `coding.nbldpc`: the v6 outer code, with linear-time encoding and a sum-product decoder that uses the Walsh-Hadamard transform. `coding.gf256`: the field shared by both outer codes.
- Experiments `inner_capacity`, `ideal_sync_frame_error_rate` and `error_floor`. `frame_error_rate` records how each frame failed, and `impairments` also tests one decibel above each profile's working point.
- `harness.outcome_counts`: a fixed number of trials shared among worker processes, with results that do not depend on the number of workers.
- Experiments `receiver_error_floor`, which looks for the v6 error floor through the full receiver in white noise and in block Rayleigh fading with one gain per frame; `codeword_fading`, which measures the v6 outer code with one known gain per inner codeword and records the distance of every wrong codeword; `weak_signal`, which counts what short frames turn into far below the working point; and `low_weight_codewords`, an exact search for the lightest codewords of the outer codes.
- One receiver for every profile, with segmented preamble detection, a threshold derived from a false-alarm probability of 1e-9 per timing hypothesis, maximum-likelihood carrier-offset estimation, and tracking of phase, frequency and timing. The loops are driven by all codewords weighted by their likelihood and start from the best of five carrier-frequency hypotheses, which removed the cycle slips seen near -3 dB.
- Channel simulator impairments: carrier offset, clock offset, fractional delay, tapped-delay-line multipath with per-tap Doppler, and block Rayleigh fading.
- `coding.bounds`: Griesmer bound, locality bound, Shannon limits, the finite-blocklength normal approximation, and for Rayleigh fading the ergodic limit and the outage probability.
- `coding.reference_codes`: the 3GPP TS 38.212 clause 5.3.3.3 (32, K) block code, verified against four sources, and a searched [32, 8, 12] code.
- `coding.rs`: Reed-Solomon codes over GF(256).
- SigMF recordings (`.sigmf-data` and `.sigmf-meta`) with a SHA-512 of the dataset.
- Experiments `frame_error_rate`, `reference_comparison`, `bounds_table` and `impairments`, and a runner: `python -m georf.experiments`.
- `AGENTS.md`, `CLAUDE.md`, architecture overview, wire-profile specification, nine decision records, development workflow, experiment rules, glossary, release process, status page, `SECURITY.md`.
- Licence: Apache-2.0, with a `NOTICE` file and SPDX identifiers in every source file.
- `scripts/check.py`: one command for lint, format, tests and build. Ruff configuration. `.gitattributes` and `.editorconfig`.

### Changed

- **Breaking.** `src/` layout with subpackages `coding`, `phy`, `security`, `telemetry` and `experiments`. Release-named modules (`phy2`, `phy3`, `phy4`, `experiment2`, `audit2`) are gone.
- **Breaking.** Command line: `georf encode|decode --profile NAME` replaces `encode-v2` and the like, and writes SigMF unless `--raw` is given.
- **Breaking.** The session handshake runs in process with the `cryptography` package and needs version 47 or later. No key or secret is written to disk. The protocol context is now `GeoRF-PQ/3/...`; earlier transcripts are incompatible.
- The AES-GCM record limit per key is 2^24, in line with RFC 8446 section 5.5.
- All symbol-level error rates use one harness that runs until 100 error events and flags points that fall short. Results carry bound references and state the fading model; block fading is included.
- The channel parameter `db` is now `es_n0_db` and is documented as Es/N0 at the matched filter.
- "Shaping" is now "labeling" and "selection" throughout; "constant-envelope" is now "constant-modulus".
- The polar reference is named for what it is: a polar code with the NR reliability order that is not an NR configuration.
- The Reed-Solomon direct-sum control is labelled as a deliberately weak control with minimum distance 4.
- Tests that need the OpenSSL tool skip with a stated reason when it is missing, or fail when `GEORF_REQUIRE_OPENSSL=1`.
- One CI workflow for every push replaces three, with a second, weekly and manual, for macOS. Results of hosted runs are recorded in `docs/assurance/STATUS.md`.
- The Lean sources are a Lake project without Mathlib. CI compiles them.
- Documentation reorganised into `docs/architecture`, `development`, `theory`, `assurance` and `history`. The bibliography was verified entry by entry and corrected.
- Results recorded up to 3.2.0rc1 moved to `research/archive/` and are read-only. New results go to `research/results/`.

### Removed

- `requirements.txt` (dependencies live in `pyproject.toml`), `SHA384SUMS` (checksums are produced at release time, with a signature), the per-release validation scripts, and the duplicated implementations listed in decision record 0001.

### Corrected

- Audit finding D1 was wrong. The three cited revisions (TLS profile draft -07, certificate profile draft -08, NSA FAQ version 2.2) exist. The audit's resolution log records this.

## 3.2.0rc1

- Migrate experimental session to Category 5 algorithms and SHA-384; incompatible session version 2.
- Make standalone ML-KEM-1024 strict localhost TLS default; historical profiles require explicit selection.
- Add detached ML-DSA-87 signed manifest workflow, trusted public key pin, version and exact staged files verification.
- Add ephemeral CA, CRL validation and live localhost revocation check; document old-CRL rollback limitation.
- Add OpenSSL/Python provider inventory, RNG liveness test and hard production denial. No accredited module or RNG approval claimed.
- 72 tests passed, one H3 skip. External GA gates remain open.

## 3.1.0rc1

- Standalone ML-KEM-1024 localhost TLS policy test, distinct from hybrid Category 5; strict negotiation and nine rejection checks.
- Ephemeral ML-DSA-87 release-signature laboratory test, SHA-384 package manifest, and CNSA alignment assessment; no certification or signed production release.
- 66 regression cases executed: 65 passed, one optional H3 test skipped.

- Explicit category-5 hybrid TLS lab profile and negative negotiation tests.
- Opt-in exact factorized v4 decoder; dense remains default.
- Offline complete-fiber puncturing study and aligned sample-domain FIR identification.
- Privacy-first optional H3 location context and bounded telemetry stream framing.
- Additional unit tests, reproducibility script, CI definition and updated release gates.
- No live SDR, complete standards comparison, external review, Lean compilation or GA approval. Intermediate versions are milestone labels, not independent releases.

## 2.3.0-rc.1

- Joint public coordinate labeling and nonlinear byte codebook search; 16 label candidates and 54 accepted constrained swaps.
- Frozen v4 wire profile, preserving v2/v3; minimum squared distance 16.90983 versus 15, 6 nearest pairs versus 22.
- Held-out matched 300,000 decoding decisions; mixed comparative results and analytic union-bound objective.
- Eight new regression tests (52 total); v4 simulated IQ hybrid TLS success; reproducibility script and research manuscript addendum.
- External GA gates remain open. Next priority: scalable structured decoder.

## 2.2.0-rc.1

- Deterministic farthest-point selection of a nonlinear byte subcode, with pinned index digest and inherited fiber checks.
- Opt-in v3 IQ profile with separate magic, v2 compatibility, and local hybrid TLS bridge integration.
- 96,000 matched decoding decisions and pilot-budget experiment; mixed comparisons against polar and random subsets explicitly retained.
- 44 local tests, expanded release evidence and reproducibility script. Not production GA; external blockers unchanged.

## 2.1.0-rc.1

- Added NR-order polar reference and matched benchmarks; polar outperformed GeoRF.
- Added pilot-based cyclic multipath estimation and oracle comparison.
- Validated local mutually authenticated hybrid TLS, four negative cases, and a successful TLS session carried through the simulated IQ modem.
- Added seven regression tests, strict erasure validation and session copy prevention.
- Added proposed CI matrix and uncompiled core Lean proof. External GA gates remain open.

## 2.0.0-rc.1 — 2026-12-07

- 1.2 milestone: explicit marked-point cross-coefficient kernel and puncturing variants; no claim of nonseparable sheaf construction.
- 1.3: independent parent matrix-product generator, exact weight enumerators and rank certificates; universal code equivalence unresolved.
- 1.4: exact fiber metric decoder and paired decision checks.
- 1.5: rate sweep and 15-symbol byte modem, IQ overhead comparison.
- 1.6: finite delay-Doppler oracle channel and separate pilot acquisition; no full OTFS or RF multipath integration.
- 1.7: matched random and RS direct-sum controls; standard LDPC/polar/OTFS still outstanding.
- 1.8: finite certificates, not compiled Lean.
- 1.9: documented external review gates, not external review completion.
- 2.0 RC: new-profile authenticated demo, session concurrency protection, local test run, wheel build and research package. GA blocked; see docs/GA-CHECKLIST.md.


### 1.1.0 — explicit mathematical research release
- Added bounded-section RHEC construction, distance witnesses, local recovery and finite Weyl covariance.
- Documented exact matrix-product equivalence, synchronization obstruction and rate limitations.
- Added working manuscript, bibliography, prior-art review, guides, diagrams, test workflow and regression tests.
- RHEC remains a standalone mathematical module; no new RF performance claim.

### 1.0.0 — offline research release
- Added resolved 3D and 4D code families, matched random controls and exhaustive distance/locality certificates.
- Added AWGN and IID Rayleigh experiments and short custom polar/sparse parity controls.
- Added exact chart-based decoder and runtime/operation-count measurements.
- Added reference baseband framing, IQ file CLI, RRC shaping and synchronization.
- Added laboratory authenticated PQC key exchange, fragmentation and ordered AES-GCM records.
- Added finite Heisenberg–Weyl group operator control and tests.
- Added candidate Lean statements (uncompiled) and 17 passing regression tests.
- Documented negative results and gaps in standardized FEC, production security, formal verification and SDR hardware.
