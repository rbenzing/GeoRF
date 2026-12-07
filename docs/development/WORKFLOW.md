# Development workflow

This applies to every change, whether a person or an AI agent makes it. [AGENTS.md](../../AGENTS.md) has the short version and the rules that never bend.

## Before you change anything

1. Run `python scripts/check.py`. Start from green; if it is red, that is the first thing to report.
2. Read the module and its test file. Read the decision record if one covers the area ([index](../architecture/decisions/README.md)).
3. State the change in one or two sentences: what behaviour changes, and how you will know it worked. If you cannot, the task is not yet understood.

## While you change it

- Make the smallest change that meets the need. Do not add options, abstractions or dependencies that nothing uses yet.
- Reuse the single implementations listed in the [architecture overview](../architecture/OVERVIEW.md). If you find yourself copying a loop, stop and extend the shared one.
- Keep one statement per line and let `ruff format` decide the layout.
- Write the test with the change. Cover the failure path: malformed input, truncated captures, wrong profile, tampered data.
- Validate inputs at the public boundary and raise `ValueError` with a short reason. Do not catch exceptions to hide a failure.

## Tests

- One flat `unittest` file per area in `tests/`. Add to the existing file for the area.
- A test asserts behaviour that matters: an exact parameter, a round trip, a rejection. Avoid tests that only check that code runs.
- Statistical tests use fixed seeds and operating points with wide margins, so they do not flicker.
- Never change a test to match broken behaviour. Never update a frozen digest.
- Tests that need the OpenSSL tool use the `requires_openssl_pqc` decorator in `tests/test_security_labs.py`. A skipped test is not a pass; say so when you report.

## Definition of done

A change is done when all of these are true.

- [ ] `python scripts/check.py` passes: lint, format and tests.
- [ ] New behaviour has a test, and the test fails without the change.
- [ ] No frozen digest changed.
- [ ] Nothing under `research/archive/` changed.
- [ ] Every document the change makes wrong is fixed. Check the README, [WIRE-PROFILES.md](../architecture/WIRE-PROFILES.md), [STATUS.md](../assurance/STATUS.md) and module docstrings.
- [ ] Terms match the [glossary](GLOSSARY.md).
- [ ] `CHANGELOG.md` has an entry under "Unreleased".
- [ ] Any new performance statement meets the [experiment rules](EXPERIMENTS.md).
- [ ] A decision that others will need to understand later has a [decision record](../architecture/decisions/README.md).

## Reporting

Say plainly what changed, what was verified and how, and what was not verified. Report skipped tests, steps you could not run, and results that were worse than expected. A negative result is a result; record it.

## Reviewing a change

Check, in this order: does it do what it says; is the test meaningful; did a frozen table, the archive or a security test change; is there duplicated logic; are the claims supported; are the documents still true.

## Working with AI agents

- Give an agent a bounded task with a stated check, not an open goal.
- The agent must run the checks itself and quote the outcome. "It should work" is not an outcome.
- Facts from standards or papers must be fetched and cited, with the retrieval date. If two independent sources cannot be found, the fact is marked unconfirmed.
- An agent does not commit, tag, push, publish or change the licence without the owner's instruction. The full stop list is in [AGENTS.md](../../AGENTS.md).
- Decisions that outlive a session go in the repository (a decision record, the glossary, the status page), not only in a conversation.
