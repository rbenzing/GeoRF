# Reproducibility and engineering guide

From the repository root, use Python 3.11+ and a virtual environment. On Windows activate `.venv\Scripts\Activate.ps1`; on POSIX `source .venv/bin/activate`.

```sh
python -m venv .venv
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf.rhec
python -m georf.affine
```

For the historical security demo use OpenSSL 3.5+ with ML-KEM and ML-DSA on PATH. Run `python -m georf secure-demo`. It is laboratory code and not a reviewed deployable protocol. The previous baseband modem uses the old ternary code, not RHEC; the new implementation is a standalone mathematical module. No transmission is needed.

## API example

```python
import numpy as np
from georf.rhec import RHEC
c = RHEC(5, 2)
m = np.arange(c.k) % c.q
w = c.evaluate(m)
assert c.recover_fiber(0, [(1, w[0,1]), (2,w[0,2])]) == w[0,0]
print(c.n, c.k, c.d_lower)
```

The generator is intentionally capped at 5 million entries; use `evaluate` for large cases. Only prime fields and small practical parameter ranges are supported; fixed-width arithmetic is not arbitrary precision. No production decoder for this family is implemented. Local interpolation is exact for known correct helpers; it is not a general noisy-channel decoder.

## Benchmark protocol

Pre-register code parameters, payload bits, channel uses, modulation, total energy, pilot/guard overhead, channel estimation assumptions, and stopping criteria. Compare matched Reed–Solomon/Reed–Muller/matrix-product codes, then standard LDPC and polar with matched payload and channel uses. For a future sampled delay-Doppler test compare OFDM and OTFS with equivalent pilot overhead and channel knowledge. Report Eb/N0, BLER and 95% intervals, throughput, runtime, memory and operations; for zero errors report a confidence bound, not a zero true error rate. Separate algorithmic complexity from measured execution and energy. Use paired seeds where justified, independent validation seeds, and include negative outcomes. No over-the-air experiment is implied.

## Acceptance gates

- Mathematical: prove code dimension/distance/locality; test independent implementation; characterize equivalence to matrix-product and Hirzebruch codes.
- Algorithm: implement a decoder and verify against exhaustive ML at small parameters; test noisy helpers and erasures.
- Comparative: demonstrate a reproducible gain at matched rate/overhead; not satisfied by distance alone.
- Protocol: retain established PQC; external review before any production claim.
- Release: include exact environment, seed, raw JSON and test output. Never edit historical measurements to match a desired outcome.

The GitHub Actions workflow is provided for future repository runs; it was not executed on GitHub. The local environment is recorded in `research/environment-v1.1.json`. BibTeX for the core citations is provided in `docs/references.bib`; the full 20-source bibliography is in `docs/REFERENCES.md`.
