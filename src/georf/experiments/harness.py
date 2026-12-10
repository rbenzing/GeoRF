# SPDX-License-Identifier: Apache-2.0
"""The Monte Carlo loops: symbol-level block error rates and frame error counts.

All codebooks at an operating point see the same messages, noise and fading, so
comparisons are paired. A point runs until it has `min_errors` error events or
its budget is spent; points that stop early are flagged so that they are never
read as conclusive.
"""

import os
import platform
from collections import Counter
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

import numpy as np
import scipy
from scipy.stats import binomtest

from .. import __version__
from ..coding.decoders import ml_decode

CHANNELS = ("awgn", "rayleigh_iid", "rayleigh_block")
MIN_ERRORS = 100
# Worker processes get one numerical thread each; otherwise they fight over the cores.
_THREAD_SETTINGS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")


def ci95(errors: int, trials: int) -> list[float]:
    """Exact (Clopper-Pearson) 95 % confidence interval for an error rate."""
    interval = binomtest(errors, trials).proportion_ci(confidence_level=0.95, method="exact")
    return [float(interval.low), float(interval.high)]


def environment() -> dict:
    return {
        "georf": __version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
    }


def require(condition: bool, message: str) -> None:
    """Experiment self-check that survives `python -O`."""
    if not condition:
        raise AssertionError(message)


def error_count(trial: Callable[[int], bool], *, max_trials: int, min_errors: int = MIN_ERRORS) -> dict:
    """Run `trial(index)`, true for an error, until `min_errors` errors or `max_trials` trials."""
    errors = trials = 0
    while trials < max_trials and errors < min_errors:
        errors += bool(trial(trials))
        trials += 1
    return {
        "trials": trials,
        "errors": errors,
        "rate": errors / trials,
        "ci95": ci95(errors, trials),
        "conclusive": errors >= min_errors,
    }


def _chunk_outcomes(trial, seed, count: int) -> Counter:
    rng = np.random.default_rng(seed)
    return Counter(trial(rng) for _ in range(count))


def outcome_counts(trial, trials: int, *, seed, chunk: int = 200, workers: int | None = None) -> dict:
    """Count the outcomes of `trial(rng)`, each a short string, over `trials` independent runs.

    For points far below the reach of `error_count`: a fixed, large number of
    trials shared among worker processes. The trials are cut into chunks with
    their own random streams, so the counts depend on `seed` and `chunk` and
    not on the number of workers. `workers=0` runs everything in this process.
    `trial` must be picklable: a module-level function or a `functools.partial`
    of one.
    """
    sizes = [chunk] * (trials // chunk) + [trials % chunk] * bool(trials % chunk)
    seeds = np.random.SeedSequence(seed).spawn(len(sizes))
    if workers == 0:
        parts = [_chunk_outcomes(trial, s, n) for s, n in zip(seeds, sizes, strict=True)]
    else:
        saved = {name: os.environ.get(name) for name in _THREAD_SETTINGS}
        os.environ.update(dict.fromkeys(_THREAD_SETTINGS, "1"))
        try:
            with ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2) - 2)) as pool:
                parts = list(pool.map(_chunk_outcomes, repeat(trial), seeds, sizes))
        finally:
            for name, value in saved.items():
                if value is None:
                    del os.environ[name]
                else:
                    os.environ[name] = value
    total = Counter()
    for part in parts:
        total.update(part)
    return dict(sorted(total.items()))


def fading(channel: str, shape: tuple[int, int], rng) -> np.ndarray | None:
    """Known channel gains for one batch.

    rayleigh_iid draws a gain per symbol and the receiver knows each one: the
    best case for diversity, equal to infinite interleaving with perfect
    estimation. rayleigh_block draws one gain per codeword, which is the
    realistic model for blocks far shorter than the coherence time.
    """
    if channel == "awgn":
        return None
    if channel == "rayleigh_iid":
        return (rng.normal(size=shape) + 1j * rng.normal(size=shape)) / np.sqrt(2)
    if channel == "rayleigh_block":
        return (rng.normal(size=(shape[0], 1)) + 1j * rng.normal(size=(shape[0], 1))) / np.sqrt(2)
    raise ValueError(f"unknown channel {channel!r}")


def block_error_rates(
    books: Mapping[str, np.ndarray],
    es_n0_db: float,
    *,
    rng,
    channel: str = "awgn",
    min_errors: int = MIN_ERRORS,
    max_blocks: int = 200_000,
    batch: int = 2000,
    reference: str | None = None,
) -> dict:
    """Exact-ML block error rate of each codebook at one operating point.

    Codebooks must share their size and length. With `reference` set, the
    discordant pair counts against that codebook are returned for paired tests.
    """
    sizes = {b.shape for b in books.values()}
    if len(sizes) != 1:
        raise ValueError("codebooks must share size and length")
    size, width = next(iter(sizes))
    errors = dict.fromkeys(books, 0)
    discordant = {name: [0, 0] for name in books if reference and name != reference}
    sigma = np.sqrt(10 ** (-es_n0_db / 10) / 2)
    blocks = 0
    while blocks < max_blocks and min(errors.values()) < min_errors:
        n = min(batch, max_blocks - blocks)
        ids = rng.integers(size, size=n)
        noise = sigma * (rng.normal(size=(n, width)) + 1j * rng.normal(size=(n, width)))
        gains = fading(channel, (n, width), rng)
        wrong = {}
        for name, book in books.items():
            sent = book[ids]
            received = sent + noise if gains is None else gains * sent + noise
            wrong[name] = ml_decode(received, book, gains) != ids
            errors[name] += int(wrong[name].sum())
        for name, pair in discordant.items():
            pair[0] += int((wrong[reference] & ~wrong[name]).sum())
            pair[1] += int((wrong[name] & ~wrong[reference]).sum())
        blocks += n
    point = {
        "es_n0_db": es_n0_db,
        "channel": channel,
        "blocks": blocks,
        "codes": {
            name: {
                "errors": e,
                "bler": e / blocks,
                "ci95": ci95(e, blocks),
                "conclusive": e >= min_errors,
            }
            for name, e in errors.items()
        },
    }
    if reference:
        point["reference"] = reference
        point["discordant_reference_only_vs_other_only"] = discordant
    return point
