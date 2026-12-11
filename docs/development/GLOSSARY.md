# Glossary

These terms are binding in code, tests and documents. Several entries exist because the 2026-12 audit found the wrong word in use.

## Signal and channel

| Term | Meaning here | Do not write |
|---|---|---|
| **Es/N0** | Symbol energy over noise density at the matched-filter output, for a unit-gain channel. The noise variance per complex sample in the simulator is 10^(−Es/N0/10). In code: `es_n0_db` | "db", "sample-domain SNR", "sample noise setting" |
| **Per-sample SNR** | Signal power over noise power per sample. At four samples per symbol it is 6.02 dB below Es/N0 | Es/N0 |
| **Eb/N0** | Es/N0 minus 10·log10(information bits per symbol). Use it when comparing different rates | |
| **Constant-modulus** | Every symbol of the alphabet has the same magnitude, as in PSK. A property of the symbols | "constant-envelope" |
| **Constant-envelope** | The continuous-time waveform has constant magnitude, as in CPM or GMSK. The RRC-filtered waveforms here are not: measured peak-to-average power is 3.4 dB | For anything in this project |
| **Pulse shaping** | Filtering symbols with the root-raised-cosine pulse | |
| **Baseband simulation modem** | What `georf.phy` is. It processes sample arrays. There is no carrier, amplifier or antenna | "radio", "RF link" for the software |
| **Carrier offset** | Frequency difference between transmitter and receiver. In the simulator, cycles per sample | |
| **Clock offset** | Sample-rate difference between transmitter and receiver, in parts per million | |
| **Sync floor** | The Es/N0 below which acquisition fails regardless of the code. Set by the detection threshold | |
| **Block fading** | One fading gain per inner codeword or per frame; a result says which. Per frame is the realistic model for short frames. Per inner codeword, with the gain known, is what an ideal interleaver and channel estimate would give the outer code | "fast fading", "slow fading" without the block length |
| **Outage probability** | The probability that one fading gain leaves the Es/N0 below what the rate needs. With one gain per frame no code does better than the outage probability at the Shannon limit for its rate | |
| **Ergodic limit** | The mean Es/N0 at which the capacity, averaged over the fading, equals the rate. The limit for a code that spans many independent fades | |
| **Independent fading** | One gain per symbol, known to the receiver. An upper bound on the benefit of diversity | "Rayleigh results" without saying which |
| **Cyclic delay-Doppler model** | The finite Heisenberg–Weyl toy model in `phy/delay_doppler.py`. Not physical multipath | "OTFS", "multipath channel" |

## Coding

| Term | Meaning here | Do not write |
|---|---|---|
| **Labeling** | The map from field symbols to constellation points. In v4, a per-coordinate multiplier in {1, 2} | "shaping" |
| **Expurgation**, **codeword selection** | Keeping a subset of a code's words. v3 and v4 keep 256 of 3125 | "shaping" |
| **Shaping** | Changing the positions or probabilities of constellation points to approach a Gaussian input. Not done anywhere in this project; constant-modulus signalling has no shaping gain | For labeling or selection |
| **Inner code** | The byte-to-codeword map: 39 or 15 PSK symbols per byte, decoded by exhaustive ML | |
| **Outer code** | The code across the bytes of a frame: Reed–Solomon in profile v5, an LDPC code over GF(256) in v6 | |
| **Hard decision**, **soft decision** | A hard decision is the single most likely codeword. A soft decision keeps the likelihood of every codeword. v5 decodes its outer code from hard decisions, v6 from soft ones | "soft" for a quantized hard decision |
| **Constrained capacity** | The mutual information of a channel whose input is restricted to a fixed signal set, here the 256 inner codewords. Below the Shannon capacity, which allows any input | "capacity" unqualified |
| **Error floor** | The region where the error rate stops falling steeply with Es/N0, usually because of low-weight codewords. None is visible for the v6 code down to about 10⁻⁴ per frame, with ideal synchronization or through the full receiver (`error_floor.json`, `receiver_error_floor.json`), although its payload codes have codewords of weight 5 (`low_weight_codewords.json`) | |
| **Wrong codeword** | A decoder output that satisfies every check but is not what was sent. Only the CRC can catch it | "undetected error", unless it also passes the CRC |
| **Ideal synchronization** | A simulation in which the receiver is given timing, carrier, gain and noise variance. The difference from the full receiver is the cost of synchronization | |
| **Cycle slip** | A tracking loop leaving lock and settling, if at all, at a different phase | |
| **Block error rate (BLER)** | Probability that one inner codeword is decided wrongly | "error rate" unqualified |
| **Frame error rate (FER)** | Probability that a whole frame fails its checks | BLER |
| **Locality**, **availability** | Number of other symbols needed to repair one erased symbol, and the number of disjoint ways to do it. Storage metrics | As a link-performance advantage |
| **Griesmer bound** | n ≥ Σ ⌈d/qⁱ⌉ for i from 0 to k − 1. An upper bound on d, not always achievable | |
| **Locality bound** | d ≤ n − k − ⌈k/r⌉ + 2 for locality r | |
| **Normal approximation** | Finite-blocklength estimate of the best achievable error rate. An approximation, not a bound, and loose at very short lengths | "bound", "limit" |
| **Exact ML** | Maximum-likelihood decision by comparing every candidate. What every inner decoder here does. The v6 outer decoder is iterative and is not maximum likelihood | |

## Baselines

| Term | Meaning here |
|---|---|
| **Polar code with NR reliability order** | An N = 32, K = 8 polar code using the reliability sequence of TS 38.212. Not an NR configuration: NR uses polar coding from 12 payload bits upward, with a CRC. Minimum distance 8 |
| **NR small-block code** | The (32, K) code of TS 38.212 clause 5.3.3.3 for 3 to 11 bits. The NR-conformant reference for 8 bits. Minimum distance 12 at K = 8 |
| **Searched d = 12 code** | A [32, 8, 12] code with five minimum-weight words found by computer search for this project. Best known is d = 13 |
| **Direct-sum control** | A direct sum of short Reed–Solomon codes with d = 4. Deliberately weak; not a tuned baseline |

## Security

| Term | Meaning here |
|---|---|
| **Session** | The laboratory handshake and record layer in `security/session.py`. Not a standard protocol |
| **Lab** | A localhost exercise of the OpenSSL tool: `tls_lab`, `pki_lab`, `release_signature_lab` |
| **Production gate** | `assurance.require_production()`. It always raises |
| **Category 3, Category 5** | NIST security categories of the ML-KEM and ML-DSA parameter sets. A label for parameters, not a certification |
| **CNSA 2.0 profile** | The `cnsa2` TLS policy test: ML-KEM-1024, ML-DSA-87, AES-256-GCM with SHA-384, TLS 1.3 only. Alignment with an algorithm policy, not compliance |

## Evidence

| Term | Meaning here |
|---|---|
| **Archive** | `research/archive/`: results recorded up to 3.2.0rc1. Immutable |
| **Results** | `research/results/`: output of the current code |
| **Conclusive point** | An operating point with at least 100 error events for every codebook |
| **Frozen** | Pinned by a digest in the test suite; never changed |
