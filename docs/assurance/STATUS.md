# Status and open gates

**Research suite. Not approved for production, deployment or any use where failure matters.** A version number is not an approval.

This page is the only place gate status is recorded. Update it in the same change that moves a gate. Gate records up to 3.2.0rc1 are in [../history/GATE-HISTORY.md](../history/GATE-HISTORY.md).

Last updated 2026-12-07 for 4.0.0.dev0.

## Gates

| Gate | Status | Evidence | What would close it |
|---|---|---|---|
| Finite constructions are exact and reproducible | **Met** | Exhaustive parameters, rank certificates and frozen digests in the test suite; `research/results/certificate.json`, `rhec.json` | |
| Decoders are exact ML | **Met** | Factorized and dense decisions agree in tests and in `factorized_timing.json` | |
| Codes are measured against standard bounds | **Met, and the result is unfavourable** | `bounds_table.json`: the [15, 5, 6] code is below 54.5 % of random codes and below the Griesmer (10) and locality (9) bounds | A code that reaches the bounds, if the family is to be argued on distance |
| Frame-level coding | **Partly met** | Profile v5 adds an outer Reed–Solomon code: 1 KiB working point about 0 dB against 4 dB for v4 (`frame_error_rate.json`) | A frame-length code with soft iterative decoding; about 4 dB to the Shannon limit remains |
| Standards-conformant baselines | **Partly met** | TS 38.212 clause 5.3.3.3 (32, 8) code and a searched [32, 8, 12] code in `reference_comparison.json`; in white noise both beat the byte codebooks | A polar comparison with at least 12 payload bits, CRC and list decoding; a frame-length LDPC reference |
| Synchronization and tracking | **Met in simulation** | Threshold from false-alarm probability; carrier and clock tracking; `impairments.json` | Hardware measurement |
| Channel models | **Partly met** | Block fading; sample-domain tapped delay line with fractional delays and per-tap Doppler | Standard power-delay profiles (3GPP TR 38.901) and an equalizer; none is bundled |
| Statistical method | **Met** | One harness; 100 error events or flagged inconclusive; bound references on every result | |
| Security components | **Laboratory only** | Tests for the session, TLS, PKI, signing and the production gate | Independent review, validated module, approved RNG, key custody, PKI operations. See [SECURITY-ASSURANCE.md](SECURITY-ASSURANCE.md) |
| CNSA 2.0 | **Algorithm-policy alignment only** | [CNSA2-ALIGNMENT.md](CNSA2-ALIGNMENT.md) | Everything in that document's "Blocked" rows |
| Formal verification | **Open** | `lean/` is a Lake project with three arithmetic identities. It has never been compiled | See "Formal gate" below |
| Hosted CI | **Partly met** | First hosted run, on `cd12a8a`: 12 of 13 jobs passed, including the job that requires OpenSSL. The `lean` job failed. See the verification record | A recorded run with every job green |
| Radio hardware | **Blocked** | None. Nothing has been transmitted | Authorized cabled or shielded tests by a qualified operator |
| Independent review | **Blocked** | None | Signed mathematical and security review against a tagged commit |
| Licence | **Selected** | Apache-2.0, [ADR-0007](../architecture/decisions/0007-licence.md) | Owner confirms the copyright holder and contribution terms |
| Release provenance | **Open** | Releases up to 3.2.0rc1 exist only as text in commit `6e7f971`; there are no tags | Signed tags from 4.0.0 on, per [RELEASE.md](../development/RELEASE.md) |

## Formal gate

The Lean files prove facts about one fiber. They say nothing about any code. The gate closes when CI compiles, with no `sorry` and no native evaluation, a statement of this form for the generator G of the [15, 5] code over GF(5):

> for every nonzero message m in GF(5)⁵, the word m·G has at least six nonzero coordinates; some message attains six; and G has rank five.

Until then the minimum distance rests on exhaustive enumeration in Python and on the written proofs in [../theory/GLUED-CODE.md](../theory/GLUED-CODE.md).

The pinned Lean toolchain could not be installed in the environment where this layout was made, so the three identities in `lean/GeoRF/Fiber.lean` are unverified. Treat them as candidates until CI has built them. The first hosted run stopped before compiling them, because the project had no `lake-manifest.json`. The manifest has been added since; no run has yet reached the compiler.

## Open work, in priority order

1. Get the `lean` job green on a hosted runner and record the run here.
2. A frame-length code with soft iterative decoding, to close the remaining gap to capacity.
3. An equalizer, and evaluation on standard tapped-delay-line profiles.
4. A conformant polar comparison (12 or more payload bits, CRC, list decoding) and an LDPC reference at equal net rate.
5. Compile the Lean project; state and prove the distance theorem.
6. Cycle-slip detection and an interleaver for bursty channels.
7. Independent mathematical and security review.
8. Hardware tests in an authorized shielded or cabled setup.

## Verification record

| Date | Revision | Environment | Result |
|---|---|---|---|
| 2026-12-07 | 3.2.0rc1, `6e7f971` | Python 3.14.10, NumPy 2.5.5, SciPy 1.18.1, cryptography 51.0.1, OpenSSL 3.5.9, Windows 11 | 73 tests: 71 passed, 2 skipped (H3 not installed; symlinks not permitted) |
| 2026-12-07 | 4.0.0.dev0, working tree on `6e7f971` | Same | 128 tests: 126 passed, 2 skipped (H3 not installed; symlinks not permitted). Lint and format clean; wheel builds. With no OpenSSL on `PATH`: 119 passed, 9 skipped, no errors |
| 2026-12-07 | 4.0.0.dev0, `cd12a8a` | GitHub-hosted runners: Ubuntu, Windows and macOS with Python 3.11 to 3.13 | [Run 47933309936](https://github.com/rbenzing/GeoRF/actions/runs/47933309936): lint, build, the nine test jobs and the job that requires OpenSSL passed. The `lean` job failed before compiling anything: no `lake-manifest.json` |

Skipped tests are not validation. The H3 test needs the optional `geo` extra; the symlink test needs a platform that allows creating symlinks.
