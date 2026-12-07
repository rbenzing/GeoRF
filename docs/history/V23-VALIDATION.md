> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# v2.3 — Joint symbol labeling and byte-codebook selection

Research release candidate; no production or worldwide novelty claim. In the GF(5) parent code `[15,5,6]`, select 256 distinct words from 3125. For a public coordinate multiplier vector `a` in `{1,2}^15`, transmit `phi_a(c)_j = exp(2 pi i a_j c_j/5)`. Multipliers are invertible in GF(5), so relabeling preserves Hamming distance and allows recovery of the original field symbols. The complex mapping is not generally an ambient isometry: multiplying a symbol label by 2 exchanges short and long pentagon chords. It is not secret, not an encryption method, and not a new resolution theorem.

## Explicit objective

For two words let n1 count coordinate differences congruent to ±1 after labeling, and n2 count differences congruent to ±2. Squared Euclidean distance is `D = ((5-sqrt(5))/2)n1 + ((5+sqrt(5))/2)n2`. The fixed-point search rounds each chord to six decimals. At complex-symbol SNR gamma, coherent AWGN pairwise confusion probability for exact ML is `0.5 erfc(sqrt(gamma D/4))`. Uniform-byte union bound is `U = (2/256) sum_{i<j} P(i->j)`. It is an upper bound (may exceed 1 at low SNR), not a measured BLER. Design SNR is 2 dB.

The algorithm enumerates 16 predetermined label vectors (including identity, fixed patterns, seeded random patterns), greedily selects 256 words for each, chooses the smallest analytic objective among candidates with fixed-point minimum distance at least 16909830, then makes strictly improving one-word swaps with the same floor. 54 swaps were accepted before no further improving feasible one-word swap was found (limit 96). The floor was chosen during exploratory design, not from holdout noise. This is a bounded heuristic, not a proof of global optimality. The frozen profile is in `georf/shape_profile.py`; any incompatible future profile requires a new magic/version. Search reproducibility may be sensitive to numerical ties; decoding is not dependent on rerunning the search.

## Results

| Metric | v3 | v4 | short polar reference |
|---|---:|---:|---:|
| Minimum squared distance | 15 | 16.9098300563 | 16 |
| Nearest pairs | 22 | 6 | 1536 |
| Mean squared distance | 29.9781 | 30.1092 | 32.1255 |
| 2 dB AWGN union bound | 0.00101284 | 0.00090690 | 0.00227329 |

The minimum distance rises 12.73%, with 72.7% fewer nearest pairs than v3. The analytical union bound drops 10.46%. Both geometric profiles occupy 15 information-bearing complex uses per byte; one known unit-energy symbol is appended in the benchmark to match the polar reference's 16 uses. The actual IQ profile still uses 15 symbols per byte. This is not a complete PHY throughput comparison: synchronization, framing, channel estimation, modulation bandwidth and RF impairments are not in this benchmark.

Held-out seed 230701, 10000 messages per channel/SNR/configuration: 100000 matched trials, 300000 decoder decisions. Independent unit-variance Rayleigh coefficients per symbol with perfect receiver knowledge, or isotropic complex AWGN. Identical random message labels, noise and fading shared across profiles. Exact ML scores cancel candidate energy in these constant-energy books. Design did not use these Monte Carlo samples. See `research/shaping-v23.json` for errors and paired discordance counts. Exact paired binomial p-values are exploratory, unadjusted for multiple testing. v4 is not consistently better than v3 or polar; no general advantage is established. At 2 dB AWGN, 10/10000 v4 errors vs 12/10000 v3 and 29/10000 polar; exact paired unadjusted p = 0.832 and 0.00256 respectively. At -4 dB the polar reference has fewer observed errors. Zero observations do not establish zero error probability. Full standardized LDPC, NR polar and OTFS comparisons remain open.

## Recovery and integration

For original fiber labels, `c0 - 2 c1 + c2 = 0 (mod 5)`. Given two mapped symbols, invert each multiplier before applying the identity; then remap the recovered value as needed. All 3840 positions in the selected set tested. No claim of additional recovery availability. Profile `v4` has magic `GR4 01`, otherwise inherits v2 framing and CRC, and is explicitly selected; the receiver does not negotiate or downgrade. CRC is not authentication. 52 regression tests passed. Local OpenSSL 3.5.5 mutual TLS with ML-DSA-65 and X25519MLKEM768 traversed 131 simulated IQ frames, 65425 wire bytes, 4073923 IQ samples, no detected mismatch. Four negative handshake cases passed. This is not physical RF or an independent security audit.

## Reproduce

`python -m unittest discover -s tests -v` and `python scripts/validate_v23.py`. Original benchmark and design output preserved under `research/`. Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, cryptography 46.0.4, OpenSSL 3.5.5; BLAS thread count 1 for experiments. The benchmark covers byte blocks, not long FEC frames. All previously documented external GA gates remain open. See [GA checklist](GA-CHECKLIST.md).
