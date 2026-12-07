# ADR-0003: Profile v5: outer Reed–Solomon code, protected header, PN preamble

Status: Accepted
Date: 2026-12-07

## Context

Profiles v1 to v4 map each payload byte to its own short codeword. A frame is then a string of independent 8-bit blocks and is lost when any one of them is wrong: for a 1 KiB payload the frame error rate is about 1 − (1 − p)^1036 for byte error rate p. The audit measured the v4 working point for 1 KiB at about 4 dB Es/N0, some 7.5 dB from the Shannon limit at that rate (finding A1). The same audit found that the header was no better protected than the payload and was acted on before any check (A9), and that the pseudo-random preamble had a −14 dB autocorrelation sidelobe (A9).

## Decision

Add profile v5. It keeps the v4 inner codebook and changes everything around it.

- **Outer code.** Payload and CRC-32 are split into blocks of 223 bytes, each encoded with Reed–Solomon RS(255, 223) over GF(256), which corrects 16 byte errors per block. The last block is shortened. The inner code is unchanged, so an inner decision error is exactly one outer symbol error. This is the classical concatenated construction.
- **Header.** Magic `GR5\x01` and the 4-byte length form their own shortened RS(40, 8) codeword. It tolerates 16 wrong bytes in 40 and is decoded and checked before the length is used.
- **Preamble.** A 127-chip maximal-length sequence sent as BPSK, at the phase with the lowest aperiodic autocorrelation sidelobe, 8/127 or −24 dB.
- v5 is the default profile.

## Consequences

- Measured results are in `research/results/frame_error_rate.json` and summarised in [WIRE-PROFILES.md](../WIRE-PROFILES.md).
- The rate falls by the factor 223/255, to 0.467 bit per symbol.
- A gap of several dB to the Shannon limit remains. Hard-decision Reed–Solomon over a short inner code is not a capacity-approaching scheme. Closing the rest needs a frame-length code with soft iterative decoding, which is open work.
- There is no interleaver. Errors are independent per byte in white noise; a bursty channel would need one.

## Alternatives considered

- **A frame-length LDPC code over the PSK alphabet.** The right long-term answer and the larger step. Deferred: it needs a decoder, a standard to follow and its own validation.
- **A stronger Reed–Solomon code, such as RS(255, 191).** Similar gap to capacity at lower rate; no clear gain.
- **A Zadoff–Chu preamble.** Ideal periodic autocorrelation, but a chirp couples frequency offset into a timing shift. With an unknown carrier offset a PN sequence is the safer choice.
