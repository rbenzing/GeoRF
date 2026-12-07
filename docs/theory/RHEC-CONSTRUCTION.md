# RHEC: explicit resolved evaluation and Weyl covariance

Status: mathematical derivation and finite experiments; not independently peer reviewed. See [prior art](PRIOR-ART.md). The family is a matrix-product code, not claimed as a new general class.

## 1. Geometry and sections

Let q >= 5 be prime, m >= 2, D,r >= 1 and D+2r < q. Let X be the rank-at-most-one symmetric m by m matrix cone. Its resolution is the total space Y of O(-2) over P^(m-1). A point is represented by (a,t) with a nonzero, subject to (a,t) ~ (lambda a, lambda^-2 t). The map is Z=t aa^T. The zero section E maps to the origin. In each chart a_i=1, Y is affine m-space, so smooth. Away from zero, the image line of Z recovers [a] and the fiber scalar is unique in the normalized chart. The map is proper because the incidence description is closed in X times projective space. The original point count is 1+(q-1)N=q^m, where N=(q^m-1)/(q-1); the resolved count is qN.

Take sections of p*O(D) of bounded fiber degree r:

$$ F(a,t)=\sum_{j=0}^{r}t^j P_j(a),\quad P_j\in H^0(\mathbb P^{m-1},\mathcal O(D+2j)). $$

The equivalence scales F by lambda^D, hence it is a section, not a scalar-valued global function. Normalize the first nonzero a coordinate to one to fix a deterministic evaluation trivialization. An alternate trivialization changes code coordinates by nonzero factors; for PSK this need not be a Euclidean isometry. The exceptional slice F(a,0)=P_0(a) can carry distinct values even though pi(a,0)=0. Pullback of an ordinary function on X has constant values there. This compares different section spaces, not free information created by blowing up.

## 2. Explicit generator

Order normalized directions by first nonzero index, then lexicographic suffix; order t=0,...,q-1 inside each fiber. For each j list all nonnegative multiindices alpha with |alpha|=D+2j, lexicographically. Row (j,alpha), column (a,t) is t^j product_i a_i^alpha_i modulo q (0^0=1). Encode by row-vector multiplication or streaming polynomial evaluation. The affine version restricts a=(1,x), x in F_q^(m-1).

Length n=qN (projective), n=q^m (affine). Dimension k=sum_j binom(m-1+D+2j,m-1). To prove injectivity, an identically zero evaluated word forces each fiber polynomial to vanish identically since r<q. Then each P_j vanishes on the affine chart; its dehomogenization has each variable degree <q, hence is zero by repeated univariate interpolation. Homogenization recovers P_j. This proof works for both variants.

## 3. Distance

Let s be the largest j with P_j nonzero. At every direction where P_s is nonzero, a fiber has at least q-s nonzero symbols. The projective Reed–Muller distance for degree e<q is (q+1-e)q^(m-2); on the affine patch, the low-degree Reed–Muller bound is (q-e)q^(m-2). Therefore

$$ d_{proj}\ge(q-r)(q+1-D-2r)q^{m-2},\qquad d_{aff}\ge(q-r)(q-D-2r)q^{m-2}. $$

The lower bound is attained when r=1. Set P_0=0; for projective P_1 choose a_1 times D+1 factors (a_2-u a_1) with distinct u in F_q; affine choose D+2 distinct factors (x_1-u). Then F=t P_1, with q-1 nonzero fiber positions and the minimum weight of the constituent code. For r>1 the simple lower bound is not asserted tight.

At q=7,m=6,D=r=1: projective [137256,62,72030]_7; affine [117649,62,57624]_7. The projective information rate is about 0.0452%, or 0.00127 bits per complex 7-PSK symbol before all overhead. This is not a competitive high-rate PHY. The high relative distance is bought with extreme redundancy. Vary D,r or puncture only with fresh proofs/measurements.

## 4. Locality and availability

Each fiber is a degree-r polynomial in t. Any r+1 surviving distinct coordinates recover a target via Lagrange interpolation. There are floor((q-1)/(r+1)) disjoint choices of recovery sets for every target. In the affine chart, fix t and an affine line x+uv, v nonzero. Restriction is degree <=D+2r in u, so D+2r+1 surviving values recover the target. Distinct lines through x intersect only at x; fiber and chart-line recovery helpers are also disjoint. Thus when D+2r+1 <= q-1, the affine chart has at least

$$ \left\lfloor\frac{q-1}{r+1}\right\rfloor + \frac{q^{m-1}-1}{q-1}\left\lfloor\frac{q-1}{D+2r+1}\right\rfloor $$

pairwise disjoint recovery sets (mixed sizes). At q=7,m=6,D=r=1: 3 fiber sets of size 2 and 2801 line sets of size 4, at points in the chosen affine chart; not a claim of 2804 sets of size 2 or globally uniform chart locality. Local interpolation assumes erasures, not arbitrary undetected wrong helpers. Availability is not the same as simultaneous recovery capacity.

## 5. Matrix-product equivalence (important prior art)

Write C_j=ev(P_j) on the same normalized directions. Let V[j,t]=t^j. The code in fiber-slice order is precisely [C_0 ... C_r] V. This follows by expanding each t-slice and is a coordinate permutation of the implementation. Affine C_j are nested Reed–Muller codes. Projective C_j are homogeneous evaluations of different degrees and need not be nested; do not apply nested-code results without checking hypotheses. This is a direct specialization of the established matrix-product construction. The geometry supplies a section interpretation and exceptional coordinates, not automatic novelty.

## 6. Heisenberg representation and covariance

On the affine chart write F(x,t) with x in F_q^(m-1). Let omega=exp(2 pi i/q), S_F=omega^F. For a,b in F_q^(m-1), c in F_q, define

$$ W(a,b,c)S(x,t)=\omega^{b\cdot x+c}S(x-a,t). $$

Direct multiplication gives W(a,b,c)W(d,e,f)=W(a+d,b+e,c+f-a dot e). On coefficient space the corresponding affine action is F -> F(x-a,t)+b dot x+c. Translation preserves each degree bound; the added affine polynomial belongs to the j=0 space since D>=1. Thus the affine code's PSK image is closed under W, not just transformed into an unrelated constellation. This is an explicit finite representation, not a consequence of Fried–Goldman's real affine classification. General projective closure and physical delay-Doppler identification are not proved.

### Synchronization obstruction

For an unknown group element g and noiseless channel y=W(g)S_F, both (F,g) and (g.F,identity) produce the same y. For example F=0 and nonzero b give a valid distinct phase-ramp codeword. No decoder can uniquely infer arbitrary messages under this model without extra information or constraints. Pilot/reference acquisition, or a carefully designed orbit code with rate accounting, is necessary. Fixed unitary transforms also preserve distance and isotropic Gaussian noise; they cannot improve optimal AWGN performance alone. No security follows from this group action.

## 7. Research hypotheses (not theorems)

H1: use local interpolation and soft reliability to reduce computation at matched BLER and payload rate. H2: constrain/puncture code spaces using resolution chart incidence to improve rate while retaining useful locality. H3: after synchronization, test a genuine sampled delay-Doppler channel and equalizer with equal-overhead OFDM/OTFS controls. H4: find a non-matrix-product construction by imposing chart gluing constraints not separable into independent coefficient spaces, then prove non-equivalence using invariant comparisons. No evidence yet that these beat optimized standardized FEC.

## 8. Distance against standard bounds

A minimum distance means little without a reference. Every code of this family used in the project is compared with the Griesmer bound, n ≥ Σ ⌈d/qⁱ⌉ for i from 0 to k − 1, with the locality bound d ≤ n − k − ⌈k/r⌉ + 2 of Gopalan, Huang, Simitci and Yekhanin (R23), and with random codes of the same parameters. The numbers are produced by `python -m georf.experiments run bounds_table` and recorded in `research/results/bounds_table.json`.

| Code | d | Random codes | Griesmer bound | Locality bound, r = 2 |
|---|---:|---|---:|---:|
| [15, 5] over GF(5) | 6 | 7 is typical; 8 occurs | 10 | 9 |
| [39, 6] over GF(3) | 18 | 19 from 96 candidates | 24 | 32 |
| [120, 8] over GF(3) | 48 | 64 from 24 candidates | 78 | 110 |

Of 20,000 random systematic [15, 5] codes over GF(5), 54.5 % have a larger minimum distance than the geometric code. The bounds are upper bounds and are not always achievable; best-known values are tabulated at codetables.de.

The codes are therefore well short of what their parameters allow. That is the price of the fiber structure, and section 4 is the only thing bought with it.

### What locality is for

Locality and availability are metrics from distributed storage: they count how many surviving symbols are needed to repair one erased symbol, and in how many disjoint ways. They lower repair cost for erasures. On a noisy link decoded by soft-decision maximum likelihood they do not lower the error rate. The one use of the structure in decoding, the factorized metric, reduces the multiplication count but has measured slower than the dense decoder in NumPy (`research/results/factorized_timing.json`). No link-level benefit of locality has been demonstrated in this project, and none should be claimed.
