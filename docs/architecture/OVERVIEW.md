# Architecture overview

GeoRF-PQ is one Python package, `georf`, in five subpackages. It is a simulation and analysis suite: it produces and consumes arrays of complex baseband samples and never drives hardware.

## Packages and dependency rule

```mermaid
flowchart LR
  coding --> phy
  coding --> experiments
  phy --> security
  phy --> experiments
  phy --> cli
  security --> cli
  telemetry
```

An arrow means "is imported by". Imports go left to right only.

| Package | Responsibility | Must not |
|---|---|---|
| `georf.coding` | Finite fields, code families, byte codebooks, decoders, bounds, the Reed–Solomon and LDPC outer codes, reference codes. Pure mathematics on integers and symbol arrays | Know about samples, files or keys |
| `georf.phy` | Pulse, channel simulator, acquisition and tracking, frame formats, wire profiles, IQ files | Do cryptography |
| `georf.security` | Laboratory session, OpenSSL-based TLS/PKI/signing labs, production gate | Be imported by `coding` or `phy` |
| `georf.telemetry` | Consent-based location context and bounded record framing | Depend on any other subpackage |
| `georf.experiments` | Every experiment, on one Monte Carlo harness | Be imported by library code |

`georf.cli` is the command-line front end.

## Single implementations

These exist exactly once. Reuse them; do not add a second.

| Concern | Lives in |
|---|---|
| Gaussian elimination, rank, kernel, exhaustive codebook | `coding/field.py` |
| Exact ML decision, dense and factorized | `coding/decoders.py` |
| GF(256) arithmetic for both outer codes | `coding/gf256.py` |
| Heisenberg–Weyl operators and their group law | `coding/weyl.py` |
| PSK alphabets, chord table, codebook geometry, union bound | `coding/modulation.py` |
| Griesmer, locality, Shannon and finite-blocklength references | `coding/bounds.py` |
| Acquisition and tracking receiver | `phy/receiver.py` |
| Channel simulation | `phy/channel.py` |
| Symbol-level Monte Carlo loop and stopping rule | `experiments/harness.py` |
| Invocation of the OpenSSL tool | `security/openssl.py` |

## Transmit and receive paths

```mermaid
flowchart LR
  P[payload bytes] --> F[framing: header, CRC, outer code]
  F --> B[byte to inner codeword, 256-word codebook]
  B --> M[PSK symbols after the preamble]
  M --> R[RRC pulse, 4 samples per symbol]
  R --> C[(channel simulator)]
  C --> MF[matched filter]
  MF --> A[acquisition: segmented correlation, threshold from false-alarm rate]
  A --> E[carrier offset and gain estimate]
  E --> T[per-codeword ML decision with phase, frequency and timing tracking]
  T --> D[framing: outer decode, CRC check]
  D --> O[payload bytes]
```

- A **profile** is a preamble, a 256-word byte codebook and a frame format. `phy.encode(data, profile)` and `phy.decode(samples, profile)` are the whole public surface. Profiles are selected by name; nothing is negotiated. See [WIRE-PROFILES.md](WIRE-PROFILES.md).
- The **inner code** maps one byte to one short codeword (39 ternary or 15 quinary PSK symbols) and is decoded by exhaustive maximum likelihood.
- The **outer code** works across the bytes of a frame. Without one a frame is a string of independent 8-bit blocks and fails when any one fails. In profile v5 it is Reed–Solomon over GF(256), decoded from hard decisions ([ADR-0003](decisions/0003-profile-v5-concatenated-code.md)). In v6 it is an LDPC code over GF(256), decoded iteratively from the likelihood of every inner codeword ([ADR-0008](decisions/0008-profile-v6-soft-decision-outer-code.md), [theory](../theory/OUTER-CODE.md)).
- The **receiver** is the same for every profile. See [ADR-0004](decisions/0004-one-tracking-receiver.md).

## Security components

```mermaid
flowchart LR
  S[session: in-process ML-KEM-1024, ML-DSA-87, HKDF-SHA-384, AES-256-GCM] --> L[link: direct or simulated modem]
  O[openssl.py] --> TLS[tls_lab and tls_bridge]
  O --> PKI[pki_lab]
  O --> SIG[release_signing and release_signature_lab]
  O --> AS[assurance inventory]
  AS --> G[require_production: always raises]
```

Two cryptographic module boundaries exist and must not be confused: the `cryptography` package used in process by the session, and the OpenSSL command-line tool used by the labs. Neither is claimed to be a validated module. See [ADR-0006](decisions/0006-cryptographic-module-boundaries.md).

## What is deliberately absent

- No equalizer. Delay spread beyond a fraction of a symbol is expected to fail.
- No code on the channel symbols themselves. The frame-length code of v6 sits on top of the 15-symbol inner codebook, which caps what it can reach.
- No hardware abstraction, no network service beyond localhost labs, no production key management.

Open work is tracked in [../assurance/STATUS.md](../assurance/STATUS.md).
