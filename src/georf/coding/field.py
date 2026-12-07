# SPDX-License-Identifier: Apache-2.0
"""Linear algebra and exhaustive linear-code utilities over prime fields GF(q).

This is the only Gaussian elimination in the package. The elimination order is
part of the frozen wire profiles: the kernel basis it returns fixes the byte
mapping of profiles v2 to v5, so do not change the pivoting.
"""

from itertools import product
from math import isqrt

import numpy as np

MAX_CODEBOOK = 1_000_000


def is_prime(q: int) -> bool:
    return q >= 2 and all(q % i for i in range(2, isqrt(q) + 1))


def rref(matrix, q: int) -> tuple[np.ndarray, int]:
    """Return the reduced row echelon form modulo a prime q, and the rank."""
    a = np.array(matrix, dtype=np.int64, copy=True) % q
    r = 0
    for j in range(a.shape[1]):
        pivot = next((i for i in range(r, len(a)) if a[i, j]), None)
        if pivot is None:
            continue
        a[[r, pivot]] = a[[pivot, r]]
        a[r] = a[r] * pow(int(a[r, j]), -1, q) % q
        for i in range(len(a)):
            if i != r:
                a[i] = (a[i] - a[i, j] * a[r]) % q
        r += 1
        if r == len(a):
            break
    return a, r


def rank(matrix, q: int) -> int:
    return rref(matrix, q)[1]


def nullspace(matrix, q: int) -> np.ndarray:
    """Basis of the right kernel, one free coordinate per row."""
    h = np.asarray(matrix, dtype=np.int64)
    reduced, r = rref(h, q)
    pivots = [int(np.flatnonzero(row)[0]) for row in reduced[:r]]
    free = [i for i in range(h.shape[1]) if i not in pivots]
    basis = np.zeros((len(free), h.shape[1]), dtype=np.int64)
    basis[:, free] = np.eye(len(free), dtype=np.int64)
    basis[:, pivots] = -reduced[:r, free].T % q
    return basis


def messages(q: int, k: int) -> np.ndarray:
    """All q**k messages in lexicographic order."""
    if q**k > MAX_CODEBOOK:
        raise ValueError("exhaustive codebook limit")
    return np.array(list(product(range(q), repeat=k)), dtype=np.int64)


def codebook(generator, q: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (messages, codewords) of an injective generator matrix."""
    generator = np.asarray(generator)
    msgs = messages(q, len(generator))
    if rank(generator, q) != len(generator):
        raise ValueError("noninjective generator")
    return msgs, msgs @ generator % q


def distance(generator, q: int) -> tuple[int, list[int]]:
    """Exact minimum Hamming distance and weight distribution by enumeration."""
    generator = np.asarray(generator)
    _, words = codebook(generator, q)
    weights = np.count_nonzero(words[1:], axis=1)
    return int(weights.min()), np.bincount(weights, minlength=generator.shape[1] + 1).tolist()


def solve_erasures(generator, word, q: int) -> np.ndarray | None:
    """Fill erasures (marked -1) by solving for the message.

    Returns None when the surviving symbols do not determine the codeword and
    raises ValueError when they are inconsistent with every codeword.
    """
    generator = np.asarray(generator)
    word = np.asarray(word)
    known = word >= 0
    if len(word) != generator.shape[1] or np.any((word < -1) | (word >= q)):
        raise ValueError("invalid word")
    system = generator[:, known].T
    reduced, _ = rref(np.column_stack((system, word[known])), q)
    k = len(generator)
    if np.any(np.all(reduced[:, :k] == 0, axis=1) & (reduced[:, k] != 0)):
        raise ValueError("inconsistent symbols")
    if rank(system, q) < k:
        return None
    return reduced[:k, k] @ generator % q
