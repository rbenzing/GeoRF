# ADR-0004: One tracking receiver with a false-alarm-derived threshold

Status: Accepted. The tracking paragraph is amended by [ADR-0008](0008-profile-v6-soft-decision-outer-code.md): the loops are driven by likelihood-weighted codewords, not by the decision alone.
Date: 2026-12-07

## Context

The receivers up to 3.2.0rc1 correlated the whole preamble coherently, compared the normalized result with a fixed constant (0.60 or 0.65), took one complex gain from the preamble and held it for the frame. Two audit findings followed.

- **A4.** The normalized statistic is about g/(1 + g) for Es/N0 = g, so a fixed threshold is an SNR floor: −2.5 dB and −1.4 dB. Frames below it were rejected whatever the code could do.
- **A6.** With no frequency, phase or timing tracking, a 1 KiB frame failed at a carrier offset of 5×10⁻⁶ cycles per sample and at a clock offset of 50 ppm.

There were also two copies of the synchronizer.

## Decision

One receiver, `phy/receiver.py`, serves every profile.

- **Detection.** The preamble is correlated in four segments whose energies are added without phase. A carrier offset then costs only the coherence within one segment.
- **Threshold.** With noise only, the statistic is the fraction of a random vector's energy in a four-dimensional subspace, which follows a Beta(4, N − 4) law. The threshold is the point of that law with tail probability 10⁻⁹ per timing hypothesis, about 10⁻³ per maximum-size capture. `detection_threshold` and `sync_floor_db` compute it.
- **Carrier.** The offset is estimated by maximum likelihood on the de-modulated preamble, searched over the range in which detection still works, and the gain is taken after removing it.
- **Tracking.** After each inner codeword is decided, a second-order loop updates phase and frequency from the decision, and a first-order loop updates timing with a Mueller–Müller detector. Samples are taken by four-point Lagrange interpolation.

## Consequences

- Sync floors: about −4.4 dB for the 96-symbol preambles and −5.8 dB for v5.
- Measured tolerance on a 1 KiB frame at 23 dB: carrier offset to 3×10⁻³ cycles per sample and clock offset to 300 ppm. See `research/results/impairments.json`.
- Segment-wise detection is about a decibel less sensitive than fully coherent detection would be with no offset. That is the price of offset tolerance.
- Decoding is sequential per codeword and slower than the old batched path: about 60 ms for a 1 KiB frame.
- There is still no equalizer and no cycle-slip detection.

## Alternatives considered

- **Keep the legacy receiver for v1 to v4 and track only in v5.** Rejected: two receivers to maintain, and the old profiles would keep their defects.
- **Early-late or derivative timing detector.** Rejected: larger self-noise for a band-limited pulse than Mueller–Müller with decisions.
