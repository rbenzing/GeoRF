> **Historical record, not maintained.** It describes the tree at commit `6e7f971`; commands, module
> paths and file locations have changed, and `research/…` is now `research/archive/…`. Known errors are
> corrected in the errata of [README.md](README.md). Current state: [../assurance/STATUS.md](../assurance/STATUS.md).

# 2.1.0-rc.1 validation report (2026-12-07)

## Release decision
Not production GA. The release is a local, offline research candidate. External hardware, independently reviewed mathematics/security, remote CI and license approval cannot be substituted with local tests. No license was chosen without the owner's authorization.

## Reproduction
From the root with Python 3.11+ and OpenSSL 3.5 with ML-DSA TLS support:

```sh
python -m pip install -r requirements.txt
python scripts/validate.py
python -m georf.tls_lab --iq
```

Actual execution: Python 3.13.5, OpenSSL 3.5.5. `research/tests-v21.txt` reports the complete suite. The three new JSON files include seeds, conditions, denominators and scope. The legacy experiments are retained as historical evidence.

## Independent-from-generator mathematical derivation (not independent human review)
For x in GF(5), t in {0,1,2}, f(x,t)=A(x)+tB(x), A=alpha+beta*x, B=gamma+delta*x+epsilon*x^2+alpha*x^3. If A is nonzero, it vanishes at no more than one x, so at least four fibers each contain at least two nonzero values: weight >=8. If A=0 then B has degree <=2; a nonzero B is nonzero at >=3 x, each contributing two nonzero values. Thus d>=6, and B=x(x-1), A=0 achieves six. The same argument establishes injectivity; dimension is five. The actual implementation generator uses a permutation of the coefficient order; the code space is unchanged, but the byte mapping depends on the actual order. The three fiber entries satisfy c0-2c1+c2=0 mod 5. This proof does not depend on the anonymous resolution project.

`lean/FiniteFiber.lean` is a new candidate core proof of modular fiber identities; not compiled locally. Lean was absent and GitHub DNS resolution failed. Hosted workflow is provided, not executed. No claim of machine-checked global distance or protocol proof.

## NR polar mother-code reference
3GPP TS 38.212 §5.3.1.2 reliability sequence and binary Kronecker transform; N=32, K=8, QPSK, exact ML. No CRC, rate matching, interleaving, standardized physical channel, or optimized SCL. The GF(5) modem uses its actual first-256 byte codewords plus one fixed unit-energy symbol. Both carry 8 bits in 16 complex symbol slots with total energy 16 and paired noise/fading, so Eb/N0=Es/N0+3.0103 dB. Under independent Rayleigh fading the channel is known to the receiver. 4,000 trials per channel/SNR/profile, 64,000 decoding decisions. Polar wins at all eight settings; this is evidence against a claimed general coding gain. At 0 dB AWGN: Geo 303/4000 (7.575%), polar 119/4000 (2.975%). Further rate and byte-mapping research should be preregistered on independent seeds. Not a full NR/LDPC/OTFS comparison.

References: [3GPP TS 38.212 V18.7.0](https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/18.07.00_60/ts_138212v180700p.pdf), [Komm reliability table](https://komm.dev/tables/polar-codes/).

## Pilot-based block channel estimation
Four repetitions of a known 15-symbol pilot, integer cyclic delay/Doppler grid of nine candidates, two known paths, orthogonal matching pursuit and least-squares complex gains. Decode a 15-symbol data block with estimated candidate metrics vs oracle. Assumes timing and grid known. 60 pilots per 15 data symbols (80% overhead); no sample-domain multipath, fractional offsets, tracking or full OTFS. At 6 dB both decoders made 1/1000 errors. At 0 dB estimated 122/1000 vs oracle 102/1000. Zero observed errors at higher SNR does not imply zero true error rate. No live RF operation.

## Standard transport validation
OpenSSL `s_server` and `s_client` on loopback only, explicit TLS 1.3, X25519MLKEM768, mldsa65, TLS_AES_256_GCM_SHA384. Separate ephemeral pinned leaf identities; hostname and client cert checks enforced. Positive HTTP exchange and four negative cases. A separate positive exchange passes the entire opaque TLS byte stream through a localhost bridge that encodes, adds simulated AWGN/phase/delay, decodes and checks every chunk. The recorded run carried 65,428 wire bytes through 131 IQ frames (4,074,103 generated samples). TCP provides reliable ordering; the bridge aborts on any decoding failure. Fixed noise seed is reused per chunk; this is a deterministic integration test, not a statistical channel experiment. Negative cases were tested on direct loopback TLS, not through IQ. No production PKI, loss recovery, key management or external audit. Existing custom handshake remains laboratory-only. [OpenSSL 3.5 group documentation](https://docs.openssl.org/3.5/man3/SSL_CTX_set1_curves/), [server docs](https://docs.openssl.org/3.5/man1/openssl-s_server/).

## Security changes
Session copy, deepcopy and pickle are rejected to reduce accidental nonce-state duplication. This is not a guarantee against deliberate state reconstruction, fork, restart or rollback; do not reuse keys/transcript with new state. Recovery rejects non-integer values before casting. Tests cover parser garbage, fragments, failed authentication without state advance, replay/reordering and noise-only samples. CRC is not authentication. No independent audit or cryptographic certification.

## External work handoff
- Physical RF: a qualified operator must test authorized cabled/shielded hardware, record device/firmware versions and calibrated results; no hardware available here.
- Independent reviews: obtain signed review reports with commit hash, issue disposition and rerun commands. No reviewer has been engaged.
- CI: push branch and run both workflows; confirm matrix logs and Lean axioms; audit workflow dependencies before public use.
- Standards: add validated LDPC and full polar/OTFS references with equal net payload, overhead, energy and complexity; record confidence intervals and independent test seeds.
- Owner: select license and approve release only after evidence closes the authoritative GA checklist.
