# Architecture decision records

A decision record states one decision, why it was made and what follows from it. Records are numbered and never deleted. A decision is changed by a new record that supersedes the old one.

| No. | Decision | Status |
|---|---|---|
| [0001](0001-package-layout.md) | Source layout and package boundaries | Accepted |
| [0002](0002-frozen-wire-profiles.md) | Wire profiles are frozen and versioned by name | Accepted |
| [0003](0003-profile-v5-concatenated-code.md) | Profile v5: outer Reed–Solomon code, protected header, PN preamble | Accepted |
| [0004](0004-one-tracking-receiver.md) | One tracking receiver with a false-alarm-derived threshold | Accepted; tracking amended by 0008 |
| [0005](0005-evidence-handling.md) | Evidence is immutable; results are regenerated; 100 error events | Accepted |
| [0006](0006-cryptographic-module-boundaries.md) | In-process session, OpenSSL tool for labs, consistent test policy | Accepted |
| [0007](0007-licence.md) | Licence: Apache-2.0 | Accepted, owner to confirm copyright holder |
| [0008](0008-profile-v6-soft-decision-outer-code.md) | Profile v6: soft-decision LDPC outer code over GF(256); soft-decision tracking | Accepted; default amended by 0009 |
| [0009](0009-v6-default-profile.md) | Profile v6 is the default | Accepted |

## Writing a new record

Copy the shape below into `NNNN-short-title.md`, add a row above, and link the record from the code or document it governs.

```markdown
# ADR-NNNN: Title

Status: Proposed | Accepted | Superseded by ADR-MMMM
Date: YYYY-MM-DD

## Context
What forced a decision. Facts and measurements, with links.

## Decision
What was decided, in the present tense.

## Consequences
What becomes easier, what becomes harder, and what must now stay true.

## Alternatives considered
Each with the reason it was not chosen.
```
