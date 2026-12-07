# Resolved-cone evaluation codes with finite Weyl covariance: construction, locality, and limitations

**Working manuscript — 2026-12-07. Not submitted or peer reviewed. Authorship to be determined by actual contributors.**

## Abstract
We describe a finite-field evaluation construction on the total space of the line bundle O(-2) over projective space, viewed as an explicit resolution of the rank-one symmetric matrix cone. Bounded-fiber-degree sections produce a matrix-product code with dimension and distance bounds derived from polynomial interpolation and Reed–Muller distances. The affine restriction admits local recovery along fibers and affine lines, and its phase-modulated codebook is closed under a finite Heisenberg–Weyl action. We prove an ambiguity for unknown channel group elements and show why unitary symmetry alone cannot yield an AWGN advantage. Finite experiments validate selected parameters, not superiority over modern FEC or a new general code class. Post-quantum security remains a separate transport-layer function.

## 1. Background and related work
See [prior art](../PRIOR-ART.md) and [references](../REFERENCES.md), especially R3–R14. The geometry is classical; the 2026 resolution overview motivates future constructions but is not needed for this one. The matrix-product identification is central and limits novelty.

## 2. Construction and propositions
See the complete definitions, generator, injectivity proof, distance argument, local interpolation theorem, Weyl law and synchronization obstruction in [construction](../RHEC-CONSTRUCTION.md). These are part of this draft by reference. The projective and affine versions must be distinguished. Distance is exact for fiber degree one; general higher fiber degree only has a lower bound here.

## 3. Computational methods
Enumerate normalized projective representatives and evaluate monomials over prime fields. Exhaustively enumerate all 5^6 messages for both q=5,m=2 variants. For q=7,m=6 use a proven lower bound and explicit witness, not exhaustive enumeration. Test Weyl composition and coefficient covariance on q=7,m=3 affine grids. Record source and deterministic seed in `src/georf/coding/rhec.py` and `src/georf/experiments/algebra.py`; JSON in `research/archive/rhec.json`.

## 4. Results
Projective [30,6,12]_5 and affine [25,6,8]_5 are exhaustively checked. The q=7,m=6 projective construction has [137256,62,72030]_7 by bound and witness. This extreme redundancy precludes claiming competitive spectral efficiency. Group-law and covariance tests compare predicted and actual complex phase vectors within numerical tolerance. No new RF gain is established. See the results JSON and test logs for exact counts. Older v1.0 benchmarks do not benchmark RHEC and must not be attributed to it.

## 5. Limitations and future work
The finite action is not a physical channel model or an OTFS modem. Unknown group actions create message ambiguity. Prior literature establishes both geometric locality and Weyl-based communications. Establish a genuinely distinct chart-glued family or demonstrably useful receiver before asserting originality. Compare rate, BLER, latency, pilot overhead and energy under a common channel and hardware budget. No claims of quantum security from geometry, no hardware measurements, no verified Lean proof.

## 6. Reproducibility and references
See [guide](../../development/EXPERIMENTS.md) and [bibliography](../REFERENCES.md). Reviewers can reproduce all finite experiments using the included code. Independent mathematical review is requested.
