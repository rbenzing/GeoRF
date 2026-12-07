> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# v2.2 research validation — release candidate, not GA

## Signal-space selection (v3 profile)

The v2 byte profile uses the first 256 words of the 3125-word GF(5) [15,5,6] parent. This lexicographic prefix leaves much of the parent unused and has uneven symbol distributions. The v3 experimental profile chooses 256 distinct parent words by greedy farthest-point sampling, starting with index zero. At every step choose the word maximizing its minimum squared signal distance from the selected set; ties choose the lowest parent index. In implementation use integer chord weights [0,1381966,3618034,3618034,1381966] (one million times the approximate squared 5-PSK chord lengths) for deterministic selection. This is a heuristic, not a proof of optimality or a new coding theorem.

The map is injective; all codewords inherit the parent fiber equation c0+c2=2c1 mod 5. The selected byte codebook need not be linear. Its measured minimum squared Euclidean distance is 15, unchanged from the v2 subset; the number of unordered pairs at this minimum decreases from 5000 to 22. Mean squared distance increases from 23.960 to 29.978. A fixed random subset has mean 30.009 and 442 minimum-distance pairs. The polar control has minimum 16 and 1536 minimum pairs. Pair counts alone do not predict performance.

## Reproducible comparisons

`research/selection-v22.json`: seed 2202, 3000 frames per SNR/channel/configuration, 4 configurations, 4 SNRs, 2 channels, 96000 decoder decisions. Equal 8-bit payload and 16 unit-energy slots (geometry has one constant padding symbol), exact ML, common messages and noise within each trial. Rayleigh fading assumes ideal knowledge and independent coefficients per slot. Random subset seed 701 is fixed. This is a short NR-order mother-code reference, not a complete NR system. No tuning on these simulated noise samples is needed for the deterministic selection. No physical or deployment performance is implied.

| Es/N0 | Channel | v2 errors | v3 errors | random subset errors | polar errors |
|---|---|---:|---:|---:|---:|
| -4 | AWGN |1595|1047|1123|1061|
| -2 | AWGN |787|403|366|392|
| 0 | AWGN |232|61|85|76|
| 2 | AWGN |22|1|3|11|
| -4 | Rayleigh |1812|1287|1358|1273|
| -2 | Rayleigh |1178|626|684|615|
| 0 | Rayleigh |580|193|230|213|
| 2 | Rayleigh |232|50|67|44|

Results show improved error rates over the original subset at all sampled settings, but mixed results against polar and random controls. The small number of errors at high SNR and multiple comparisons preclude broad superiority claims. Paired discordant counts are retained for independent analysis. These results are symbol-level, not net throughput or end-to-end modem BLER.

## Pilot-budget experiment

`research/pilot-budget-v22.json`: seed 223; 250 independent stationary groups per SNR, four 15-symbol data blocks per group; two paths on a known cyclic integer grid; common observations across 1/2/4 pilot counts and oracle. One pilot per group costs 20% of modeled data-plus-pilot symbols, two cost 33.3%, four cost 50%. At 0 dB, errors / 1000 data blocks were 191, 97, 45, versus 31 oracle. At 6 and 12 dB all observed errors were zero. These are clustered observations; no independent-block confidence bound is asserted. Previous v2.1 four-pilot-per-single-block overhead was 80%; amortization presumes the channel stays constant. Excludes framing, guard, synchronization, and training overhead elsewhere. No integration into sample-domain multipath modem is claimed.

## Transport and compatibility

v3 uses distinct frame magic `GR3\x01` and an opt-in CLI; v2 remains unchanged. CRC is accidental-corruption detection, not authentication. Local OpenSSL 3.5.5 hybrid TLS with mutual ML-DSA-65 authentication passed through the v3 simulated IQ profile (131 frames, 65430 wire bytes, 4074223 IQ samples); negative tests reject untrusted/missing credentials, wrong hostname and classical-only group. No production trust provisioning, radio hardware, remote peers, or independent security certification. See RFC 9954 and RFC 10024 for hybrid TLS context and OpenSSL 3.5 SSL_CONF_cmd for implementation details. A successful local connection does not establish full standards compliance.

## Reproduce

```
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate_v22.py
python -m georf encode-v3 input.bin signal.iq
python -m georf decode-v3 signal.iq output.bin
python -m georf.tls_lab --iq --profile v3
```

OpenSSL 3.5+ with ML-DSA and ML-KEM support required for PQC tests. The file interface is offline only. Physical SDR testing, hosted platform matrix, full LDPC/OTFS benchmarks, Lean compilation, mathematical novelty review, production security review and licensing remain open. See GA-CHECKLIST.md. No GA approval.
