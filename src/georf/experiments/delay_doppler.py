# SPDX-License-Identifier: Apache-2.0
"""Experiments on the finite cyclic delay-Doppler toy model.

Read the caveats in `georf.phy.delay_doppler` first: the model is algebraic,
its parameters are not physical for this waveform, and none of these results
transfer to the sample-domain modem.
"""

import numpy as np

from ..coding import selection
from ..coding.decoders import ml_decode
from ..coding.field import codebook
from ..coding.glued import prefix_labels
from ..coding.modulation import psk
from ..coding.veronese import generators
from ..coding.weyl import compose, weyl
from ..phy.delay_doppler import acquire_shift, cyclic_channel, estimate, pilot
from .harness import require

GRID = [(a, b) for a in range(3) for b in range(-1, 2)]
SCOPE = "integer cyclic grid, assumed timing, no cyclic prefix counted, not physical multipath, not OTFS"


def weyl_control(quick: bool = False) -> dict:
    """A known unitary Weyl transform changes no ML decision under white noise."""
    rng = np.random.default_rng(412)
    frames = 128 if quick else 2048
    n = 39
    x = rng.normal(size=n) + 1j * rng.normal(size=n)
    errors = []
    for _ in range(128):
        g, h = rng.integers(0, n, (2, 3))
        errors.append(float(np.max(abs(weyl(weyl(x, *h), *g) - weyl(x, *compose(g, h, n))))))
    book = psk(3)[codebook(generators()["nested_geometry"], 3)[1]]
    rotated = weyl(book, 5, 7, 1)
    ids = rng.integers(0, len(book), frames)
    noise = 1.4 * (rng.normal(size=(frames, n)) + 1j * rng.normal(size=(frames, n)))
    plain = ml_decode(book[ids] + noise, book)
    transformed = ml_decode(weyl(book[ids] + noise, 5, 7, 1), rotated)
    energy = np.sum(abs(book) ** 2, axis=1) - np.sum(abs(rotated) ** 2, axis=1)
    result = {
        "dimension": n,
        "group_law_trials": len(errors),
        "max_group_law_error": max(errors),
        "energy_max_error": float(np.max(abs(energy))),
        "awgn_coupled_frames": frames,
        "decision_agreement": int(np.sum(plain == transformed)),
        "original_block_errors": int(np.sum(plain != ids)),
        "transformed_block_errors": int(np.sum(transformed != ids)),
        "scope": "unitary coordinate change with coupled noise and a known transform; no gain is possible",
    }
    require(result["max_group_law_error"] < 1e-10, "group law")
    require(result["decision_agreement"] == frames, "decisions unchanged")
    return result


def shift_acquisition(quick: bool = False) -> dict:
    """Recover one unknown cyclic (delay, Doppler) shift from a separate 15-symbol pilot."""
    rng = np.random.default_rng(20261207)
    n = 15
    reference = np.exp(2j * np.pi * rng.random(n))
    trials = 40 if quick else 200
    correct = 0
    for _ in range(trials):
        a, b = (int(v) for v in rng.integers(n, size=2))
        y = weyl(reference, a, b) + 0.1 * (rng.normal(size=n) + 1j * rng.normal(size=n))
        found_a, found_b, _, _ = acquire_shift(y, reference)
        correct += int((a, b) == (found_a, found_b))
    return {
        "trials": trials,
        "correct": correct,
        "pilot_symbols": n,
        "data_symbols": n,
        "noise_std_per_component": 0.1,
        "scope": SCOPE,
    }


def _two_paths(rng) -> list:
    chosen = rng.choice(len(GRID), 2, replace=False)
    gains = np.array([1.0, 0.45]) * np.exp(2j * np.pi * rng.random(2))
    gains /= np.linalg.norm(gains)
    return [(*GRID[j], v) for j, v in zip(chosen, gains, strict=True)]


def block_channel(quick: bool = False) -> dict:
    """Two on-grid paths estimated from four averaged pilots, against an oracle receiver."""
    rng = np.random.default_rng(611)
    frames = 50 if quick else 1000
    p = pilot()
    book = psk(5)[prefix_labels()]
    points = []
    for db in (0, 6, 12, 18):
        sigma = np.sqrt(10 ** (-db / 10) / 2)

        def noise(sigma=sigma):
            return sigma * (rng.normal(size=15) + 1j * rng.normal(size=15))

        errors = [0, 0]
        support = 0
        nmse = 0.0
        for _ in range(frames):
            paths = _two_paths(rng)
            sent = int(rng.integers(256))
            clean = cyclic_channel(p, paths)
            estimated = estimate(clean + sum(noise() for _ in range(4)) / 4, p, GRID, 2)
            nmse += np.linalg.norm(cyclic_channel(p, estimated) - clean) ** 2 / np.linalg.norm(clean) ** 2
            support += int({(a, b) for a, b, _ in estimated} == {(a, b) for a, b, _ in paths})
            y = cyclic_channel(book[sent], paths) + noise()
            for j, model in enumerate((estimated, paths)):
                errors[j] += int(ml_decode(y[None, :], cyclic_channel(book, model))[0] != sent)
        points.append(
            {
                "es_n0_db": db,
                "frames": frames,
                "estimated_errors": errors[0],
                "oracle_errors": errors[1],
                "support_correct": support,
                "mean_pilot_prediction_nmse": float(nmse / frames),
            }
        )
    return {
        "pilot_symbols": 60,
        "data_symbols": 15,
        "pilot_overhead": 0.8,
        "grid": GRID,
        "known_path_count": 2,
        "points": points,
        "scope": SCOPE,
    }


def pilot_budget(quick: bool = False) -> dict:
    """Pilot overhead when one estimate is reused over several data blocks of a static channel."""
    rng = np.random.default_rng(223)
    groups = 20 if quick else 250
    blocks = 4
    p = pilot()
    book = selection.book()
    points = []
    for db in (0, 6, 12):
        sigma = np.sqrt(10 ** (-db / 10) / 2)

        def noise(shape, sigma=sigma):
            return sigma * (rng.normal(size=shape) + 1j * rng.normal(size=shape))

        errors = {str(k): 0 for k in (1, 2, 4)}
        oracle = 0
        for _ in range(groups):
            paths = _two_paths(rng)
            truth = cyclic_channel(book, paths)
            ids = rng.integers(len(book), size=blocks)
            y = truth[ids] + noise((blocks, 15))
            oracle += int((ml_decode(y, truth) != ids).sum())
            pilots = cyclic_channel(p, paths) + noise((4, 15))
            for k in (1, 2, 4):
                estimated = estimate(pilots[:k].mean(axis=0), p, GRID, 2)
                errors[str(k)] += int((ml_decode(y, cyclic_channel(book, estimated)) != ids).sum())
        points.append(
            {
                "es_n0_db": db,
                "groups": groups,
                "data_blocks": groups * blocks,
                "oracle_errors": oracle,
                "errors": errors,
            }
        )
    return {
        "blocks_per_stationary_group": blocks,
        "pilot_fraction": {str(k): k / (k + blocks) for k in (1, 2, 4)},
        "points": points,
        "scope": SCOPE + "; overhead excludes synchronization, guard and framing; observations are clustered",
    }
