# SPDX-License-Identifier: Apache-2.0
"""Finite cyclic delay-Doppler toy model and pilot-based identification.

This is an algebraic model on one symbol block, not a physical channel and not
OTFS. Delays are whole symbols applied cyclically, which would need a cyclic
prefix that is neither transmitted nor counted. Doppler shifts sit on integer
bins of the block: for a 15-symbol block one bin is 1/15 of the symbol rate,
far more than physical Doppler for such a block. Paths exactly on the grid also
hide the fractional-Doppler leakage that makes real estimation hard. Results
from this model do not transfer to the sample-domain modem; use
`georf.phy.channel` for sample-domain multipath.
"""

import numpy as np

from ..coding.weyl import weyl


def cyclic_channel(x, paths):
    """Sum of paths (delay, doppler, gain) acting as Weyl operators on the last axis."""
    return sum(gain * weyl(x, delay, doppler) for delay, doppler, gain in paths)


def unitary(x) -> np.ndarray:
    """Orthonormal inverse DFT along the last axis: a fixed unitary control."""
    return np.fft.ifft(x, axis=-1, norm="ortho")


def _check_pilot(y: np.ndarray, pilot: np.ndarray) -> None:
    if (
        y.ndim != 1
        or y.shape != pilot.shape
        or not len(y)
        or not np.isfinite(y).all()
        or not np.isfinite(pilot).all()
        or np.linalg.norm(pilot) == 0
    ):
        raise ValueError("invalid pilot")


def acquire_shift(y, pilot) -> tuple[int, int, complex, float]:
    """Best single (delay, doppler) hypothesis for a known pilot, with its gain."""
    y, pilot = np.asarray(y, dtype=complex), np.asarray(pilot, dtype=complex)
    _check_pilot(y, pilot)
    candidates = [(abs(np.vdot(weyl(pilot, a, b), y)), a, b) for a in range(len(y)) for b in range(len(y))]
    score, a, b = max(candidates)
    template = weyl(pilot, a, b)
    return a, b, np.vdot(template, y) / np.vdot(template, template), float(score)


def pilot() -> np.ndarray:
    """Fixed 15-symbol unit-modulus pilot with pseudo-random phases."""
    return np.exp(1j * 2 * np.pi * np.random.default_rng(1122).random(15))


def estimate(received, pilot_symbols, grid, max_paths: int) -> list[tuple[int, int, complex]]:
    """Orthogonal matching pursuit over a known integer delay-Doppler grid."""
    p = np.asarray(pilot_symbols, dtype=complex)
    y = np.asarray(received, dtype=complex)
    grid = list(grid)
    if p.ndim != 1 or not 0 < max_paths <= len(grid) or len(set(grid)) != len(grid):
        raise ValueError("invalid pilot or grid")
    _check_pilot(y, p)
    atoms = np.column_stack([weyl(p, a, b) for a, b in grid])
    residual = y.copy()
    selected: list[int] = []
    gains = np.zeros(0, dtype=complex)
    for _ in range(max_paths):
        score = abs(atoms.conj().T @ residual)
        score[selected] = -1
        selected.append(int(score.argmax()))
        chosen = atoms[:, selected]
        gains = np.linalg.lstsq(chosen, y, rcond=None)[0]
        residual = y - chosen @ gains
    return [(grid[j][0], grid[j][1], complex(v)) for j, v in zip(selected, gains, strict=True)]
