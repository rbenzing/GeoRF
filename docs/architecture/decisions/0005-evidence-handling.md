# ADR-0005: Evidence is immutable; results are regenerated; 100 error events

Status: Accepted
Date: 2026-12-07

## Context

Result files sat beside the scripts that wrote them, and re-running a validation script overwrote the recorded evidence. Five separate Monte Carlo loops used fixed frame counts, so high-SNR points rested on a handful of errors (audit finding C1), and no result carried a capacity or finite-blocklength reference (C2).

## Decision

- `research/archive/` holds every result file produced up to 3.2.0rc1, exactly as recorded at commit `6e7f971`. It is read-only. Nothing in the repository writes there.
- `research/results/` holds results produced by the current code. Files are written only by `python -m georf.experiments run NAME` and carry the versions of the package, Python, NumPy and SciPy that produced them.
- Quick runs (`--quick`) are smoke tests and write nothing.
- One harness, `experiments/harness.py`, runs each operating point until every codebook has 100 error events or a block budget is exhausted. Points that stop early are marked `"conclusive": false`.
- Symbol-level results carry the finite-blocklength normal approximation; frame-level results carry the Shannon limit at the profile's rate.
- Fading results state the model: independent per symbol with known gains (an upper bound on the benefit of diversity) or one gain per codeword (the realistic model for short blocks).

## Consequences

- The archive can only be reproduced by checking out the commit that produced it. Its numbers are not expected to match `research/results/` sample for sample, because the random streams differ.
- Documents quote numbers from `research/results/` and name the file.
- A result without enough error events may be reported, but never as a comparison that one side won.

## Alternatives considered

- **Regenerate the archive with the new code.** Rejected: it would replace a record with a different one.
- **A fixed, larger frame count.** Rejected: it wastes time at low SNR and is still too small at high SNR.
