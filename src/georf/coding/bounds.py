# SPDX-License-Identifier: Apache-2.0
"""Reference bounds that every reported code or link result is compared against."""

from math import ceil, e, exp, log, log2, log10, sqrt

from scipy.optimize import brentq
from scipy.special import hyperu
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


def rayleigh_ergodic_capacity(es_n0_db: float) -> float:
    """Bits per complex use in Rayleigh fading that the receiver knows, at a mean Es/N0.

    The mean of log2(1 + g |h|^2) over a unit-power complex Gaussian h, which is
    exp(1/g) E1(1/g) / ln 2. It is the limit for a code that spans many
    independent fades, with an unconstrained input and no knowledge of the
    channel at the transmitter.
    """
    # exp(x) E1(x) is Tricomi's U(1, 1, x), which does not overflow for large x.
    return float(hyperu(1, 1, 10 ** (-es_n0_db / 10))) / log(2)


def rayleigh_ergodic_es_n0_db(bits_per_symbol: float) -> float:
    """Mean Es/N0 at which `rayleigh_ergodic_capacity` equals a rate."""
    return float(brentq(lambda db: rayleigh_ergodic_capacity(db) - bits_per_symbol, -30.0, 60.0))


def rayleigh_outage(threshold_es_n0_db: float, mean_es_n0_db: float) -> float:
    """Probability that one Rayleigh fade leaves the Es/N0 below a threshold.

    With a single gain for the whole frame, no code at the threshold's rate does
    better than this when the threshold is the Shannon limit for that rate.
    """
    return 1 - exp(-(10 ** ((threshold_es_n0_db - mean_es_n0_db) / 10)))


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
