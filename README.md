# GeoRF-PQ

An offline research suite for short algebraic-geometry codes, a simulated complex-baseband modem, and laboratory post-quantum transport.

**Status: research. Not approved for production or deployment.** Nothing here drives radio hardware, nothing has been transmitted, and no cryptographic component is certified or independently reviewed. What is and is not established is recorded in [docs/assurance/STATUS.md](docs/assurance/STATUS.md).

## What is in it

- **Codes.** Evaluation codes on a resolved cone over small prime fields, with exact parameters, proofs and comparison against standard bounds. The comparison is unfavourable and is reported as such: the [15, 5, 6] code over GF(5) has a smaller minimum distance than most random codes of the same size.
- **Modem.** Six wire profiles from payload bytes to complex baseband samples and back: pulse shaping, frame acquisition with a threshold derived from a false-alarm rate, carrier and clock tracking, a Reed–Solomon outer code in profile v5 and a soft-decision LDPC outer code over GF(256) in v6.
- **Channel simulator.** Noise, carrier and clock offset, fractional delay, tapped-delay-line multipath and block fading.
- **Security labs.** An in-process ML-KEM-1024 / ML-DSA-87 / AES-256-GCM session, and localhost TLS 1.3, PKI and release-signing exercises with OpenSSL. A production gate that always fails closed.
- **Experiments.** Every result in the documents comes from a registered, seeded experiment.

## Install

Python 3.11 or later.

```sh
python -m pip install -e ".[dev]"      # add ,geo for the optional H3 location test
python scripts/check.py                # lint, format and tests
```

The TLS, PKI and signing labs also need OpenSSL 3.5 or later on `PATH`. Without it those tests are skipped and say so.

## Use

```sh
python -m georf encode payload.bin capture       # writes capture.sigmf-data and capture.sigmf-meta
python -m georf decode capture recovered.bin
python -m georf profiles                         # list the wire profiles
python -m georf secure-demo                      # laboratory PQC session over the simulated modem
```

Profile v5 is the default. Pass `--profile v6` for the soft-decision outer code, `--profile v1` to `v4` for the older, frozen profiles, and `--raw` for bare complex64 files. Profiles are chosen explicitly and never negotiated.

```python
from georf import phy
from georf.phy.channel import simulate

waveform = phy.encode(b"hello")  # complex samples, 4 per symbol
capture = simulate(waveform, es_n0_db=3.0, cfo=1e-3)  # noise and a carrier offset
assert phy.decode(capture) == b"hello"
```

## Experiments

```sh
python -m georf.experiments list
python -m georf.experiments run frame_error_rate reference_comparison
python -m georf.experiments run all --quick      # smoke test; writes nothing
```

Full runs write to `research/results/`. Results recorded up to release 3.2.0rc1 are kept unchanged in `research/archive/`. See [research/README.md](research/README.md).

## Headline results

All in simulation; details and files in [docs/architecture/WIRE-PROFILES.md](docs/architecture/WIRE-PROFILES.md).

| | Profile v4 | Profile v5 | Profile v6 |
|---|---:|---:|---:|
| Outer code | none | Reed–Solomon, hard decisions | LDPC over GF(256), soft decisions |
| Information bits per symbol | 0.533 | 0.467 | 0.400 |
| Es/N0 for at most 10 % frame errors, 1 KiB payload | about 4 dB | about 0 dB | about −3 dB |
| Distance from the Shannon limit at that rate | about 7.5 dB | about 4.2 dB | about 2.0 dB |

- Coding one byte at a time, as profiles v1 to v4 do, loses most of the available coding gain. The outer code of v5 recovers about 4 dB of it. Decoding the outer code iteratively from soft decisions, as v6 does, recovers about 2 dB more. In 132,000 frames above its waterfall, with ideal synchronization, the v6 decoder never settled on a wrong codeword. v5 is still the default; switching is an open decision.
- In an 8-bit, 16-slot comparison in white noise, the block code that 5G NR specifies for this size and a searched [32, 8, 12] code both beat every byte codebook here. Under block fading no code is distinguishable from another: the channel, not the code, sets the error rate.
- The receiver tolerates a carrier offset of 3×10⁻³ cycles per sample and a clock offset of 300 ppm on a 1 KiB frame.

## Security labs

```sh
python -m georf.security.tls_lab                          # strict localhost TLS 1.3
python -m georf.security.pki_lab
python -m georf.security.assurance --require-production   # always fails, by design
```

Read [docs/assurance/SECURITY-ASSURANCE.md](docs/assurance/SECURITY-ASSURANCE.md) before drawing any conclusion from these.

## Documentation

- [AGENTS.md](AGENTS.md): how to change this repository, for people and AI agents.
- [docs/README.md](docs/README.md): the documentation map.
- [docs/architecture/OVERVIEW.md](docs/architecture/OVERVIEW.md): how the pieces fit.
- [docs/assurance/AUDIT-2026-12.md](docs/assurance/AUDIT-2026-12.md): the engineering and standards audit and how each finding was resolved.
- [CHANGELOG.md](CHANGELOG.md): what changed.

## Licence

Apache License, Version 2.0. See [LICENSE](LICENSE), [NOTICE](NOTICE) and [the decision record](docs/architecture/decisions/0007-licence.md).

Copyright 2026 The GeoRF-PQ Authors.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
