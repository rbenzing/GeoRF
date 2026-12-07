> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# v3.2 update — NOT APPROVED

See [V32-ASSURANCE.md](V32-ASSURANCE.md) for updated migration, release signing, PKI/CRL, provider and RNG evidence. No production authorization. Earlier assessments follow.

# CNSA 2.0 additional gates — NOT APPROVED

See [CNSA2-ALIGNMENT.md](CNSA2-ALIGNMENT.md) for local algorithm-policy test evidence and outstanding validated-module, PKIX, release signing, key management and independent evaluation requirements.

# 3.1.0rc1 — NOT APPROVED

Local structured decoder, rate study, FIR identification, category-5 TLS lab and absent-location record framing passed. Optional H3 integration is untested with the actual dependency. See [v3.1 report](V31-VALIDATION.md). Prior external gates remain open. No license has been selected; no physical or independent certification is implied.

# 2.3.0-rc.1 — NOT APPROVED

New local evidence: 52 regression tests, public relabeling and optimized v4 codebook, 300000 held-out decoder decisions, and hybrid TLS over simulated v4 IQ. No external validation was performed. All earlier external gates remain open, including standardized full comparisons, actual SDR, sample-domain multipath, Lean compilation, independent mathematical/security review, hosted CI and owner license. See [v2.3 validation](V23-VALIDATION.md). Historical decisions follow.

# 2.2.0-rc.1 — NOT APPROVED

New local evidence: 44 tests, v3 codebook and frame profile, matched short polar/random controls, stationary pilot-budget analysis, and hybrid TLS via simulated v3 IQ. All previous external gates remain open: hardware, independent mathematical/security review, full standardized benchmarks, Lean compilation, hosted CI and owner license. Pilot amortization is not a full multipath modem. Historical gate records follow.

# 2.1.0-rc.1 gate update — NOT APPROVED

| Gate | New evidence | Decision |
|---|---|---|
| Standard transport | Local mutual hybrid TLS with four negative cases and positive IQ bridge exchange | Partial; simulated integration only, not externally audited |
| Modern comparison | Matched 32-bit NR-order polar mother code beats GeoRF at all points | Partial; full NR/LDPC/OTFS pending |
| Multipath | Estimated cyclic grid channel, 4000 frames | Partial; sample-domain hardware pending |
| Formal | Elementary distance derivation, candidate Lean source | Partial; compiler absent |
| Local QA | 39 passing tests | Pass locally |
| Hosted CI | Proposed cross-platform matrix | Unrun |
| Physical SDR | No device access | Blocked |
| Independent review | No external reviewers | Blocked |
| License | No owner selection | Blocked |

See [validation report](V21-VALIDATION.md). Original gates retained below.

# GA gate decision: NOT APPROVED

Release: 2.0.0rc1 (offline research candidate). No implied field-readiness, certification, or worldwide mathematical novelty.

| Gate | Evidence | Decision |
|---|---|---|
| Reproducible finite construction | 3125 words, six puncturing variants, rank certificate | Pass for reference code |
| Exact soft decoder | 3000 paired AWGN decisions plus fading regression | Pass for modeled channel |
| Rate optimization | 6 puncturing variants, byte PHY integrated | Pass for prototype; no Pareto-optimality claim |
| Delay–Doppler research | Fixed cyclic two-path oracle channel and single-path pilot | Partial; no actual multipath PHY or full OTFS |
| Standardized modern baselines | Prior custom polar/sparse controls; RS direct-sum and matched random | Blocked: implement optimized standardized LDPC/polar/OTFS and fair operating points |
| PQC primitive integration | OpenSSL demo, AEAD, replay/tamper, concurrency regression | Pass for laboratory only |
| Production security | Independent reviewed protocol and identity provisioning, lifecycle, hostile input/DoS review, deployment threat model | Blocked |
| Formal verification | Exhaustive Python certificates; historical Lean source | Blocked: Lean unavailable, no independent proof or axiom audit |
| Physical SDR and regulatory validation | IQ file interface, simulated channel | Blocked: hardware unavailable |
| Independent mathematical/novelty review | Prior-art bibliography and identified matrix-product structure | Blocked: external review required |
| Package and CI | Local regression and wheel build; workflow provided | Partial: hosted CI and platform matrix not run |
| Distribution license | Owner has not chosen a license | Blocked for public release |

Do not remove these gates by redefining GA. To close, record reproducible evidence in a reviewed change, run hardware experiments only in authorized shielded/cabled environments, use a reviewed interoperable secure transport, obtain review and select a license. No release approval is implied by this checklist.
