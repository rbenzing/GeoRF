# Contributing

Start with [AGENTS.md](AGENTS.md). It applies to everyone and lists the rules that do not bend. The full process and the definition of done are in [docs/development/WORKFLOW.md](docs/development/WORKFLOW.md).

## In short

1. Install with `python -m pip install -e ".[dev]"`.
2. Make a focused change with a test.
3. Run `python scripts/check.py` until it passes.
4. Update the documents your change affects and add a line to `CHANGELOG.md` under "Unreleased".

## What we ask of a contribution

- **Code families.** State the field, the coordinate order, the generator rank and the minimum distance with its proof or bound. Compare the distance with the Griesmer bound, the locality bound where it applies, and random codes.
- **Performance results.** Follow [docs/development/EXPERIMENTS.md](docs/development/EXPERIMENTS.md): a named metric, 100 error events, an absolute reference and an exactly described baseline. Keep results that went against you.
- **Standards.** Cite the document, version, clause and the date you read it. Do not copy a table from memory.
- **Security.** Use reviewed, standard primitives. Do not treat an obscure waveform as secrecy. Do not weaken a test, and do not try to open the production gate.
- **Terminology.** Use the [glossary](docs/development/GLOSSARY.md).
- **Third-party material.** Do not add papers or other files that the project has no right to redistribute. Do not copy code from projects under the GPL or AGPL, such as GNU Radio, srsRAN, Open5GS and Osmocom: it cannot be distributed under this project's licence. Checking a result against them is fine.

## Licence of contributions

The project is licensed under the Apache License, Version 2.0. By contributing you agree that your contribution is licensed under the same terms, including the patent grant in section 3 of the licence.

Sign off each commit to certify the [Developer Certificate of Origin](https://developercertificate.org/): that you wrote the change or have the right to submit it.

```
git commit -s
```

New source files start with:

```python
# SPDX-License-Identifier: Apache-2.0
```

The owner has not yet decided whether a contributor agreement is needed in addition to the sign-off. See [the licence decision](docs/architecture/decisions/0007-licence.md).
