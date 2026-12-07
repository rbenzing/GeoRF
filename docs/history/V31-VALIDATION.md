> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# GeoRF-PQ 3.1.0rc1 — validation and release decision

**Decision: research release candidate; production GA not approved.** The source is an offline laboratory platform. No military qualification, regulatory authorization, external review, or actual radio testing is claimed. The requested version number is used for the integrated source snapshot; intermediate milestone versions are not represented as separately completed releases.

## Implemented milestone work

| Milestone | Evidence | Status |
|---|---|---|
| 2.4 structured decoding | `georf.structured`, optional v4 receiver, 20,000 paired decisions; lower multiplication count but slower Python | Local implementation |
| 2.5 higher rate | Exhaustive complete-fiber puncturing study; [12,5,4] and [9,5,2] possible; not selected for wire use | Research only |
| 2.6 standards | Retained short NR-order polar benchmark; full standardized LDPC/OTFS not implemented | Open |
| 2.7 laboratory interfaces | Bounded offline IQ file adapter and aligned sample-domain FIR estimator | Partial; no GNU Radio or live SDR |
| 2.8 security | Category 5 PQC selections via local hybrid TLS 1.3; formal proof compilation unavailable | Partial |
| 2.9 PNT | Optional coarse H3 cell, minute bucket, uncertainty bucket; no-fix fallback, canonical parsing | H3 real-library test pending |
| 3.0 integration | v4 wire preserved, optional decoder integrated, bounded telemetry record framing | Research RC |
| 3.1 privacy | Explicit consent, resolution cap, coarsening, timestamp freshness check; tests and CI definition | Local core tested; H3 pending |

## Reproduce

```sh
python -m pip install -e '.[geo]'
python -m unittest discover -s tests -v
OPENBLAS_NUM_THREADS=1 python -m scripts.validate_v31
python -m georf.tls_lab --iq --profile v4 --security category5
```

Use OpenSSL 3.5 or newer with the relevant hybrid groups and ML-DSA signature algorithms. The lab uses ephemeral self-signed pinned certificates, not a production trust infrastructure. See [OpenSSL 3.5 SSL_CONF_cmd](https://docs.openssl.org/3.5/man3/SSL_CONF_cmd/) and [H3 Python API](https://uber.github.io/h3-py/api_quick.html). The hybrid category label describes the ML-KEM and ML-DSA parameter sets, not an overall system certification or CNSA 2.0 compliance claim. Category 3 remains the existing default. The new profile is explicit and rejects classical-only negotiation.

## GeoPNT record semantics

The API accepts an externally provided fix; it does not collect GPS data. With consent disabled (default), no location fields are retained, including time. Consent-enabled data is converted through H3 at resolution 0–5; default 4. Timestamp rounded down to a UTC minute, fix uncertainty rounded upward to 100 m buckets. This is reported sensor uncertainty, not the size of the geographic cell. The sender can reduce resolution with `coarsen` but cannot increase it. H3 is a dependency, not reimplemented. Installation was attempted locally and failed because no package was available; one real-library test is skipped, not counted as passing. Hosted CI is defined to install the optional package and exercise that test. Freshness is not replay protection, and an authenticated claim does not prove physical presence or GNSS integrity. Do not use location as key material, waveform input, authorization proof, or automatic device tracking.

Binary record: big-endian `>4sBBQQI` (26 bytes), magic GP31, presence flag, resolution, H3 integer, UTC minute, uncertainty metres, followed by up to 16,000 bytes of payload. Absent location requires all remaining header fields zero. `telemetry_stream` adds a bounded 4-byte length prefix; use only over an already authenticated confidential byte stream with application-controlled timeouts. It is not a security protocol; the separate TLS lab tests do not certify a deployed location-aware application. Do not log precise fixes or retain location unnecessarily. Even coarse cells can identify sensitive routines when linked across time; recipients require separate authorization and retention policy.

## Decoder experiment

For the constant-envelope v4 codebook, with known per-symbol channel h, the squared Euclidean metric is minimized by maximizing the sum of Re(conj(h_j)*y_j*conj(s_j)). Precompute five possible values per symbol and gather the values specified by each candidate. For 256 candidates and 15 coordinates, this reduces complex metric products from 3840 to 75 (51.2x, excluding the common channel compensation). Score accumulation still requires 3840 real additions (implementation initializes scores to zero). Floating-point ties can differ from dense BLAS due to rounding. The new decoder is opt-in; dense remains default because it was faster. It is not a multipath or unknown-channel ML decoder.

The rate study enumerates all subsets of 3–5 complete affine fibers with 3–5 t values, retaining only injective codes. Shorter [12,5,4] and [9,5,2] candidates sacrifice minimum distance. No claim of global optimality, higher net RF throughput, or a new theorem. See raw JSON for each evaluated construction.

The sample-domain estimator uses an aligned known training vector and a stationary linear convolution matrix. It estimates a five-tap channel using least squares; it does not perform acquisition, equalization, or physical SDR operation.

## External gates

Full LDPC/OTFS comparisons, sample-domain multipath acquisition and equalization, real GNU Radio/SDR tests, H3 real-library tests, Lean compilation, hosted platform CI, independent mathematical and security review, production PKI/transport design, licensing and regulatory/compliance review remain open. Do not deploy for critical communications based on these experiments. Owner license selection remains required for public distribution.

## CNSA 2.0 alignment addition

The standalone `cnsa2` localhost TLS test passed ten checks (one positive and nine negative). The ML-DSA-87 signature laboratory test passed verification and two tamper checks. The full suite ran 66 tests, 65 passed and one optional H3 test skipped. See [CNSA2-ALIGNMENT.md](CNSA2-ALIGNMENT.md) for scope and open compliance gates. Historical hybrid Category 5 tests are not strict CNSA evidence.
