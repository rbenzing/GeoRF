# Research evidence

Two directories with different rules. The reasoning is in [ADR-0005](../docs/architecture/decisions/0005-evidence-handling.md); the rules for producing and quoting evidence are in [docs/development/EXPERIMENTS.md](../docs/development/EXPERIMENTS.md).

## `results/`: produced by the current code

One JSON file per experiment, written only by

```sh
python -m georf.experiments run NAME     # or: run all
```

Each file records the experiment name, the versions of the package, Python, NumPy and SciPy, and the result. Points with fewer than 100 error events carry `"conclusive": false`. Regenerate a file with the command above; never edit one by hand.

| File | Shows |
|---|---|
| `frame_error_rate.json` | Frame error rate against Es/N0 for every wire profile, with the Shannon limit and sync floor |
| `reference_comparison.json` | Eight bits in 16 slots: the byte codebooks against the NR (32, 8) code, a searched [32, 8, 12] code and a polar code; three fading models; normal approximation |
| `impairments.json` | Receiver tolerance to carrier offset, clock offset, timing offset, echoes, multipath and block fading |
| `bounds_table.json` | Minimum distance of each code against random codes, the Griesmer bound and the locality bound |
| `v1_codes.json`, `v1_controls.json`, `glued_controls.json` | Block error rates of the ternary and GF(5) codes and their controls |
| `certificate.json`, `scaling.json`, `rhec.json`, `rate_study.json`, `label_design.json` | Exact algebraic checks; the labeling search reproduces the frozen v4 profile |
| `factorized_timing.json` | Factorized against dense decoding: agreement, operation counts, timing |
| `weyl_control.json`, `shift_acquisition.json`, `block_channel.json`, `pilot_budget.json` | The finite cyclic delay-Doppler toy model. Not physical; see `src/georf/phy/delay_doppler.py` |
| `waveform_audit.json`, `fir_identification.json` | Waveform lengths and a sanity decode per profile; aligned FIR identification |

## `archive/`: recorded up to 3.2.0rc1

**Read-only.** Nothing in the repository writes here. The files are the evidence cited by the reports in [docs/history/](../docs/history/README.md) and are kept byte for byte.

- They were produced by the code at commit `6e7f971`. To reproduce one, check out that commit and follow the report that cites it.
- They are not expected to match `results/` sample for sample: the random streams differ.
- Several rest on too few error events or on a weak baseline. Read them with the errata in [docs/history/README.md](../docs/history/README.md).
- `archive/legacy/` holds the two proof-of-concept scripts of release 0.1. They are not part of the package and are not maintained.

| Files | Produced for |
|---|---|
| `benchmark.json`, `modern.json`, `scaling.json`, `chart_decoder.json`, `certificate.json`, `affine.json`, `rhec.json`, `results.json`, `pq_results.json`, `secure.json`, `environment-v1.1.json` | Releases 0.1 to 1.1 |
| `v2-experiment.json`, `v2-audit.json`, `secure-v2.json`, `cli-v2.txt` | Release 2.0 |
| `polar-v21.json`, `block-channel-v21.json`, `tls-v21.json` | Release 2.1 |
| `selection-v22.json`, `pilot-budget-v22.json`, `tls-v22.json` | Release 2.2 |
| `design-v23.json`, `shaping-v23.json`, `tls-v23.json` | Release 2.3. "Shaping" in the file name means labeling and codeword selection |
| `v31-experiments.json`, `tls-category5-v31.json`, `tls-category5-iq-v31.json`, `tls-cnsa2-v31.json`, `signature-cnsa2-v31.json` | Release 3.1 |
| `assurance-v32.json`, `pki-v32.json` | Release 3.2 |
| `tests*.txt`, `build*.txt`, `wheel*.txt` | Test and build logs of each release |

## What does not belong here

IQ captures (`*.iq`, `*.sigmf-data`) are large and reproducible and are ignored by git. Keys, certificates and anything secret never belong in the repository.
