> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# GeoRF-PQ 3.2.0rc1 — security assurance research release

**Not production GA or CNSA certified.** See [v3.2 assurance and operator guide](docs/V32-ASSURANCE.md). Strict TLS defaults, migrated experimental session, detached signing tool, local PKI/CRL lab and fail-closed assurance gate. 72 tests passed and one optional H3 test skipped locally. No approved production key, validated module or accredited RNG evidence is supplied.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf.tls_lab
python -m georf.pki_lab
python -m georf.assurance
```

Historical release notes follow; their protocol descriptions are snapshots, not current defaults.

# GeoRF-PQ 3.1.0rc1 — offline research candidate

**Production GA and CNSA 2.0 certification are not approved.** See [CNSA 2.0 alignment](docs/CNSA2-ALIGNMENT.md), [v3.1 validation](docs/V31-VALIDATION.md) and [release gates](docs/GA-CHECKLIST.md). This snapshot preserves the v4 wire profile and all historical research. New features: opt-in factorized decoder, puncturing study, offline file interface, aligned FIR estimation, category-5 hybrid TLS lab, consent-based coarse H3 context and bounded record framing. H3 is optional and was not available locally. The location is unverified metadata, not a transmission control or cryptographic secret.

```sh
python -m pip install -e '.[geo]'
python -m unittest discover -s tests -v
python -m scripts.validate_v31
python -m georf.tls_lab --iq --profile v4 --security category5
python -m georf.tls_lab --security cnsa2
python -m georf.release_signature_lab
```

Historical v2.3 README follows (historical commands and numbers describe that release).

# GeoRF-PQ 2.3.0-rc.1 — joint geometric codebook and constellation optimization

**Offline research candidate, not production GA.** New `v4` byte profile with public per-coordinate GF(5) relabeling and constrained codebook selection. 52 local tests passed; 300,000 held-out decoder decisions and local hybrid TLS through simulated IQ. See [validation](docs/V23-VALIDATION.md), [research addendum](docs/papers/V23-SHAPING-ADDENDUM.md), [diagram](docs/diagrams/v23.md) and [GA gates](docs/GA-CHECKLIST.md).

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf encode-v4 input.bin signal.iq
python -m georf decode-v4 signal.iq output.bin
python -m georf.tls_lab --iq --profile v4 --security category3
python scripts/validate_v23.py
```

Historical documentation follows.

---

# GeoRF-PQ 2.2.0-rc.1 — offline research candidate

**Not production GA.** This release adds a deterministic, selected 256-word geometric byte codebook (`v3` IQ profile), a matched polar/random comparison and a stationary-channel pilot-budget study. The prior v2 profile remains available. The selected subset improves on our previous subset but does not establish superiority to standardized codes. See [v2.2 validation](docs/V22-VALIDATION.md) and [GA gates](docs/GA-CHECKLIST.md).

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf encode-v3 input.bin signal.iq
python -m georf decode-v3 signal.iq output.bin
python -m georf.tls_lab --iq --profile v3 --security category3
python scripts/validate_v22.py
```

Historical documentation follows.

---

# GeoRF-PQ 2.1.0-rc.1 — validation release

**Not production GA.** 39 local tests passed. New local hybrid mutual TLS checks (including a positive exchange through the simulated IQ modem), matched NR-order polar comparison (negative result), and pilot-based block channel estimation. See [validation report](docs/V21-VALIDATION.md), [GA gates](docs/GA-CHECKLIST.md), and `python scripts/validate.py`. Historical v2.0 results follow.

# GeoRF-PQ 2.0.0-rc.1 — offline research release candidate

**Not approved for GA.** New GF(5) constrained evaluation code, integrated byte modem, exact research soft decoder, delay-Doppler simulation, and laboratory PQC integration. [GA gates](docs/GA-CHECKLIST.md) are authoritative.

- [V2 construction and mathematical argument](docs/V2-CONSTRUCTION.md)
- [V2 installation, wire format and reproducibility guide](docs/V2-GUIDE.md)
- [V2 diagrams](docs/diagrams/v2.md)
- [Research manuscript addendum](docs/papers/V2-ADDENDUM.md)
- [Prior art and research papers](docs/REFERENCES.md)

32 local regression tests pass. The [15,5,6] GF(5) code is tested over all 3125 codewords and all 3003 maximal five-erasure patterns. The new modem uses 15 symbols per byte compared with 39 in the legacy profile. A 1 KiB frame has 61.2% fewer IQ samples, with both profiles passing 10/10 trials at the tested noise setting. No advantage over standardized FEC or production cryptographic assurance is established.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf.experiment2 --frames 1000
python -m georf.audit2
python -m georf secure-demo --profile v2
```

## Historical v1.1 documentation (retained for provenance)


Experimental algebraic-geometry channel codes and post-quantum authenticated communication over simulated complex baseband. This is a research release, not a production radio, certified cryptosystem, or claim of a novel code family outperforming modern standards.

## Install and run

Python 3.11+; tested with Python 3.13.5 and OpenSSL 3.5.5. The security demo requires the OpenSSL executable on PATH with ML-KEM-768 and ML-DSA-65 support. Run from the project root:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m georf secure-demo
python -m georf encode input.bin signal.iq
python -m georf decode signal.iq output.bin
```

IQ files are interleaved little-endian float32 I/Q (complex64), at four samples per symbol; no hardware tuning or physical transmission is performed. The reference modem uses one byte per 39-symbol codeword, RRC filtering, preamble timing, flat complex channel estimation and CRC framing. Only authenticated session records provide cryptographic integrity.

## Reproduce research

```sh
python -m georf.benchmark --frames 4000
python -m georf.modern
python -m georf.scale
python -m georf.chartdecode
python -m georf.certificate
python -m georf.affine
```

JSON reports in `research/` preserve measured results, confidence intervals where applicable, and generator matrices. `research/tests.txt` records the test execution. The old v0.1 scripts are retained in `research/` as historical reference. Benchmark results depend on library versions and machine; wall clock times are not portable.

## Iteration history (feature milestones within this release)

- 0.1: ternary code and PQC proof of concept (historical scripts).
- 0.2: explicit prime-field Veronese cone resolution, nested section codes, generator search and erasure recovery. Not a general resolution engine.
- 0.3: offline baseband processing and short custom FEC comparisons. Not optimized standardized LDPC/polar or full multipath synchronization.
- 0.4: laboratory mutually authenticated PQC handshake, fragmentation and ordered AEAD records, replay rejection and key confirmation. No standardized wire protocol, production identity provisioning or rekey lifecycle.
- 0.5: complex64 IQ import/export and simulated channel. Physical SDR integration not tested or implemented as a hardware driver.
- 0.6: exhaustive finite checks and candidate Lean proofs. Lean file not compiled.
- 1.0: integrated offline research reference, chart decoder, affine symmetry control, regression suite and documented limits. Version signifies this offline scope only, not completion of every original hardware/formal/production objective.

## Mathematical findings

3D nested code [39,6,18] over GF(3); 4D nested [120,8,48]. Random controls have distances 19 and 64 respectively. Each affine fiber has parity sum zero; all single-coordinate erasures have two-symbol local recovery. The chart decoder reduces complex products, but measured NumPy runtime is slower than dense ML. No demonstrated gain over optimized standardized codes.

The Fried–Goldman affine crystallographic classification inspires an independent signal-space experiment. `georf.affine` implements finite Weyl operators and checks group composition, unitary energy preservation and equivalent paired AWGN decoding. A fixed unitary transform does not improve optimal AWGN performance; future work must test a genuine delay–Doppler modem on realistic channels and compare against matched OFDM/OTFS baselines. The real classification theorem does not imply the finite representation or prove code optimality.

## Limits and next work

No physical SDR experiments; no production protocol or independent security audit; no compiled Lean proof; no full OTFS, realistic multipath equalization, standard long-block FEC comparison, or demonstrated energy/spectral advantage. The secure demo provisions ephemeral test identities locally and is not a deployable authentication system. No claim of post-quantum security from geometry, secrecy of waveform, or group theory. Use standardized reviewed security protocols for real deployment. All experiments are offline and should remain in authorized laboratory settings if hardware work is undertaken.

## References

- Resolution Lean project overview (claims pending independent validation): https://www.math.ias.edu/~bhatt/resolutions/overview.pdf
- Fried and Goldman, Three-Dimensional Affine Crystallographic Groups, Advances in Mathematics 47 (1983), 1–49: https://math.umd.edu/~wmg/ThreeDimAffCryst.pdf
- Delay–Doppler communications tutorial: https://arxiv.org/abs/2403.14192
- NIST FIPS 203 / 204: https://csrc.nist.gov/pubs/fips/203/final ; https://csrc.nist.gov/pubs/fips/204/final

## v1.1 explicit construction and research package

- [Mathematical specification and proofs](docs/CONSTRUCTION.md)
- [Working research paper](docs/papers/RHEC-PREPRINT.md)
- [Prior-art and novelty assessment](docs/PRIOR_ART.md) / [20 references](docs/REFERENCES.md)
- [Reproducibility guide](docs/REPRODUCIBILITY.md) / [research roadmap](docs/ROADMAP.md)
- [Architecture, resolution and recovery diagrams](docs/diagrams/architecture.md)

Run `python -m georf.rhec` to reproduce the explicit resolved-cone experiment. This is a matrix-product specialization, not a claim of a newly discovered general code class. The Weyl action is closed on its affine phase codebook, creating a synchronization ambiguity if unknown. RHEC is not integrated into the historical modem or secure demo; no new RF performance is claimed. See `research/rhec.json` for the results. Third-party papers are linked, not redistributed. No new repository license has been selected.
