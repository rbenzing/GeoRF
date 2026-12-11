# Status and open gates

**Research suite. Not approved for production, deployment or any use where failure matters.** A version number is not an approval.

This page is the only place gate status is recorded. Update it in the same change that moves a gate. Gate records up to 3.2.0rc1 are in [../history/GATE-HISTORY.md](../history/GATE-HISTORY.md).

Last updated 2026-12-10 for 4.0.0.dev0.

## Gates

| Gate | Status | Evidence | What would close it |
|---|---|---|---|
| Finite constructions are exact and reproducible | **Met** | Exhaustive parameters, rank certificates and frozen digests in the test suite; `research/results/certificate.json`, `rhec.json` | |
| Inner decoders are exact ML | **Met** | Factorized and dense decisions agree in tests and in `factorized_timing.json`. The v6 outer decoder is iterative and is not ML | |
| Codes are measured against standard bounds | **Met, and the result is unfavourable** | `bounds_table.json`: the [15, 5, 6] code is below 54.5 % of random codes and below the Griesmer (10) and locality (9) bounds | A code that reaches the bounds, if the family is to be argued on distance |
| Frame-level coding | **Partly met** | Profile v6 decodes an LDPC outer code over GF(256) from soft decisions: 1 KiB working point about −3 dB, against 0 dB for v5 and 4 dB for v4; about 2 dB from the Shannon limit (`frame_error_rate.json`, `ideal_sync_frame_error_rate.json`, [ADR-0008](../architecture/decisions/0008-profile-v6-soft-decision-outer-code.md)) | A code on the channel symbols, which the 15-symbol inner codebook now limits (`inner_capacity.json`). No error floor is visible for v6 down to about 10⁻⁴ per frame, with ideal synchronization or through the full receiver (`error_floor.json`, `receiver_error_floor.json`). Its payload codes have codewords of weight 5 (`low_weight_codewords.json`), so a floor exists below that |
| Standards-conformant baselines | **Partly met** | TS 38.212 clause 5.3.3.3 (32, 8) code and a searched [32, 8, 12] code in `reference_comparison.json`; in white noise both beat the byte codebooks | A polar comparison with at least 12 payload bits, CRC and list decoding; a frame-length LDPC reference |
| Synchronization and tracking | **Met in simulation** | Threshold from false-alarm probability; carrier and clock tracking driven by soft decisions and started from several frequency hypotheses; `impairments.json` | Hardware measurement. One decibel above its working point v6 loses a few frames in forty at the largest carrier and clock offsets tested and none otherwise |
| Channel models | **Partly met** | Block fading; sample-domain tapped delay line with fractional delays and per-tap Doppler. v6 is measured with one fade per frame, where it loses the frames in outage and no others, and with one known fade per inner codeword (`receiver_error_floor.json`, `codeword_fading.json`) | Standard power-delay profiles (3GPP TR 38.901) and an equalizer; none is bundled |
| Statistical method | **Met** | One harness; 100 error events or flagged inconclusive; bound references on every result | |
| Security components | **Laboratory only** | Tests for the session, TLS, PKI, signing and the production gate | Independent review, validated module, approved RNG, key custody, PKI operations. See [SECURITY-ASSURANCE.md](SECURITY-ASSURANCE.md) |
| CNSA 2.0 | **Algorithm-policy alignment only** | [CNSA2-ALIGNMENT.md](CNSA2-ALIGNMENT.md) | Everything in that document's "Blocked" rows |
| Formal verification | **Open** | `lean/` is a Lake project with three arithmetic identities about one fiber. CI compiles them. They say nothing about any code | See "Formal gate" below |
| Hosted CI | **Met for Linux and Windows; macOS on request** | Every job green on `1d8d779`, the commit that added profile v6, macOS included. Since then hosted macOS runners have often been unavailable, so macOS runs in its own workflow, `.github/workflows/macos.yml`, weekly and by hand, and no longer on every push. See the verification record | A recorded green macOS run on the commit being released |
| Radio hardware | **Blocked** | None. Nothing has been transmitted | Authorized cabled or shielded tests by a qualified operator |
| Independent review | **Blocked** | None | Signed mathematical and security review against a tagged commit |
| Licence | **Selected** | Apache-2.0, [ADR-0007](../architecture/decisions/0007-licence.md) | Owner confirms the copyright holder and contribution terms |
| Release provenance | **Open** | Releases up to 3.2.0rc1 exist only as text in commit `6e7f971`; there are no tags | Signed tags from 4.0.0 on, per [RELEASE.md](../development/RELEASE.md) |

## Formal gate

The Lean files prove facts about one fiber. They say nothing about any code. The gate closes when CI compiles, with no `sorry` and no native evaluation, a statement of this form for the generator G of the [15, 5] code over GF(5):

> for every nonzero message m in GF(5)⁵, the word m·G has at least six nonzero coordinates; some message attains six; and G has rank five.

Until then the minimum distance rests on exhaustive enumeration in Python and on the written proofs in [../theory/GLUED-CODE.md](../theory/GLUED-CODE.md).

The three identities in `lean/GeoRF/Fiber.lean` were first compiled by CI on `ee5df20`, with Lean 4.19.0. CI is the only place they are checked: the toolchain is not installed in the development environment used so far. The axiom lists that `#print axioms` reports have not been read by a person.

## Open work, in priority order

1. An equalizer, and evaluation on standard tapped-delay-line profiles.
2. A conformant polar comparison (12 or more payload bits, CRC, list decoding) and a binary LDPC reference at equal net rate.
3. A code on the channel symbols themselves, for example over GF(5) on 5-PSK with pilot-aided synchronization. The inner codebook costs about 0.8 dB against the Shannon limit in white noise and 3.7 dB when every inner codeword has its own fade (`codeword_fading.json`), and cannot be coded around.
4. Coefficients for the v6 outer code that remove its codewords of weight 5, and a rule that keeps short blocks from settling on a wrong codeword when a frame is acquired too far below the working point (`low_weight_codewords.json`, `weak_signal.json`). The first is a new profile.
5. State and prove the distance theorem in Lean.
6. An interleaver for bursty channels.
7. Independent mathematical and security review.
8. Hardware tests in an authorized shielded or cabled setup.

Done since earlier revisions of this list: a frame-length code with soft iterative decoding (profile v6); tracking that no longer slips on wrong decisions; the v6 error floor with ideal synchronization, through the full receiver, in block fading and far below the working point; a search for the lightest codewords of the outer codes; receiver tolerance at the working point; v6 as the default profile ([ADR-0009](../architecture/decisions/0009-v6-default-profile.md)).

## Verification record

| Date | Revision | Environment | Result |
|---|---|---|---|
| 2026-12-07 | 3.2.0rc1, `6e7f971` | Python 3.14.10, NumPy 2.5.5, SciPy 1.18.1, cryptography 51.0.1, OpenSSL 3.5.9, Windows 11 | 73 tests: 71 passed, 2 skipped (H3 not installed; symlinks not permitted) |
| 2026-12-07 | 4.0.0.dev0, working tree on `6e7f971` | Same | 128 tests: 126 passed, 2 skipped (H3 not installed; symlinks not permitted). Lint and format clean; wheel builds. With no OpenSSL on `PATH`: 119 passed, 9 skipped, no errors |
| 2026-12-07 | 4.0.0.dev0, `cd12a8a` | GitHub-hosted runners: Ubuntu, Windows and macOS with Python 3.11 to 3.13 | [Run 47933309936](https://github.com/rbenzing/GeoRF/actions/runs/47933309936): lint, build, the nine test jobs and the job that requires OpenSSL passed. The `lean` job failed before compiling anything: no `lake-manifest.json` |
| 2026-12-07 | 4.0.0.dev0, `ee5df20` | Same runners; Lean 4.19.0 | [Run 47939924402](https://github.com/rbenzing/GeoRF/actions/runs/47939924402): all 13 jobs passed, including the Lean build. Only warning: two actions targeted a deprecated Node.js version |
| 2026-12-09 | 4.0.0.dev0, working tree on `94e9935` with profile v6 | As the first row | 154 tests: 152 passed, 2 skipped (H3 not installed; symlinks not permitted). Lint and format clean; wheel builds. With no OpenSSL on `PATH`: 145 passed, 9 skipped, no errors |
| 2026-12-09 | 4.0.0.dev0, `1d8d779` | GitHub-hosted runners as above | [Run 48371939050](https://github.com/rbenzing/GeoRF/actions/runs/48371939050): all jobs passed. The run on `94e9935` in between is marked failed because GitHub never started one macOS job; its other 12 jobs passed |
| 2026-12-10 | 4.0.0.dev0, `9efec13`, and again with v6 as the default profile | As the first row | 156 tests: 154 passed, 2 skipped (H3 not installed; symlinks not permitted). Lint and format clean; wheel builds |
| 2026-12-10 | 4.0.0.dev0, `a961bbb` | GitHub-hosted runners as above | [Run 48631518434](https://github.com/rbenzing/GeoRF/actions/runs/48631518434): 12 of 13 jobs passed. GitHub never started the macOS job for Python 3.12, as on `94e9935`, so the run is marked failed. The workflow was then cut to one macOS job |
| 2026-12-10 | 4.0.0.dev0, `78eab5c` | GitHub-hosted runners: Ubuntu and Windows with Python 3.11 to 3.13 | [Run 48639355133](https://github.com/rbenzing/GeoRF/actions/runs/48639355133): 10 of 11 jobs passed. GitHub did not start the one macOS job either. macOS was then moved to its own workflow; the last macOS jobs that ran were Python 3.11 and 3.13 on `a961bbb`, and both passed |
| 2026-12-10 | 4.0.0.dev0, `2f40255` | GitHub-hosted runners: Ubuntu and Windows with Python 3.11 to 3.13 | [Run 48644891818](https://github.com/rbenzing/GeoRF/actions/runs/48644891818): all 10 jobs passed. The first run of the push workflow without macOS. The macOS workflow has not run yet |
| 2026-12-10 | 4.0.0.dev0, working tree on `2f40255` with the error-floor and fading experiments | As the first row | 161 tests: 159 passed, 2 skipped (H3 not installed; symlinks not permitted). Lint and format clean; wheel builds |

Skipped tests are not validation. The H3 test needs the optional `geo` extra; the symlink test needs a platform that allows creating symlinks.
