# ADR-0002: Wire profiles are frozen and versioned by name

Status: Accepted
Date: 2026-12-07

## Context

A recording made with a profile must decode with the same profile for as long as the project exists. The byte codebooks are not arbitrary tables in a file: v1 comes from a seeded search, v2 from a kernel basis, v3 from a greedy selection and v4 from a stored index list applied to the v2 parent. A refactor of the linear algebra or of a search loop could change a table without any test of behaviour noticing.

## Decision

- A profile is identified by its name. Its preamble, its 256-word label table and its frame format never change after release.
- SHA-256 digests of the label tables and of the preamble index sequences are asserted in the test suite. The v5 frame format is pinned by a digest of a known frame.
- A different table, preamble or frame layout is a new profile: a new name, a new frame magic, a new ADR and a new row in [WIRE-PROFILES.md](../WIRE-PROFILES.md).
- The receiver is not part of the profile. It may improve, provided every valid recording of the profile still decodes.
- Profiles are chosen explicitly. There is no negotiation and no fallback from one profile to another.

## Consequences

- The pivot order of `coding/field.rref` and the draw order of the seeded searches are part of the wire format and may only be refactored with the digests green.
- A failing digest test means the change is wrong. The digest is never updated to match.
- Old profiles stay in the codebase even when a better one exists.

## Alternatives considered

- **Store all tables as data files.** Rejected for now: the generating code is the documentation of where the table comes from, and the digests give the same protection.
- **Negotiate the profile in a header.** Rejected: an unauthenticated header that selects the decoder is a downgrade path.
