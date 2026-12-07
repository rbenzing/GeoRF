# SPDX-License-Identifier: Apache-2.0
"""Symbol labeling and codeword selection for the profile v4 byte codebook.

Each coordinate maps GF(5) to 5-PSK through a public multiplier in {1, 2}, and
256 parent codewords are kept. This is labeling plus expurgation on a fixed
constant-modulus constellation. It is not constellation shaping: nothing moves
the constellation points or changes their probabilities. The labeling is
public and adds no security.
"""

from functools import lru_cache

import numpy as np
from scipy.special import erfc

from .glued import parent_code
from .label_profile import IDS, MULTIPLIERS
from .modulation import chord_distance

DESIGN_ES_N0_DB = 2.0
# Minimum fixed-point squared distance every accepted codebook must keep.
FLOOR = 16909830


def pair_cost(d) -> np.ndarray:
    """Pairwise error probability at the design SNR for fixed-point distance d."""
    return erfc(np.sqrt(d / 1e6 * 10 ** (DESIGN_ES_N0_DB / 10) / 4)) / 2


def greedy(words) -> np.ndarray:
    """Farthest-point selection of 256 words; ties go to the lowest accumulated cost."""
    near = np.full(len(words), 10**12, dtype=np.int64)
    ids: list[int] = []
    idx = 0
    accumulated = np.zeros(len(words))
    for _ in range(256):
        ids.append(idx)
        d = chord_distance(words, words[idx])
        near = np.minimum(near, d)
        near[ids] = -1
        accumulated += pair_cost(d)
        candidates = np.flatnonzero(near == near.max())
        idx = int(candidates[accumulated[candidates].argmin()])
    return np.array(ids)


def refine(words, ids, steps: int = 96, floor: int = FLOOR):
    """One-word swaps that lower the pairwise union-bound objective.

    The distance floor is checked with fixed-point chord lengths, not noisy samples.
    """
    ids = np.array(ids, dtype=int, copy=True)
    d = chord_distance(words[:, None, :], words[ids][None, :, :])
    c = pair_cost(d)
    if np.min(d[ids] + np.eye(len(ids), dtype=int) * 10**12) < floor:
        raise ValueError("initial code below floor")
    history = []
    for _ in range(steps):
        # Change in objective when candidate i replaces selected column j. The
        # column sums include the self-cost of 1/2, which is removed here.
        delta = c.sum(axis=1)[:, None] - c - (c[ids].sum(axis=0) - 0.5)[None, :]
        bad = d < floor
        forbidden = (bad.sum(axis=1)[:, None] - bad) > 0
        delta[forbidden] = np.inf
        delta[ids] = np.inf
        i, j = np.unravel_index(delta.argmin(), delta.shape)
        gain = float(delta[i, j])
        if gain >= -1e-13:
            break
        history.append(gain)
        ids[j] = i
        d[:, j] = chord_distance(words, words[i])
        c[:, j] = pair_cost(d[:, j])
    return ids, history


def design():
    """Re-run the bounded search that produced the frozen profile.

    Returns (multipliers, ids, per-candidate reports, accepted swap gains).
    Decoding never depends on re-running this.
    """
    w = parent_code().words
    rng = np.random.default_rng(2303)
    candidates = [
        np.ones(15, dtype=int),
        np.tile([1, 2, 1], 5),
        np.tile([1, 1, 2], 5),
        np.repeat([1, 2, 1, 2, 1], 3),
    ] + [rng.integers(1, 3, size=15) for _ in range(12)]
    best = None
    reports = []
    for m in candidates:
        z = w * m % 5
        ids = greedy(z)
        d = chord_distance(z[ids, None, :], z[None, ids, :])[np.triu_indices(256, 1)]
        objective = float(pair_cost(d).sum() * 2 / 256)
        dmin = int(d.min())
        reports.append({"multipliers": m.tolist(), "objective": objective, "minimum_fixed_point": dmin})
        if dmin >= FLOOR and (best is None or objective < best[0]):
            best = (objective, m, ids)
    if best is None:
        raise RuntimeError("no feasible candidate")
    _, m, ids = best
    ids, history = refine(w * m % 5, ids)
    return m, ids, reports, history


@lru_cache(maxsize=1)
def labels() -> np.ndarray:
    """Frozen profile v4 label table: selected parent words after relabeling."""
    out = (parent_code().words[list(IDS)] * np.array(MULTIPLIERS)) % 5
    out.flags.writeable = False
    return out


@lru_cache(maxsize=1)
def book() -> np.ndarray:
    out = parent_code().const[labels()]
    out.flags.writeable = False
    return out
