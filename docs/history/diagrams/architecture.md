# Architecture and geometry diagrams

## Resolution and evaluation

```mermaid
flowchart LR
 A[Rank-one symmetric cone] --> B[Explicit line bundle resolution]
 B --> C[Projective directions]
 B --> D[Exceptional zero section]
 C --> E[Fiber t in finite field]
 D --> F[Evaluate bounded sections]
 E --> F
 F --> G[Matrix-product code]
 G --> H[Affine restriction]
 H --> I[Weyl-covariant phase codebook]
```

## Recovery paths at an affine coordinate

```mermaid
flowchart TB
 X[Erased coordinate x,t] --- F[Fiber: same x, other t]
 X --- L1[Chart line: fixed t, direction v1]
 X --- L2[Chart line: fixed t, direction v2]
 F --> P[Degree r interpolation]
 L1 --> Q[Degree D plus 2r interpolation]
 L2 --> Q
 P --> R[Recovered symbol]
 Q --> R
```

## System boundary

```mermaid
flowchart LR
 A[Authenticated transport] --> B[Channel encoder]
 B --> C[Phase mapping]
 C --> D[Offline channel]
 D --> E[Reference acquisition and equalization]
 E --> F[Local or global decoder]
 F --> G[Authenticate and decrypt]
 H[Unknown Weyl action] -. ambiguity .-> E
```

The diagram describes the research target. v1.1 has a mathematical RHEC encoder and interpolation module, not a complete RHEC modem. The v1.0 modem and PQC demonstration remain separate.

## Rendered diagrams (SVG)

![Resolution and evaluation](resolution.svg)

![Local recovery](recovery.svg)

![Research target architecture](system.svg)

The editable Graphviz DOT sources are alongside the SVG files. Regenerate with `dot -Tsvg resolution.dot -o resolution.svg` (and similarly for each file).
