# Constant-modulus relabeling of a constrained geometric evaluation code

**Internal research manuscript — not peer reviewed.**

## Abstract
We investigate a coordinate-dependent field-label mapping and nonlinear byte subset of a short GF(5) evaluation code. Invertible coordinate relabeling preserves its algebraic locality after inverse mapping, but changes Euclidean distances under pentagonal PSK. A constrained deterministic greedy-and-swap search increases the squared minimum distance from 15 to 16.90983 (0.52 dB asymptotically) relative to the previous selected byte subset, with no extra symbol slots. A held-out experiment finds mixed improvements relative to a short polar code that uses the NR reliability order but is not an NR configuration and the previous profile. No general superiority or novelty is claimed.

## Construction and proof
Let C be the existing `[15,5,6]` parent described in `../GLUED-CODE.md`, and `S` a subset of 256 distinct words. For `a_j` nonzero in GF(5), `c_j -> a_j c_j` is bijective. Consequently the map is injective on S and the Hamming support of every pair difference is unchanged. On the complex unit circle it may exchange the two distinct nonzero chord lengths. Thus for labeled differences of types ±1 and ±2, the squared distance equals `n1 (5-sqrt(5))/2 + n2 (5+sqrt(5))/2`. Local recovery follows by inversion of the public coordinate multipliers and the original linear fiber identities. The constrained search and union-bound derivation, full data and limitations are in `../../history/V23-VALIDATION.md`.

## Related work and limitations
This is a coded-modulation design heuristic on an existing constrained evaluation code, not a new general resolution theorem, new cryptosystem, or proof of mathematical non-equivalence. See `../PRIOR-ART.md` and `../REFERENCES.md` for the underlying geometric and signal-processing literature. Publication requires deeper comparison to existing constellation labeling, expurgation and code selection methods, long-block FEC, standardized references and independent review.
