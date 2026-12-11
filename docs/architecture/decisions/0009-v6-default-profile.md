# ADR-0009: Profile v6 is the default

Status: Accepted on the owner's instruction of 2026-12-10
Date: 2026-12-10

## Context

[ADR-0008](0008-profile-v6-soft-decision-outer-code.md) added profile v6 and kept v5 as the default until the error floor of v6 had been measured. That has now been done, to the extent the evidence below allows.

- `research/results/error_floor.json`: 132,000 v6 frames above the waterfall with ideal synchronization. One block did not converge. No decoder settled on a wrong codeword and no wrong payload was accepted. The rate of wrong codewords is below 1.2×10⁻⁴ per 256-byte frame at each level tested, with 95 % confidence.
- `research/results/frame_error_rate.json`: through the full receiver v6 holds 10 % frame errors at −3 dB Es/N0 for a 1 KiB payload, against 0 dB for v5, and every v6 frame that failed was reported as a failure.
- `research/results/impairments.json`: one decibel above its working point v6 loses a few frames in forty at the largest carrier and clock offsets tested and none otherwise. At 23 dB its tolerance is that of v5.

## Decision

`DEFAULT_PROFILE` is `v6`. It is what `phy.encode`, `phy.decode`, the command line, the session's simulated link and the TLS bridge use when no profile is named. This replaces the "Default" paragraph of ADR-0008; the rest of that record stands.

Nothing else changes. v5 and the older profiles remain available by name, their formats are frozen, and a recording still has to be decoded with the profile it was made with.

## Consequences

- A frame made without naming a profile is a v6 frame from now on. Recordings made earlier with the default are v5 frames and must be decoded with `--profile v5`. A SigMF recording carries its profile name and `georf decode` refuses a mismatch; a raw file carries nothing.
- The default works about 3 dB lower in Es/N0 and carries 0.400 bit per symbol in place of 0.467.
- Decoding the default is slower when the signal is weak: up to about 0.1 s per iteration for a 1 KiB block. At high Es/N0 no iteration is needed.
- The default no longer has a guaranteed correction radius. v5 corrects any 16 byte errors per block; v6 has no such guarantee, and its error floor is bounded by measurement only, in white noise with ideal synchronization.

## Alternatives considered

- **Wait for the error floor through the full receiver and in fading.** Those remain open work. They bear on how far the default can be trusted on a bad channel, not on which profile is the better default in the conditions measured so far.
- **Keep v5 as the default and recommend v6 in the documentation.** Most users take the default; the better profile should be the one they get.

## Follow-up measurements, 2026-12-10

The open work named above was done after this record was accepted. The record itself is unchanged.

- Through the full receiver in white noise, 132,000 frames above the working point gave no wrong codeword and no wrong payload (`research/results/receiver_error_floor.json`). The bound on the floor is the one stated under "Context".
- With one fade per frame v6 loses the frames in outage and no others. In five frames of 150,000 the header decoded to a wrong codeword and the header checks rejected it.
- Far below the working point about two short frames in 10,000 end on a wrong codeword, each rejected by the frame magic or the CRC-32 (`research/results/weak_signal.json`).
- The payload codes have codewords of weight 5 (`research/results/low_weight_codewords.json`), so the absence of a guaranteed correction radius noted under "Consequences" is now a measured fact about the distance and not only a caution.

None of this changes the decision. Details are in [WIRE-PROFILES.md](../WIRE-PROFILES.md) and in the follow-up section of ADR-0008.
