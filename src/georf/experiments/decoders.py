# SPDX-License-Identifier: Apache-2.0
"""Factorized versus dense maximum-likelihood decoding: agreement, operation counts, timing.

Wall-clock numbers depend on the machine and on NumPy; operation counts do not.
A lower multiplication count has not translated into faster NumPy execution.
"""

import time

import numpy as np

from ..coding import labeling
from ..coding.decoders import FactorizedDecoder, ml_decode
from ..coding.field import codebook
from ..coding.modulation import psk
from ..coding.veronese import generators, scale_four
from .harness import require


def _median_seconds(function, runs: int = 5) -> float:
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        function()
        samples.append(time.perf_counter() - start)
    return float(np.median(samples))


def factorized_timing(quick: bool = False) -> dict:
    """Factorized against dense ML decoding: exact agreement, product counts and timing."""
    rng = np.random.default_rng(509)
    cases = {
        "ternary_39_6_fibers": (codebook(generators()["nested_geometry"], 3)[1], psk(3), 3, 256),
        "ternary_120_8_fibers": (codebook(scale_four()["nested_geometry_4d"], 3)[1], psk(3), 3, 256),
        "v4_bytes_symbolwise": (labeling.labels(), psk(5), 1, 20000),
    }
    out = {}
    for name, (labels, alphabet, group, frames) in cases.items():
        frames = min(frames, 64) if quick else frames
        book = alphabet[labels]
        decoder = FactorizedDecoder(labels, alphabet, group=group)
        ids = rng.integers(0, len(book), frames)
        shape = (frames, book.shape[1])
        h = (rng.normal(size=shape) + 1j * rng.normal(size=shape)) / np.sqrt(2)
        rx = h * book[ids] + 0.65 * (rng.normal(size=shape) + 1j * rng.normal(size=shape))
        dense = ml_decode(rx, book, h)
        factorized = decoder.decode(rx, h)
        require(np.array_equal(dense, factorized), "factorized decisions equal dense decisions")
        dense_products = book.shape[1] * len(book)
        out[name] = {
            "frames": frames,
            "exact_decision_agreement": int(np.sum(dense == factorized)),
            "dense_complex_products_per_block": dense_products,
            "factorized_complex_products_per_block": decoder.products_per_block,
            "factorized_score_additions_per_block": decoder.groups * len(book),
            "complex_product_reduction": dense_products / decoder.products_per_block,
            "median_seconds": {
                "dense": _median_seconds(lambda: ml_decode(rx, book, h)),  # noqa: B023
                "factorized": _median_seconds(lambda: decoder.decode(rx, h)),  # noqa: B023
            },
        }
    return out
