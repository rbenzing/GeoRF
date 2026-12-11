# ADR-0008: Profile v6: soft-decision LDPC outer code over GF(256); soft-decision tracking

Status: Accepted. The "Default" paragraph is replaced by [ADR-0009](0009-v6-default-profile.md): v6 is the default.
Date: 2026-12-09

## Context

Profile v5 works about 4 dB from the Shannon limit ([ADR-0003](0003-profile-v5-concatenated-code.md)). Its outer Reed–Solomon code is decoded from hard decisions, so everything the inner decoder knows about how sure it is gets thrown away. A frame-length code with soft iterative decoding was the first item of open work.

Three facts shaped the design.

- The inner codebook has 256 words, so one inner codeword is one element of GF(256), and the 256 likelihoods the inner decoder already computes are exactly the soft input a code over GF(256) needs. No bit-level demapping is involved and nothing is lost in between.
- `research/results/inner_capacity.json` measures what the inner codebook can carry: enough for an outer rate of 3/4 down to about −4.2 dB Es/N0. Below about −6 dB the preamble is no longer detected reliably, so much lower outer rates cannot be used with this preamble.
- A first full-modem measurement of the new code showed that frames failed through carrier cycle slips, not through the code. At these levels about one hard decision in five is wrong, and a loop that trusts each decision loses lock. With that repaired, the frames still lost were those whose preamble frequency estimate was two or three standard deviations off: the loop slipped while pulling the error in.

## Decision

Add profile v6. It keeps the v4 inner codebook and the v5 preamble.

- **Outer code.** A low-density parity-check code over GF(256), `coding/nbldpc.py`. The parity part is a staircase, so encoding is one linear pass. Every information byte is in three checks, placed by progressive edge growth. Long blocks have rate 3/4; a block never has fewer than 16 checks, so short blocks get a lower rate. The exact definition, including tie-breaking, is the code itself and is pinned by digests.
- **Decoding.** Sum-product on probability vectors over the 256 field elements, with the check nodes computed in the Walsh–Hadamard domain, for at most 40 iterations. A block that does not reach a codeword is reported as a failure.
- **Frame.** Magic `GR6\x01` and the length form a block of their own (8 bytes and 16 parity bytes), decoded and checked before the length is used. The payload and a CRC-32 follow in blocks of nearly equal size, none above 1028 bytes. Nothing in the frame is decided from hard decisions.
- **Likelihood scaling.** The amplitude and the noise variance that turn correlations into likelihoods are fitted to each block by expectation-maximization over the unknown codewords.
- **Tracking.** The carrier and timing loops are driven by all codewords weighted by their likelihood, for every profile. Tracking starts from five carrier-frequency hypotheses, spaced by the standard deviation of the preamble estimate, and keeps the one that the first 16 data blocks make most likely. Both changes amend the tracking paragraph of [ADR-0004](0004-one-tracking-receiver.md); the rest of that record stands.
- **Default.** v5 remains the default profile. v6 becomes the default only when its error floor has been measured; see "Consequences".

## Why three checks per information byte

Codes over large fields with two checks per symbol have the best thresholds, and that was the first design. It was rejected for its codewords of low weight. With two checks per symbol, the symbols are the edges of a graph on the checks, and any two cycles that share a path carry a codeword, whatever the coefficients: the subgraph has one more symbol than it has checks. At rate 3/4 a 260-byte block has 87 checks of degree 8. By the Moore bound a regular graph of that degree needs 114 vertices to reach girth 6, so short cycles, and with them such subgraphs of fewer than ten symbols, are to be expected.

A prototype run agreed: of 3,000 frames at −3 dB with ideal synchronization, five decoded to a wrong codeword at distance 4 from the right one. That run is not part of the recorded evidence. With three checks per byte the same test gave no wrong codeword at any of five levels, at a cost of about 0.2 dB in the waterfall.

## Consequences

- Measured results are in `research/results/ideal_sync_frame_error_rate.json` and `frame_error_rate.json` and are summarised in [WIRE-PROFILES.md](../WIRE-PROFILES.md).
- For a 1 KiB payload v6 holds 10 % frame errors at −3 dB Es/N0 through the full receiver, against 0 dB for v5: about 2.0 dB from the Shannon limit at its rate, against 4.2 dB. With ideal synchronization the waterfall is between −3.75 and −3.5 dB, about 0.6 dB from what the inner codebook allows.
- The rate is 0.400 bit per symbol for long frames, against 0.467 for v5. In Eb/N0 the gain over v5 is about 2.3 dB.
- The v1 working point improved by 1 dB with the tracking change. No other profile's working point moved.
- The error floor is not characterised. With ideal synchronization no 256-byte frame failed in 3,000 at −3 dB or at −2.5 dB, which bounds the frame error rate there to about one in a thousand and says nothing below that. The recorded runs do not separate frames that did not converge from frames that converged to a wrong codeword. A wrong codeword that also passed the CRC-32 would be an undetected error. Reed–Solomon in v5 has a guaranteed correction radius; this code has none.
- Decoding a block costs about 0.1 s per iteration for a 1 KiB payload in NumPy. Easy frames need none.
- The tracking changes apply to v1 to v5 as well. Their transmitted waveforms are unchanged; their results were regenerated.
- The loops now compute 256 weights per codeword. The weights use a noise estimate from the acquisition statistic, which is coarse.
- There is still no interleaver, no equalizer and no cycle-slip detection.
- `coding/rs.py` and `coding/nbldpc.py` share one field implementation, `coding/gf256.py`.

## Alternatives considered

- **Two checks per byte.** Better threshold, unacceptable low-weight codewords at this rate. See above.
- **A binary LDPC code on bit likelihoods.** Marginalizing 256 codeword likelihoods to 8 bit likelihoods loses information unless the demapper is iterated with the decoder. The symbol-level code avoids the question.
- **An LDPC code over GF(5) directly on the 5-PSK symbols, with no inner code.** Not limited by the inner codebook and probably the better code. It removes the reliable block decisions the tracking loops rely on, so it needs pilot-aided synchronization. A larger step, left as future work.
- **Soft-decision Reed–Solomon decoding (erasures, Chase).** A fraction of a decibel for similar effort.
- **Keeping hard-decision tracking and adding cycle-slip detection.** Treats the symptom. Weighting by likelihood removes most slips at their source.
- **Making v6 the default now.** Deferred until the error floor is known.

## Follow-up measurements, 2026-12-10

The two unknowns listed under "Consequences" were measured after this record was accepted. The record itself is unchanged.

- **Error floor.** `research/results/error_floor.json`: 132,000 frames above the waterfall with ideal synchronization. One block did not converge, at −3 dB. No decoder settled on a wrong codeword and no wrong payload was accepted. The rate of wrong codewords is below 1.2×10⁻⁴ per 256-byte frame at each level tested, with 95 % confidence. The frame-error experiments now record how each frame failed.
- **Tracking at the working point.** `research/results/impairments.json`: at −2 dB, v6 decoded 40 of 40 frames of 1 KiB under every impairment tested except a carrier offset of 3×10⁻³ cycles per sample (36 of 40) and a clock offset of 300 ppm (39 of 40).
- **Error floor through the full receiver.** `research/results/receiver_error_floor.json`: 132,000 frames in white noise from one to six decibels above the working point, each with a new carrier phase and timing offset. Four blocks did not converge, all at −2 dB. No preamble was missed, no decoder settled on a wrong codeword and no wrong payload was accepted. Synchronization adds no floor above the bound already stated.
- **Block fading with one gain per frame.** Same file: 162,000 frames at mean levels from 0 to 20 dB. The frame error rate is the outage probability at a threshold of about −3.5 dB, between the outage at the Shannon limit and the outage at −3 dB at every level. In five frames of 150,000 the header's decoder settled on a wrong codeword; the header checks rejected all five.
- **Far below the working point.** `research/results/weak_signal.json`: 200,000 frames of 16 bytes from −7 to −3 dB. At −5 dB and below about two frames in 10,000 end with a short block on a wrong codeword, 26 in all; the frame magic or the CRC-32 rejected every one. At −4 dB and above there were none. The short blocks, 24 and 36 bytes with 16 checks, are where this code gives wrong codewords, and only when the signal is too weak to decode.
- **Block fading with one gain per inner codeword.** `research/results/codeword_fading.json`, ideal synchronization and a known gain: the inner codebook supports rate 3/4 down to about −0.8 dB mean Es/N0, 3.7 dB above the ergodic limit, and the outer code works from about 1 dB. In 162,000 blocks above that no decoder settled on a wrong codeword.
- **Minimum distance.** `research/results/low_weight_codewords.json`, an exact search over codewords with at most two nonzero information bytes: the 260-byte code has one codeword of weight 5 and the 1028-byte code two. Three checks per byte removed the weight-4 codewords of the two-check design, as "Why three checks per information byte" says; they did not remove every light codeword. The header code has codewords of weight 7. Other coefficients could remove the weight-5 family, which would be a new profile.
- **Default profile.** The condition set here for making v6 the default, a measured error floor, is met to the extent a bound of 10⁻⁴ meets it. The owner made v6 the default on 2026-12-10; see [ADR-0009](0009-v6-default-profile.md).

