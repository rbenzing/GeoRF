> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# V2 reproduction and integration guide

Python 3.11+ with NumPy/SciPy/cryptography; tested on Linux Python 3.13.5 and OpenSSL 3.5.5. Install `python -m pip install -r requirements.txt` then run commands from repository root. OpenSSL 3.5+ executable is needed for security integration tests. Set `OPENBLAS_NUM_THREADS=1` for comparable short-block timing on Unix (PowerShell `$env:OPENBLAS_NUM_THREADS='1'`).

```sh
python -m unittest discover -s tests -v
python -m georf.experiment2 --frames 1000
python -m georf.audit2
python -m georf secure-demo --profile v2
python -m georf encode-v2 input.bin output.iq
python -m georf decode-v2 output.iq decoded.bin
```

Use `encode`/`decode` for legacy profile, and `secure-demo --profile v1` for legacy security demo. V2 raw byte frames use magic GR2 followed by version byte 1, 4-byte big-endian length, payload and CRC32 of header+payload. Each byte maps to the codeword with the corresponding lexicographic message index (0–255) in the kernel basis of `GluedCode`. Frame preamble is separate from legacy; both profiles use 4 samples/symbol RRC, β=0.35, 8-symbol span. IQ is little-endian complex64. Maximum payload 16384 bytes, one frame per file; no physical radio or automatic profile negotiation. CRC is not authentication. Use the authenticated demo only for lab experiments.

Benchmark uses same full codebook size, 5-PSK, channel noise realization and average received energy across controls; both multipath paths are fixed and receiver knows them. The pilot experiment is separate. For comparison at a fixed transmitted energy, pilot/framing overhead, channel estimation and implementation complexity must be included; current results are not a link budget. A 0/1000 error observation is not zero true BLER. Historical benchmark and preprint files are retained with their original scope. V2 result files supersede earlier claims only for their own specific configurations.

## New research data
- `research/v2-experiment.json`: puncturing grid, matched code distances, BLER and confidence intervals, pilot recovery and exact decoder decision agreement.
- `research/v2-audit.json`: rank certificate, waveform sample counts and 60 modem trials at a specified sample noise setting.
- `research/secure-v2.json`: actual new-profile handshake and AEAD test.
- `research/tests-v2.txt`: local regression log.

See [GA gates](GA-CHECKLIST.md) before any deployment. There is no production support promise or independent security certification.
