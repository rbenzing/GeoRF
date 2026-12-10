# SPDX-License-Identifier: Apache-2.0
"""The inner codebook as a channel, and the frame-level codes with ideal synchronization.

Symbol-level simulation in white noise. The receiver here is given the timing,
the carrier, the gain and the noise variance. `modem.frame_error_rate` runs the
same frames through the real receiver, which has to estimate all four; the
difference between the two is what synchronization costs.
"""

from functools import partial

import numpy as np

from .. import phy
from ..coding import bounds
from .harness import MIN_ERRORS, ci95, error_count, outcome_counts
from .modem import bits_per_symbol

ES_N0_SWEEPS = {
    "v5": (-1.5, -1.0, -0.5, 0.0, 0.5),
    "v6": (-4.0, -3.75, -3.5, -3.25, -3.0, -2.5),
}
# Levels above the v6 waterfall, by payload size, at which the error floor is looked for.
FLOOR_SWEEPS = {256: (-3.0, -2.5, -2.0, -1.0), 1024: (-3.25, -2.5)}
# Ways a v6 frame fails after its decoder has settled on a codeword that was not sent.
WRONG_CODEWORD = ("CRC failed", "profile mismatch", "invalid length")


def _observe(book: np.ndarray, ids: np.ndarray, es_n0_db: float, rng) -> np.ndarray:
    """Exact log-likelihood of every codeword for each transmitted one."""
    n0 = 10 ** (-es_n0_db / 10)
    sent = book[ids]
    noise = np.sqrt(n0 / 2) * (rng.normal(size=sent.shape) + 1j * rng.normal(size=sent.shape))
    energy = np.sum(np.abs(book) ** 2, axis=1)
    return (2 * ((sent + noise) @ book.conj().T).real - energy) / n0


def inner_capacity(quick: bool = False) -> dict:
    """Information the 256-word inner codebook can carry per symbol, against Es/N0.

    This is the mutual information between a uniformly chosen codeword and its
    noisy observation. It bounds what any outer code can deliver over this
    inner code with soft decisions, and it is below the unconstrained Shannon
    capacity because the input is restricted to 256 fixed words of 15 symbols.
    """
    rng = np.random.default_rng(2601)
    book = np.asarray(phy.profile("v6").book)
    width = book.shape[1]
    blocks = 2000 if quick else 100_000
    rows = []
    for db in (-6, -4, -2) if quick else range(-8, 5):
        loss = []
        wrong = 0
        for _ in range(0, blocks, 2000):
            ids = rng.integers(0, len(book), 2000)
            scores = _observe(book, ids, db, rng)
            top = scores.max(axis=1)
            total = top + np.log(np.exp(scores - top[:, None]).sum(axis=1))
            loss.append((total - scores[np.arange(len(ids)), ids]) / np.log(2))
            wrong += int((scores.argmax(axis=1) != ids).sum())
        loss = np.concatenate(loss)
        bits = 8 - float(loss.mean())
        rows.append(
            {
                "es_n0_db": db,
                "bits_per_symbol": bits / width,
                "standard_error": float(loss.std(ddof=1) / np.sqrt(len(loss)) / width),
                "unconstrained_bits_per_symbol": float(np.log2(1 + 10 ** (db / 10))),
                "largest_outer_rate": bits / 8,
                "byte_error_rate": wrong / len(loss),
            }
        )
    return {
        "codebook": "v4 labels on 5-PSK, 256 words of 15 symbols",
        "blocks_per_point": blocks,
        "rows": rows,
        "scope": "white noise, known gain and noise variance; Monte Carlo estimate of mutual information",
    }


def frame_outcome(name: str, size: int, es_n0_db: float, rng) -> str:
    """Send one frame with a new random payload: "ok", "wrong payload" or the decoder's complaint."""
    data = rng.integers(0, 256, size, dtype=np.uint8).tobytes()
    profile = phy.profile(name)
    ids = np.frombuffer(profile.framing.build(data), dtype=np.uint8)
    scores = _observe(np.asarray(profile.book), ids, es_n0_db, rng)
    cursor = [0]

    def take(count: int) -> np.ndarray:
        cursor[0] += count
        return scores[cursor[0] - count : cursor[0]]

    def read(count: int) -> bytes:
        return take(count).argmax(axis=1).astype(np.uint8).tobytes()

    try:
        return "ok" if profile.framing.parse(read, take) == data else "wrong payload"
    except ValueError as error:
        return str(error)


def ideal_sync_frame_error_rate(quick: bool = False) -> dict:
    """Frame error rate of v5 and v6 when synchronization and channel knowledge are perfect.

    Both profiles use the same inner codebook, so this compares the outer codes
    alone: hard-decision Reed-Solomon against the soft-decision LDPC code. The
    normal approximation is for an unconstrained input with the same number of
    channel uses and payload bits; it is a benchmark, not a bound.
    """
    rng = np.random.default_rng(6060)
    sizes = (256,) if quick else (256, 1024)
    max_trials = {256: 6, 1024: 6} if quick else {256: 3000, 1024: 600}
    min_errors = 3 if quick else MIN_ERRORS
    profiles = {}
    for name, sweep in ES_N0_SWEEPS.items():
        rate = bits_per_symbol(name)
        entry = {
            "bits_per_symbol": rate,
            "shannon_es_n0_db": bounds.shannon_es_n0_db(rate),
            "sweeps": {},
        }
        for size in sizes:
            profile = phy.profile(name)
            symbols = len(profile.framing.build(bytes(size))) * profile.width
            points = []
            for db in sweep[::3] if quick else sweep:

                def trial(_index: int, size=size, db=db, name=name) -> bool:
                    return frame_outcome(name, size, db, rng) != "ok"

                count = error_count(trial, max_trials=max_trials[size], min_errors=min_errors)
                points.append(
                    {
                        "es_n0_db": db,
                        "frames": count["trials"],
                        "frame_errors": count["errors"],
                        "fer": count["rate"],
                        "ci95": count["ci95"],
                        "conclusive": count["conclusive"],
                        "normal_approximation_fer": bounds.normal_approximation_bler(symbols, 8 * size, db),
                    }
                )
            entry["sweeps"][str(size)] = {"frame_symbols": symbols, "points": points}
        profiles[name] = entry
    return {
        "payload_bytes": list(sizes),
        "profiles": profiles,
        "scope": "white noise; ideal timing, carrier, gain and noise variance; new random payload per frame",
    }


def error_floor(quick: bool = False) -> dict:
    """How often v6 fails above its waterfall with ideal synchronization, and in which way.

    A frame can fail because a block's decoder did not converge, which is
    detected, or because it converged to a codeword that was not sent. The
    second kind is caught only by the header checks and the CRC-32; a frame
    that passes them with the wrong payload is an undetected error. A count of
    zero bounds a rate and does not measure it: the intervals say how far.
    """
    frames = {256: 4} if quick else {256: 30_000, 1024: 6_000}
    sweeps = {}
    for size, count in frames.items():
        points = []
        for db in FLOOR_SWEEPS[size][:1] if quick else FLOOR_SWEEPS[size]:
            outcomes = outcome_counts(
                partial(frame_outcome, "v6", size, db),
                count,
                seed=[6061, size, round(db * 100) + 10_000],
                workers=0 if quick else None,
            )
            failed = count - outcomes.get("ok", 0)
            wrong = sum(outcomes.get(kind, 0) for kind in WRONG_CODEWORD)
            undetected = outcomes.get("wrong payload", 0)
            points.append(
                {
                    "es_n0_db": db,
                    "frames": count,
                    "outcomes": outcomes,
                    "frame_errors": failed,
                    "fer": failed / count,
                    "fer_ci95": ci95(failed, count),
                    "wrong_codeword_frames": wrong,
                    "wrong_codeword_rate_ci95": ci95(wrong, count),
                    "undetected_frames": undetected,
                    "undetected_rate_ci95": ci95(undetected, count),
                }
            )
        sweeps[str(size)] = points
    return {
        "profile": "v6",
        "payload_bytes": sorted(frames),
        "sweeps": sweeps,
        "scope": "white noise; ideal timing, carrier, gain and noise variance; new random payload per frame",
    }
