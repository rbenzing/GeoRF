# Experiments, evidence and claims

These rules exist because the 2026-12 audit found comparisons resting on a handful of errors, a baseline that was not what its name said, and results with no absolute reference. See [the audit](../assurance/AUDIT-2026-12.md) and [ADR-0005](../architecture/decisions/0005-evidence-handling.md).

## Running

```sh
python -m georf.experiments list
python -m georf.experiments run reference_comparison frame_error_rate
python -m georf.experiments run all --quick     # smoke test, writes nothing
```

A full run writes `research/results/<name>.json`, wrapped with the versions of the package, Python, NumPy and SciPy. Set `OPENBLAS_NUM_THREADS=1` for comparable timing numbers.

## Where evidence lives

| Location | Contents | Rule |
|---|---|---|
| `research/archive/` | Everything recorded up to 3.2.0rc1 | Read-only. Never edit, move or regenerate |
| `research/results/` | Output of the current code | Written only by the experiment runner |

Documents quote numbers from `research/results/` and name the file.

## Adding an experiment

1. Write a function `name(quick: bool = False) -> dict` in the module of `src/georf/experiments/` that fits, with a one-line docstring saying what it measures.
2. Register it in `EXPERIMENTS` in `experiments/__main__.py`. The smoke test then runs it automatically.
3. Make `quick` finish in a few seconds.
4. Use `harness.block_error_rates` for symbol-level error rates, `harness.error_count` for frame error rates and `harness.outcome_counts` when a fixed, large number of frames must be shared among processes. Do not write another Monte Carlo loop.
5. Use fixed seeds. Return a `scope` string that says what the result does not show.
6. Use `harness.require` for self-checks, not `assert`.

## Rules for a performance claim

Every statement that something performs at some level, or better than something else, must satisfy all of these.

1. **Name the metric.** Block (codeword) error rate and frame error rate are different things. A per-codeword result says nothing about frames: a frame of N independent codewords fails with probability 1 − (1 − p)^N.
2. **State the operating point.** Es/N0 as defined in the [glossary](GLOSSARY.md), and Eb/N0 where rates differ. State the payload, the number of channel uses and the energy per block.
3. **Collect 100 error events.** The harness runs each point until every codebook has 100 errors or the budget ends. A point marked `"conclusive": false` may be reported with its interval, but never as one side beating the other.
4. **Show an absolute reference.** The Shannon limit at the same rate for frame results; the finite-blocklength normal approximation for short blocks; the Griesmer and locality bounds for minimum distance. `coding/bounds.py` has all of them.
5. **Describe the baseline exactly.** A baseline called by a standard's name must be a configuration of that standard, with the clause cited. Otherwise the name must say what it is not, as `polar_nr_order_not_nr` does. Say how strong the baseline is: its minimum distance, and what the best known code achieves.
6. **State the channel model and what the receiver knows.** Independent fading per symbol with known gains is the best case for diversity, not a realistic model for a short block. Block fading is. The cyclic delay-Doppler model is not physical; see `phy/delay_doppler.py`.
7. **Report gains in decibels** at a stated error rate. A percentage change in distance is not a link gain.
8. **Keep the pairs.** Codebooks at a point share messages, noise and fading. Report discordant pairs when comparing two of them, and say that p-values are unadjusted when many are computed.
9. **Report what went against you.** Negative and mixed results stay in.

## Rules for a claim about a code

- Report n, k, q and the exact minimum distance, with how it was obtained: enumeration, proof, or bound and witness.
- Compare the distance with the Griesmer bound, with the locality bound when the code has locality, and with a search over random codes of the same parameters.
- Say what locality is for in the system, or do not present it as an advantage. It is a storage metric: it lowers repair cost for erasures and costs distance.
- State known equivalences. The RHEC family is a matrix-product code.

## Rules for a claim about a standard

- Cite the document, version, clause and retrieval date.
- If a configuration is outside the standard, say so in the name.
- Tables copied from a standard are checked against two independent sources and guarded by a structural test.
- Revisions of Internet-Drafts change. Record the revision and the date it was read.
