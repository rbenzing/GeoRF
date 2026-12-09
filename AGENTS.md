# GeoRF-PQ: guide for agents and contributors

This file is the entry point for anyone, human or AI agent, who changes this repository. It is short on purpose. Follow the links for detail.

GeoRF-PQ is an offline research suite: algebraic-geometry codes, a simulated complex-baseband modem, and laboratory post-quantum transport. It is not a radio, not a certified cryptographic product, and makes no claim to beat standardized codes. Nothing in it transmits.

## Commands

| Task | Command |
|---|---|
| Set up | `python -m pip install -e ".[dev]"` (add `,geo` for the optional H3 test) |
| Check everything | `python scripts/check.py` (lint, format, tests; add `--build` for the wheel) |
| One test file | `python -m unittest discover -s tests -p "test_phy_modem.py" -v` |
| Fix formatting and lint | `python -m ruff format .` then `python -m ruff check --fix .` |
| List or run experiments | `python -m georf.experiments list` / `run NAME [--quick]` |
| Command-line tool | `python -m georf --help` |

The TLS, PKI and signing labs need OpenSSL 3.5 or later on `PATH`. Without it those tests skip and say so. On Windows, Git Bash usually provides it and PowerShell does not. Set `GEORF_REQUIRE_OPENSSL=1` to turn the skips into failures, as CI does.

## Repository map

| Path | Holds | Read first |
|---|---|---|
| `src/georf/coding/` | Field arithmetic, code families, byte codebooks, decoders, bounds, Reed–Solomon and LDPC outer codes, reference codes | [architecture overview](docs/architecture/OVERVIEW.md) |
| `src/georf/phy/` | Pulse, channel simulator, receiver, framing, wire profiles, IQ files | [wire profiles](docs/architecture/WIRE-PROFILES.md) |
| `src/georf/security/` | Laboratory session, OpenSSL labs, release signing, production gate | [security assurance](docs/assurance/SECURITY-ASSURANCE.md) |
| `src/georf/telemetry/` | Consent-based location context and record framing | module docstrings |
| `src/georf/experiments/` | Every reproducible experiment and the one Monte Carlo harness | [experiment rules](docs/development/EXPERIMENTS.md) |
| `tests/` | One file per area; flat `unittest` | [workflow](docs/development/WORKFLOW.md) |
| `research/archive/` | Historical evidence. Read-only | [research/README.md](research/README.md) |
| `research/results/` | Evidence produced by the current code | same |
| `docs/` | Architecture, decisions, theory, assurance, history | [docs/README.md](docs/README.md) |
| `lean/` | Lake project with fiber identities, compiled only in CI | [status](docs/assurance/STATUS.md) |

## Rules that do not bend

1. **Wire profiles are frozen.** The label tables, preambles, outer codes and frame formats of v1 to v6 are pinned by digests in `tests/test_coding_codebooks.py`, `tests/test_coding_nbldpc.py` and `tests/test_phy_modem.py`. A different table is a new profile with a new name, a new frame magic and an ADR. Never update a digest to make a test pass.
2. **Some code is part of the wire format.** The pivot order in `coding/field.py`, the seeded searches in `coding/veronese.py`, `coding/selection.py` and `coding/labeling.py`, the field tables in `coding/gf256.py` and the graph construction in `coding/nbldpc.py` determine those tables. Refactor them only with the digests green.
3. **Evidence is immutable.** Never edit or regenerate anything under `research/archive/`. New evidence comes only from `python -m georf.experiments run`, into `research/results/`. Quick runs write nothing.
4. **Claims need a reference.** A performance statement names its metric as the [glossary](docs/development/GLOSSARY.md) defines it, its operating point, a bound or limit for scale, and a baseline described exactly. A point with fewer than 100 error events is reported as inconclusive. See [experiment rules](docs/development/EXPERIMENTS.md).
5. **Standards are cited, not remembered.** Give the document, version, clause and retrieval date. Never transcribe a table from memory: check it against two independent sources and add a structural test, as `reference_codes.py` does.
6. **Security stays in the lab.** No new cryptographic primitives. `require_production()` keeps failing closed. No key or secret is written to disk by library code. The OpenSSL tool is invoked only through `security/openssl.py`. Never weaken a security test.
7. **Terminology is binding.** Labeling, not shaping. Constant-modulus, not constant-envelope. Es/N0, not "db". The glossary lists the rest.
8. **Offline only.** No code may drive radio hardware or open network services beyond the localhost labs.
9. **One source of truth.** Version: `src/georf/__init__.py`. Dependencies and tool settings: `pyproject.toml`. Open gates: `docs/assurance/STATUS.md`. Design decisions: `docs/architecture/decisions/`.
10. **No copyleft code.** The project is Apache-2.0. Never copy code from GPL or AGPL projects such as GNU Radio, srsRAN, Open5GS or Osmocom; it cannot be distributed under this licence. Checking a result against them is fine. New source files start with `SPDX-License-Identifier: Apache-2.0`.

## How to make a change

1. Read the code and its tests before editing. Read the ADR if one covers the area.
2. Make the smallest change that meets the need. Reuse what exists; this codebase has one Gaussian elimination, one Monte Carlo loop, one receiver and one OpenSSL runner, and should keep it that way.
3. Add or update tests for the behaviour you changed, including the failure path.
4. Run `python scripts/check.py` until it passes. Do not report a change as done before it does.
5. Update the documents that the change makes wrong. Add a `CHANGELOG.md` entry under "Unreleased".

The full checklist is in [docs/development/WORKFLOW.md](docs/development/WORKFLOW.md).

## Where things go

| You are adding | Put it in | Also required |
|---|---|---|
| A code family or codebook | `src/georf/coding/` | Exact parameters in a test; distance against the bounds in `coding/bounds.py`; a theory note |
| A wire profile | `phy/modem.py` | New magic, frozen digests, an ADR, a row in WIRE-PROFILES.md |
| A channel impairment | `phy/channel.py` | Units stated in samples and cycles per sample |
| An experiment | A function in `experiments/` registered in `experiments/__main__.py` | `quick` mode under a few seconds; the smoke test covers it automatically |
| A reference or baseline code | `coding/reference_codes.py` | Source, verification note and a structural test |
| A design decision | `docs/architecture/decisions/` | Next ADR number; link it from the index |
| A term | `docs/development/GLOSSARY.md` | Use it consistently in code and docs |

## Stop and ask the owner before

- committing, tagging, pushing or publishing anything;
- changing the licence, the copyright holder or the contribution terms;
- changing a frozen wire profile or deleting historical evidence;
- anything that would make the production gate pass;
- any work involving radio hardware or transmission.
