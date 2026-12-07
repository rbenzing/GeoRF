# History

Dated records of releases up to 3.2.0rc1. They are kept as written, are not maintained, and are not a guide to the current code. For the current state see [../assurance/STATUS.md](../assurance/STATUS.md).

Everything here describes the tree at commit `6e7f971`. Commands, module paths (`georf.phy2`, `georf.shaping`, `scripts/validate_v23.py` and so on) and file locations (`research/…`, now `research/archive/…`) no longer exist under those names. To reproduce a record exactly, check out that commit.

| Record | What it is |
|---|---|
| [README-3.2.0rc1.md](README-3.2.0rc1.md) | The README as of 3.2.0rc1, with the stacked READMEs of earlier releases |
| [GATE-HISTORY.md](GATE-HISTORY.md) | Gate decisions from 2.0.0rc1 to 3.2.0rc1 |
| [V21-VALIDATION.md](V21-VALIDATION.md) | 2.1: polar reference, pilot-based estimation, TLS lab |
| [V22-VALIDATION.md](V22-VALIDATION.md) | 2.2: codeword selection (profile v3), pilot budget |
| [V23-VALIDATION.md](V23-VALIDATION.md) | 2.3: labeling and selection (profile v4) |
| [V31-VALIDATION.md](V31-VALIDATION.md) | 3.1: factorized decoder, puncturing study, telemetry context |
| [V2-GUIDE.md](V2-GUIDE.md) | 2.0 reproduction and integration guide |
| [diagrams/](diagrams/) | Per-release diagrams |

## Errata

The 2026-12 audit ([../assurance/AUDIT-2026-12.md](../assurance/AUDIT-2026-12.md)) found the following in these records. The records are left as written; read them with these corrections.

| Where | The record says | Read it as | Finding |
|---|---|---|---|
| V21, V22, V23, gate history | "NR polar mother-code reference", "NR-order polar" | An N = 32, K = 8 polar code using the NR reliability order. It is not a 5G NR configuration: NR uses the clause 5.3.3.3 block code for 8 bits. It has minimum distance 8 and is a weak reference under ML decoding | A2 |
| V21, V22, V23 | Comparisons "against polar" as evidence about competitiveness | The NR-conformant (32, 8) code and a searched [32, 8, 12] code both beat every byte codebook in white noise; see `research/results/reference_comparison.json` | A2 |
| All validation reports | Block (byte) error rates | Per-codeword results. They do not give frame error rate: a frame of N codewords fails with probability 1 − (1 − p)^N | A1 |
| V23, its addendum, README | "shaping", "jointly shaped", "constellation optimization" | Labeling and codeword selection on a fixed 5-PSK constellation. No shaping is done | B1 |
| V31 | "constant-envelope" | Constant-modulus symbols. The filtered waveform is not constant-envelope | B2 |
| V2 guide, audit file, addendum | "sample noise setting", "15 dB sample-domain channel parameter" | Es/N0 = 15 dB at the matched filter. Uncoded QPSK is also error-free there | B3, A5 |
| V23 | "minimum distance rises 12.73 %", "union bound drops 10.46 %" | 0.52 dB of asymptotic gain, less at the error rates tested | B4 |
| README | "61.2 % fewer IQ samples" | The rate ratio 15/39 between profiles v2 and v1 | B4 |
| V2 construction, addendum | "ordinary Reed–Solomon direct sum" control | A deliberately weak control with minimum distance 4 | A8 |
| V21, V22, V23 | "Rayleigh" results | Independent fading per symbol with gains known to the receiver: an upper bound on the benefit of diversity. Block fading is the realistic model | A7 |
| V21, V22 | Pilot overhead and delay-Doppler results | Results on an algebraic cyclic model with non-physical parameters. They do not transfer to the modem | A7 |
| V22, V23 | Comparisons at 2 dB resting on 1 to 12 errors | Inconclusive. The current harness requires 100 error events | C1 |
| V21 | "`lean/FiniteFiber.lean` is a new candidate core proof" | Two arithmetic identities about one fiber; not a statement about the code. Still uncompiled | D4 |
| CNSA alignment (3.1 text) | "The historical custom session uses ML-KEM-768, ML-DSA-65 and SHA-256" | True of releases before 3.2. Since 3.2 the session uses ML-KEM-1024, ML-DSA-87 and SHA-384 | |
