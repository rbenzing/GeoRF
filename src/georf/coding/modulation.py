# SPDX-License-Identifier: Apache-2.0
"""PSK alphabets and Euclidean geometry of small codebooks."""

import numpy as np
from scipy.special import erfc

# One million times the squared chord lengths of 5-PSK, indexed by label
# difference modulo 5. Integers keep codeword selection free of rounding ties.
PSK5_CHORD = np.array([0, 1381966, 3618034, 3618034, 1381966], dtype=np.int64)


def psk(q: int) -> np.ndarray:
    """Unit-modulus q-PSK alphabet; label j maps to exp(2*pi*i*j/q)."""
    return np.exp(2j * np.pi * np.arange(q) / q)


def qpsk(bits) -> np.ndarray:
    """Map an even number of bits per row to unit-energy QPSK symbols."""
    bits = np.asarray(bits, dtype=float)
    return ((1 - 2 * bits[:, ::2]) + 1j * (1 - 2 * bits[:, 1::2])) / np.sqrt(2)


def pad_unit(book) -> np.ndarray:
    """Append one known unit-energy symbol to every codeword."""
    return np.column_stack((book, np.ones(len(book))))


def chord_distance(a, b) -> np.ndarray:
    """Fixed-point squared Euclidean distance between 5-PSK label vectors."""
    return PSK5_CHORD[(np.asarray(a) - np.asarray(b)) % 5].sum(axis=-1)


def _pair_distances(book) -> np.ndarray:
    book = np.asarray(book)
    d = np.sum(np.abs(book[:, None, :] - book[None, :, :]) ** 2, axis=-1)
    return d[np.triu_indices(len(book), 1)]


def geometry(book) -> dict:
    """Minimum and mean squared distance, and the number of nearest pairs."""
    v = _pair_distances(book)
    return {
        "min_squared_distance": float(v.min()),
        "mean_squared_distance": float(v.mean()),
        "nearest_pairs": int(np.isclose(v, v.min(), atol=1e-9, rtol=0).sum()),
    }


def union_bound(book, es_n0_db: float) -> float:
    """Union bound on block error rate for coherent AWGN and equiprobable words.

    It is an upper bound and can exceed one at low SNR.
    """
    gamma = 10 ** (es_n0_db / 10)
    return float(erfc(np.sqrt(_pair_distances(book) * gamma / 4)).sum() / len(book))
