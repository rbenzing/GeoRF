# SPDX-License-Identifier: Apache-2.0
"""Reference bounds that every reported code or link result is compared against."""

from math import ceil, e, log2, log10, sqrt

from scipy.stats import norm


def griesmer_length(k: int, d: int, q: int) -> int:
    """Smallest length the Griesmer bound allows for an [n, k, d] code over GF(q)."""
    return sum(ceil(d / q**i) for i in range(k))


def griesmer_distance(n: int, k: int, q: int) -> int:
    """Largest minimum distance the Griesmer bound allows. Not always achievable."""
    d = 1
    while griesmer_length(k, d + 1, q) <= n:
        d += 1
    return d


def locality_distance(n: int, k: int, r: int) -> int:
    """Singleton-type bound for locality r: d <= n - k - ceil(k/r) + 2.

    Gopalan, Huang, Simitci and Yekhanin, IEEE Trans. Inf. Theory 58(11), 2012.
    """
    return n - k - ceil(k / r) + 2


def shannon_es_n0_db(bits_per_symbol: float) -> float:
    """Minimum Es/N0 for a rate in bits per complex channel use (unconstrained input)."""
    return 10 * log10(2**bits_per_symbol - 1)


def shannon_eb_n0_db(bits_per_symbol: float) -> float:
    return shannon_es_n0_db(bits_per_symbol) - 10 * log10(bits_per_symbol)


def normal_approximation_bler(n: int, k: float, es_n0_db: float) -> float:
    """Finite-blocklength normal approximation for the complex AWGN channel.

    n complex uses, k information bits. Polyanskiy, Poor and Verdu, IEEE Trans.
    Inf. Theory 56(5), 2010. It is an approximation, not a bound, and is loose
    for the very short blocks used in this project.
    """
    p = 10 ** (es_n0_db / 10)
    capacity = log2(1 + p)
    dispersion = p * (p + 2) / (p + 1) ** 2 * log2(e) ** 2
    return float(norm.sf((n * capacity - k + 0.5 * log2(n)) / sqrt(n * dispersion)))
