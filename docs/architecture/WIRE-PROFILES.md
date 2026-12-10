# Wire profiles

A wire profile fixes everything a transmitter and a receiver must agree on. Profiles are selected by name and are never negotiated. Once released, a profile never changes; see [ADR-0002](decisions/0002-frozen-wire-profiles.md). The code is `src/georf/phy/modem.py` and `src/georf/phy/framing.py`.

All of this is complex baseband in simulation. There is no carrier frequency, power level or spectral mask, and nothing here has been transmitted.

## Common to every profile

| Item | Value |
|---|---|
| Sample format | Complex float32, little-endian (`cf32_le`), one frame per capture |
| Samples per symbol | 4 |
| Pulse | Root-raised-cosine, roll-off 0.35, span 8 symbols, unit energy |
| Occupied bandwidth | 1.35 times the symbol rate |
| Frame | Preamble, then one inner codeword per byte of the framed payload |
| Inner decoding | Exhaustive maximum likelihood over 256 codewords; v6 passes on the likelihood of all 256 |
| Largest payload | 16,384 bytes |
| Integrity | CRC-32 (IEEE 802.3). It detects accidental corruption only and is not authentication |

The symbols are constant-modulus PSK. The filtered waveform is not constant-envelope: its peak-to-average power ratio is about 3.4 dB.

## The profiles

| Profile | Preamble | Alphabet | Symbols per byte | Byte codebook | Frame format | Bits per symbol |
|---|---|---|---:|---|---|---:|
| v1 | 96 pseudo-random 3-PSK symbols | 3-PSK | 39 | First 256 words of the [39, 6, 18] ternary code | Length, payload, CRC | 0.205 |
| v2 | 96 pseudo-random 3-PSK symbols | 5-PSK | 15 | First 256 words of the [15, 5, 6] code over GF(5) | Magic `GR2\x01`, length, payload, CRC | 0.533 |
| v3 | As v2 | 5-PSK | 15 | 256 words chosen by farthest-point selection | Magic `GR3\x01`, otherwise as v2 | 0.533 |
| v4 | As v2 | 5-PSK | 15 | 256 selected words with per-coordinate labeling | Magic `GR4\x01`, otherwise as v2 | 0.533 |
| v5 | 127-chip PN sequence, BPSK | 5-PSK | 15 | The v4 codebook | Reed–Solomon protected header and payload, magic `GR5\x01` | 0.467 |
| v6 | As v5 | 5-PSK | 15 | The v4 codebook | LDPC-protected header and payload over GF(256), magic `GR6\x01` | 0.400 |

v6 is the default ([ADR-0009](decisions/0009-v6-default-profile.md)). Until 2026-12-10 the default was v5, so a recording made with the default before then is a v5 frame. v1 to v4 are kept so that existing recordings decode; their transmitted waveform is bit-identical to release 3.2.0rc1.

## Frame formats

**v1 to v4.** The bytes sent are

```
[magic, 0 or 4 bytes] [length, 4 bytes big-endian] [payload] [CRC-32 over all of the preceding, 4 bytes]
```

The header has no protection of its own and the length is used before the CRC can be checked.

**v5.** The bytes sent are

```
[header codeword: RS(40, 8) over magic and length] [payload codewords: RS(255, 223), last one shortened]
```

- The header is decoded and its magic checked before the length is used. It tolerates 16 wrong bytes in 40.
- The payload and a CRC-32 over magic, length and payload are split into 223-byte blocks. Each block gets 32 parity bytes and tolerates 16 wrong bytes.
- The Reed–Solomon code is over GF(256) with field polynomial 0x11D and generator roots α⁰ to α³¹.
- There is no interleaver.

**v6.** The bytes sent are

```
[header block: 8 bytes of magic and length, 16 parity bytes] [payload blocks: k bytes, then max(16, ⌈k/3⌉) parity bytes]
```

- Every block is a codeword of the LDPC code over GF(256) in `coding/nbldpc.py`, which is the normative definition. [The theory note](../theory/OUTER-CODE.md) describes it: staircase parity, each information byte in three checks placed by progressive edge growth, field polynomial 0x11D.
- The header is decoded and its magic checked before the length is used.
- The payload and a CRC-32 over magic, length and payload are split into ⌈(length + 4)/1028⌉ blocks of nearly equal size, the larger ones first. A 1 KiB payload is one block of 1028 bytes with 343 parity bytes.
- Every block is decoded from the likelihood of each of the 256 values of each byte. A block whose decoder does not reach a codeword in 40 iterations fails the frame.
- There is no interleaver.

## Receiver

One receiver serves every profile ([ADR-0004](decisions/0004-one-tracking-receiver.md)): matched filter; segmented preamble correlation with a threshold set for a false-alarm probability of 10⁻⁹ per timing hypothesis; maximum-likelihood carrier-offset estimate; then tracking of phase, frequency and timing, one inner codeword at a time, driven by all codewords weighted by their likelihood and started from the best of five carrier-frequency hypotheses ([ADR-0008](decisions/0008-profile-v6-soft-decision-outer-code.md)). For v6 the amplitude and noise variance that scale the likelihoods are fitted to each outer block. There is no equalizer.

| Property | 96-symbol preambles (v1 to v4) | v5 and v6 |
|---|---:|---:|
| Detection threshold on the normalized statistic | 0.268 | 0.209 |
| Sync floor, Es/N0 | −4.4 dB | −5.8 dB |
| Preamble autocorrelation peak sidelobe | about −14 dB | −24.0 dB |

## Measured behaviour

From `research/results/frame_error_rate.json` and `research/results/impairments.json`. White noise, integer delay, constant phase, one frame per capture. The operating point is the lowest Es/N0 on a 1 dB grid with at most 10 % frame errors, so it is good to about a decibel. The Shannon limit is for an unconstrained input at the profile's rate.

| Profile | Payload | Operating point, Es/N0 | Shannon limit, Es/N0 | Gap |
|---|---:|---:|---:|---:|
| v1 | 256 B | −2 dB | −8.2 dB | 6.2 dB |
| v2 | 256 B | 4 dB | −3.5 dB | 7.5 dB |
| v3 | 256 B | 3 dB | −3.5 dB | 6.5 dB |
| v4 | 256 B | 3 dB | −3.5 dB | 6.5 dB |
| v4 | 1024 B | 4 dB | −3.5 dB | 7.5 dB |
| v5 | 256 B | 0 dB | −4.2 dB | 4.2 dB |
| v5 | 1024 B | 0 dB | −4.2 dB | 4.2 dB |
| v6 | 256 B | −3 dB | −5.0 dB | 2.0 dB |
| v6 | 1024 B | −3 dB | −5.0 dB | 2.0 dB |

- Without an outer code the working point moves up as the frame gets longer, because more codewords must all be right. With the outer code it does not.
- For a 1 KiB payload v5 works about 4 dB lower in Es/N0 than v4, or about 3.4 dB in Eb/N0 after its lower rate is counted.
- For a 1 KiB payload v6 works about 3 dB lower in Es/N0 than v5, or about 2.3 dB in Eb/N0 after its lower rate is counted. At −3 dB it lost 5 of 200 frames of 1 KiB and 2 of 400 frames of 256 bytes; at −4 dB it lost all of them, and at −2 dB none.
- About 2 dB separates v6 from the Shannon limit. For scale, DVB-S2 specifies QPSK rate 1/4 at −2.35 dB and rate 1/3 at −1.24 dB with long LDPC frames (ETSI EN 302 307-1, Table 13; quoted, not re-simulated).
- The v1 working point moved from −1 dB to −2 dB when the tracking loops were changed to soft decisions. No other profile's working point moved.

Where the remaining 2 dB goes, from `research/results/inner_capacity.json` and `research/results/ideal_sync_frame_error_rate.json`:

| Level, Es/N0 | What it is |
|---:|---|
| −5.0 dB | Shannon limit for 0.400 bit per symbol |
| −4.2 dB | The most the 256-word inner codebook allows at outer rate 3/4 |
| between −3.75 and −3.5 dB | v6 with ideal synchronization: 61 % frame errors at −3.75 dB, 0.5 % at −3.5 dB, 1 KiB payload (three errors in 600 frames; inconclusive) |
| −3 dB | v6 through the full receiver, on a 1 dB grid |
| between −1 and −0.5 dB | v5 with ideal synchronization: 62 % frame errors at −1 dB, 2 % at −0.5 dB, 1 KiB payload |
| 0 dB | v5 through the full receiver, on a 1 dB grid |

- With ideal synchronization the soft-decision code gains about 2.8 dB in Es/N0 over hard-decision Reed–Solomon on the same inner codebook, and sits about 0.6 dB from what that codebook allows.
- The 1 dB grid of the full-receiver sweep is too coarse to say what synchronization costs v6. It is less than a decibel.
Above the waterfall, with ideal synchronization, from `research/results/error_floor.json`:

| Payload | Es/N0 | Frames | Did not converge | Wrong codeword | Wrong payload accepted |
|---:|---:|---:|---:|---:|---:|
| 256 B | −3 dB | 30,000 | 1 | 0 | 0 |
| 256 B | −2.5, −2 and −1 dB | 30,000 each | 0 | 0 | 0 |
| 1024 B | −3.25 and −2.5 dB | 6,000 each | 0 | 0 | 0 |

- No error floor is visible. A count of zero is a bound, not a measurement: at each 256-byte point the rate of wrong codewords is below 1.2×10⁻⁴ per frame with 95 % confidence, and at each 1 KiB point below 6.1×10⁻⁴.
- A wrong codeword is caught by the header checks or the CRC-32. Only a frame that passed both with the wrong payload would be an undetected error, and none occurred.
- These figures are for white noise and ideal synchronization. The floor through the full receiver, and in fading, has not been measured. In the full-receiver sweep above, every v6 frame that failed was a block that did not converge or a preamble that was not found; none was a wrong codeword.

Tolerance of the receiver, v5 and v6 alike, 1 KiB frame at 23 dB, five noise seeds each. The multipath and fading rows are for v5 with a 256-byte payload:

| Impairment | Decodes | Fails |
|---|---|---|
| Carrier offset | to 3×10⁻³ cycles per sample | at 5×10⁻³ |
| Clock offset | to 300 ppm | at 1000 ppm |
| Fractional timing offset | ¼, ½ and ¾ sample | |
| Echo at one symbol delay | to −3 dB | |
| Static multipath, synthetic exponential profile, 20 dB | 40 of 40 at a scale of ¼ and ½ symbol | 5 of 40 at a scale of one symbol |
| Flat block Rayleigh fading | FER 8 % at 10 dB mean, 2 % at 15 dB, 0.5 % at 20 dB | |

The same impairments one decibel above the working point, 1 KiB frame, 40 noise seeds each, frames decoded:

| Impairment | v5 at 1 dB | v6 at −2 dB |
|---|---:|---:|
| None | 40 | 40 |
| Carrier offset 10⁻⁴, 10⁻³ and 2×10⁻³ cycles per sample | 40 each | 40 each |
| Carrier offset 3×10⁻³ cycles per sample | 40 | 36 |
| Clock offset 20 and 100 ppm | 40 each | 40 each |
| Clock offset 300 ppm | 40 | 39 |
| Fractional timing offset ¼, ½ and ¾ sample | 40 each | 40 each |
| Echo at one symbol delay, −10 dB and −6 dB | 40 each | 40 each |

At its working point v6 keeps the tolerance measured at 23 dB except at the largest carrier and clock offsets, where a few frames in forty are lost. Forty frames resolve a loss rate of a few per cent and no better.

To convert: a frequency of f cycles per sample is 4·f times the symbol rate. At 1 MBd, 3×10⁻³ cycles per sample is 12 kHz. Block fading is limited by outage, whatever the code.

## Files

`georf encode` writes a SigMF recording: `<name>.sigmf-data` with the samples and `<name>.sigmf-meta` with the datatype, a SHA-512 of the data, and the profile name under `georf:profile`. The metadata is a label. It is not authenticated and the decoder still checks the frame itself. `--raw` reads and writes bare complex64 files for older captures.

## Frozen values

The label tables, the preamble sequences of v1 to v4, the v5 and v6 frame layouts and three codes of the v6 family are pinned by SHA-256 digests in `tests/test_coding_codebooks.py`, `tests/test_coding_nbldpc.py` and `tests/test_phy_modem.py`. Those tests are the normative record of the tables.

## Adding a profile

1. Write a decision record.
2. Add the profile to `phy/modem.py` with a new magic.
3. Pin its tables and frame layout with digests.
4. Add it to the tables above with measured results from `frame_error_rate`.
5. Never reuse a magic or a name.
