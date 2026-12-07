# SPDX-License-Identifier: Apache-2.0
"""Root-raised-cosine pulse and sample interpolation shared by modem and channel."""

from functools import lru_cache

import numpy as np

SPS = 4  # samples per symbol
SPAN = 8  # pulse length in symbols
BETA = 0.35  # roll-off; occupied bandwidth is (1 + BETA) times the symbol rate


@lru_cache(maxsize=4)
def rrc(sps: int = SPS, span: int = SPAN, beta: float = BETA) -> np.ndarray:
    """Unit-energy root-raised-cosine taps, including both singular points."""
    t = np.arange(-span * sps // 2, span * sps // 2 + 1) / sps
    h = np.empty_like(t, dtype=float)
    for i, x in enumerate(t):
        if abs(x) < 1e-12:
            h[i] = 1 - beta + 4 * beta / np.pi
        elif abs(abs(x) - 1 / (4 * beta)) < 1e-12:
            h[i] = (
                beta
                / np.sqrt(2)
                * (
                    (1 + 2 / np.pi) * np.sin(np.pi / (4 * beta))
                    + (1 - 2 / np.pi) * np.cos(np.pi / (4 * beta))
                )
            )
        else:
            h[i] = (np.sin(np.pi * x * (1 - beta)) + 4 * beta * x * np.cos(np.pi * x * (1 + beta))) / (
                np.pi * x * (1 - (4 * beta * x) ** 2)
            )
    h = h / np.linalg.norm(h)
    h.flags.writeable = False
    return h


@lru_cache(maxsize=1)
def timing_slope() -> float:
    """d/dt [g(T + t) - g(t - T)] at t = 0 for the matched pulse g, per sample.

    This is the gain of the Mueller-Muller timing detector used by the receiver.
    """
    g = np.convolve(rrc(), rrc())
    centre = len(g) // 2
    return float(g[centre + SPS + 1] - g[centre + SPS - 1])


def cubic_sample(x: np.ndarray, t) -> np.ndarray:
    """Four-point Lagrange interpolation of x at fractional indices t.

    Every index must satisfy 1 <= t < len(x) - 2.
    """
    t = np.asarray(t, dtype=float)
    i = np.floor(t).astype(np.intp)
    return _lagrange(x[i - 1], x[i], x[i + 1], x[i + 2], t - i)


def cubic_sample_uniform(x: np.ndarray, start: float, count: int, step: int) -> np.ndarray:
    """Interpolate x at start, start + step, ...: `count` points sharing one fractional offset.

    Equivalent to cubic_sample on those points, but reads four strided slices.
    """
    first = int(np.floor(start))
    stop = first + count * step
    return _lagrange(
        x[first - 1 : stop - 1 : step],
        x[first:stop:step],
        x[first + 1 : stop + 1 : step],
        x[first + 2 : stop + 2 : step],
        start - first,
    )


def _lagrange(a, b, c, d, mu):
    """Cubic through four equally spaced samples, evaluated mu past the second one."""
    c1 = -a / 3 - b / 2 + c - d / 6
    c2 = a / 2 - b + c / 2
    c3 = -a / 6 + b / 2 - c / 2 + d / 6
    return b + mu * (c1 + mu * (c2 + mu * c3))
