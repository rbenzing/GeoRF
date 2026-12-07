# ADR-0001: Source layout and package boundaries

Status: Accepted
Date: 2026-12-07

## Context

Up to 3.2.0rc1 the package was 37 flat modules named after the release that added them (`phy`, `phy2`, `phy3`, `phy4`, `experiment2`, `audit2`). The same logic existed in several places: two Gaussian eliminations, three Weyl operators, three factorized decoders, five Monte Carlo loops, two preamble synchronizers and three OpenSSL runners. Dependencies and the version were each stated twice. The audit recorded this as finding E1.

## Decision

- Use a `src/` layout with one package, `georf`, and five subpackages: `coding`, `phy`, `security`, `telemetry`, `experiments`.
- Imports follow one direction: `coding` → `phy` → `security`; `experiments` may import anything; nothing imports `experiments`.
- Each shared concern has exactly one implementation, listed in the [overview](../OVERVIEW.md).
- Modules are named for what they do, not for the release that introduced them.
- `pyproject.toml` is the only place for dependencies and tool settings. The version lives in `src/georf/__init__.py` and is read from there by the build.
- Tests are flat `unittest` modules, one per area, run with `python -m unittest discover -s tests`.

## Consequences

- Import paths changed. This is a breaking change and the version moved to 4.0.0.
- The old command-line subcommands `encode-v2` and the like are replaced by `--profile`.
- The frozen profile tables had to survive the move unchanged. They do: the encoder output of v1 to v4 is bit-identical to 3.2.0rc1 and digest tests pin the tables.
- The package must be installed (`pip install -e .`) before tests can import it.

## Alternatives considered

- **Keep the flat layout and only deduplicate.** Rejected: the release-named modules would keep inviting copy-and-adapt changes.
- **Several distributions.** Rejected: one small research package does not need separate release cycles.
