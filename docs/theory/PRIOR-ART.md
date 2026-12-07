# Prior-art and novelty review — 2026-12-07

## Scope and conclusion

Targeted public web search of algebraic geometry, coding theory, modulation, recent LRC papers, and standards. Search terms: blowups exceptional divisors evaluation codes; projective bundles locally recoverable codes; Hirzebruch surfaces; nested matrix-product codes; finite Heisenberg-Weyl communications; coded OTFS; Reed-Muller locality. Not an exhaustive patent, IEEE Xplore, MathSciNet, or citation-graph review. No exact full-stack implementation identified; absence from these searches is not evidence of novelty. No patentability assessment. See [bibliography](REFERENCES.md) for original papers and links.

| Candidate claim | Closest prior art | Assessment |
|---|---|---|
| Blowup adds evaluation coordinates | Blache/Hallouin; Davis; Nardi | Known approach |
| Fiber interpolation and multiple recovery paths | Aguilar et al.; Salgado/Vicino; hierarchical LRC literature | Known approach |
| Nested-degree coefficient code on resolved cone | Blackmore/Norton; Reed–Muller and Hirzebruch codes | Explicit matrix-product specialization; not a new class |
| Distance bound | Serre (R21), Sørensen (R22) and fiber root bound | Derived combination of known results |
| Distance of a code with locality | Gopalan, Huang, Simitci, Yekhanin (R23) | Standard bound; the codes here fall well short of it |
| Outer code over a short inner code | Forney (R25) | Classical concatenation, used by profile v5 |
| Weyl-invariant phase code | Howard/Calderbank/Moran; Reed–Muller phase codes | Established area; specific action derived here, equivalence review needed |
| Delay-Doppler processing | Hadani et al.; coded OTFS | Established |
| ML-KEM and ML-DSA | NIST standards | Standard composition, not a new PQC primitive |
| Chart-glued non-matrix-product code + matched soft receiver | Open project question | Potentially publishable if new invariant, theorem, or measurable benefit is established |

## Strongest overlap

Blache/Hallouin describe blowup-derived evaluation codes, including exceptional coordinates. Nardi evaluates sections on Hirzebruch surfaces; the m=2 total space O(-2) is an open part of a Hirzebruch surface. Aguilar et al. use projective bundles to obtain locality and availability, including asymptotically good families. Our low-degree family has extremely low rate at m=6, so their rate results are particularly relevant. Howard et al. explicitly connect finite Heisenberg–Weyl groups to classical error correcting codes and waveforms; we cannot claim the connection as original. Matrix-product equivalence is exact, not just similarity.

## Publication strategy

Publish an honest reproducibility note before claiming a new code. A stronger paper needs: (1) compare generator spaces to Nardi/projective bundle codes under puncturing, monomial equivalence and coordinate permutations; (2) compare dual weight enumerators, automorphism groups and generalized weights; (3) demonstrate a truly new construction or decoder; (4) run matched PHY benchmarks and report failures. Search patent databases and consult counsel before any public disclosure if patent rights matter. The current paper draft is not a patent filing or peer-reviewed publication.
