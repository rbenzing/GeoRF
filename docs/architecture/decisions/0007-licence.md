# ADR-0007: Licence: Apache-2.0

Status: Accepted on the owner's instruction of 2026-12-07; copyright holder still to be confirmed by the owner
Date: 2026-12-07

This record explains a choice. It is not legal advice.

## Context

Until now the repository had no licence, which blocked any public release. The owner asked for an open-source licence that protects the project and suits an open alternative for radio communication. Two aims pull in different directions: keeping the work from being taken private, and making it easy for others to adopt.

A first draft of this record proposed AGPL-3.0-or-later, which favours the first aim. The owner chose Apache-2.0, which favours the second, before anything was committed or published. No revision of the project has been distributed under any other licence.

## Decision

The project is licensed under the Apache License, Version 2.0 (`Apache-2.0`).

- `LICENSE` holds the unmodified licence text from apache.org.
- `NOTICE` holds the attribution that redistributors must keep.
- `pyproject.toml` declares the SPDX expression and ships both files in the wheel. Every source file starts with an `SPDX-License-Identifier` line.
- The copyright holder is written as "The GeoRF-PQ Authors" until the owner names the legal holder.
- Contributions are accepted under the same licence, as its section 5 provides, with a Developer Certificate of Origin sign-off. See `CONTRIBUTING.md`.

## Why this licence

- **Adoption.** A communication format is an alternative only if many independent parties implement and ship it. Apache-2.0 lets companies, hardware vendors and other open-source projects use the code, including in closed products.
- **Patents.** Section 3 gives every user a patent licence from each contributor for that contributor's contributions, and ends that patent licence for anyone who brings a patent suit over the work. Wireless is a heavily patented field.
- **Attribution.** Redistributors must keep the licence, the copyright notices and the `NOTICE` file, and must mark the files they changed (section 4).
- **Name.** Section 6 grants no right to the project's names or marks.
- **Compatibility.** Apache-2.0 code may be combined into GPLv3 and AGPLv3 works, so the copyleft radio projects can use it. The reverse does not hold.

## Consequences

- Anyone may build a closed product from this code and need not publish their changes. The licence protects attribution, the patent position and the name. It does not keep derivatives open.
- Code under the GPL or AGPL cannot be copied into this repository. That covers GNU Radio, srsRAN, Open5GS and Osmocom. Checking a result against them is fine; `coding/reference_codes.py` does so for a table that 3GPP publishes.
- Dependencies are compatible: NumPy and SciPy (BSD), `cryptography` (Apache-2.0 or BSD), h3 (Apache-2.0).
- A published version stays available under Apache-2.0. A stricter licence could apply only to later versions.
- A licence on code does not stop others implementing the wire formats independently. That is intended: the formats are documented so that they can be.

## Alternatives considered

| Licence | Why not chosen |
|---|---|
| AGPL-3.0-or-later | Keeps derivatives open, including software used over a network; srsRAN, Open5GS and Osmocom use it. Organisations that forbid AGPL software would not adopt the code, and the owner put adoption first |
| GPL-3.0-or-later | The same trade as AGPL without the network clause |
| MPL-2.0 | File-level copyleft: changes to existing files stay open. A middle path; the owner preferred permissive terms |
| MIT, BSD | Permissive, but with no patent grant and no patent-suit termination |

## Owner actions

- Confirm who holds the copyright. Work done in the course of employment often belongs to the employer.
- Decide whether contributions need a contributor agreement in addition to the sign-off.
- Before the first public release, check any export or notification duties that apply to publishing software that uses cryptography.

To change the licence: replace `LICENSE` and `NOTICE`, change the `license` line in `pyproject.toml`, replace the SPDX lines, and supersede this record. After publication a change applies only to new versions.
