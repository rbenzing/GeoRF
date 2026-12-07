# SPDX-License-Identifier: Apache-2.0
"""Ternary codes on the blown-up Veronese cone: the family behind wire profile v1.

The searches below are seeded and their draw order is frozen: the selected
generator defines the v1 byte mapping.
"""

from functools import lru_cache

import numpy as np

from .field import codebook, distance, is_prime, rank
from .rhec import directions


def projective(q: int, m: int) -> np.ndarray:
    if not is_prime(q) or m < 1:
        raise ValueError("prime q and positive dimension required")
    return directions(q, m)


def blowup(q: int, m: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points (a, t) of the total space of O(-2) over P^(m-1) and their cone images."""
    p = projective(q, m)
    a = np.repeat(p, q, axis=0)
    t = np.tile(np.arange(q), len(p))
    pairs = [(i, j) for i in range(m) for j in range(i, m)]
    image = np.array([t * a[:, i] * a[:, j] % q for i, j in pairs]).T
    return a, t, image


def generators() -> dict[str, np.ndarray]:
    """The [39, 6] ternary code used by profile v1, and its three controls."""
    a, t, _ = blowup(3, 3)
    linear = a.T
    n = len(t)
    rng = np.random.default_rng(20261207)
    tensor = np.vstack((linear, linear * t)) % 3
    quadrics = np.array([a[:, i] * a[:, j] % 3 for i in range(3) for j in range(i, 3)])
    best = None
    for _ in range(96):
        base = rng.integers(0, 3, (4, 6))
        slope = rng.integers(0, 3, (2, 4))
        g = np.vstack((base @ quadrics, (slope @ base @ quadrics) * t)) % 3
        if rank(g, 3) != 6:
            continue
        d, h = distance(g, 3)
        key = (d, -h[d], -h[d + 1])
        if best is None or key > best[0]:
            best = (key, g)
    if best is None:
        raise RuntimeError("no code")
    control = None
    for _ in range(96):
        g = np.concatenate((np.eye(6, dtype=int), rng.integers(0, 3, (6, n - 6))), axis=1)
        d, h = distance(g, 3)
        key = (d, -h[d], -h[d + 1])
        if control is None or key > control[0]:
            control = (key, g)
    sparse = np.concatenate((np.eye(6, dtype=int), np.zeros((6, n - 6), dtype=int)), axis=1)
    for j in range(6, n):
        rows = rng.choice(6, 3, replace=False)
        sparse[rows, j] = rng.integers(1, 3, 3)
    return {
        "nested_geometry": best[1],
        "tensor_geometry": tensor,
        "random_search": control[1],
        "sparse_ldgm": sparse,
    }


def scale_four(seed: int = 971) -> dict[str, np.ndarray]:
    """The [120, 8] four-dimensional analogue and its controls."""
    a, t, _ = blowup(3, 4)
    linear = a.T
    quadrics = np.array([a[:, i] * a[:, j] % 3 for i in range(4) for j in range(i, 4)])
    rng = np.random.default_rng(seed)
    best = None
    control = None
    for _ in range(24):
        base = rng.integers(0, 3, (5, 10))
        slope = rng.integers(0, 3, (3, 5))
        g = np.vstack((base @ quadrics, (slope @ base @ quadrics) * t)) % 3
        if rank(g, 3) != 8:
            continue
        d, h = distance(g, 3)
        key = (d, -h[d])
        if best is None or key > best[0]:
            best = key, g
        r = np.c_[np.eye(8, dtype=int), rng.integers(0, 3, (8, len(t) - 8))]
        d, h = distance(r, 3)
        key = (d, -h[d])
        if control is None or key > control[0]:
            control = key, r
    return {
        "nested_geometry_4d": best[1],
        "tensor_geometry_4d": np.vstack((linear, linear * t)) % 3,
        "random_search_4d": control[1],
    }


@lru_cache(maxsize=1)
def byte_labels() -> np.ndarray:
    """Profile v1 byte codebook: the first 256 words of the nested [39, 6] code."""
    labels = codebook(generators()["nested_geometry"], 3)[1][:256]
    labels.flags.writeable = False
    return labels


def recover_local(word) -> np.ndarray:
    """Repair single erasures (-1) per three-symbol fiber from the parity sum."""
    x = np.array(word, dtype=int, copy=True).reshape(-1, 3)
    if np.any((x < -1) | (x > 2)):
        raise ValueError("invalid trit")
    for row in x:
        missing = np.flatnonzero(row == -1)
        if len(missing) == 1:
            row[missing[0]] = (-row[row != -1].sum()) % 3
    return x.ravel()


def locality_two(generator, q: int = 3) -> list:
    """For each coordinate, two other coordinates whose combination reproduces it."""
    g = np.asarray(generator) % q
    n = g.shape[1]
    helpers: list = [None] * n
    lookup: dict = {}
    for j in range(n):
        lookup.setdefault(tuple(g[:, j]), []).append(j)
    for a in range(n):
        for b in range(a + 1, n):
            for u in range(1, q):
                for v in range(1, q):
                    for target in lookup.get(tuple((u * g[:, a] + v * g[:, b]) % q), []):
                        if target not in (a, b) and helpers[target] is None:
                            helpers[target] = (a, b, u, v)
    return helpers
