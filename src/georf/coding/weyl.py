# SPDX-License-Identifier: Apache-2.0
"""Finite Heisenberg-Weyl operators: cyclic shift, modulation and phase.

W(a, b, c) x[j] = omega**(b*j + c) * x[j - a], with omega = exp(2*pi*i/n).
The composition law is W(a,b,c) W(d,e,f) = W(a+d, b+e, c+f - a.e).
This is a finite representation; it carries no cryptographic meaning.
"""

import numpy as np


def weyl(x, shift, modulation, phase=0) -> np.ndarray:
    """Apply W(shift, modulation, phase) along the last axis."""
    x = np.asarray(x, dtype=complex)
    if x.ndim == 0 or x.shape[-1] == 0:
        raise ValueError("nonempty vector required")
    n = x.shape[-1]
    ramp = (int(modulation) * np.arange(n) + int(phase)) % n
    return np.roll(x, int(shift) % n, axis=-1) * np.exp(2j * np.pi * ramp / n)


def weyl_grid(grid, shift, modulation, phase, q: int) -> np.ndarray:
    """Apply W on an affine base GF(q)^(m-1); the fiber is the last axis."""
    shift = np.asarray(shift, dtype=int)
    modulation = np.asarray(modulation, dtype=int)
    if shift.shape != modulation.shape or grid.shape != (q,) * (len(shift) + 1):
        raise ValueError("shape mismatch")
    x = np.indices(grid.shape[:-1], dtype=int)
    ramp = (np.einsum("i,i...->...", modulation, x) + phase) % q
    rolled = np.roll(grid, tuple(shift), axis=tuple(range(len(shift))))
    return rolled * np.exp(2j * np.pi * ramp[..., None] / q)


def compose(g, h, n: int):
    """Group law: the element equal to W(g) applied after W(h)."""
    a, b, c = g
    d, e, f = h
    shift = (np.asarray(a) + d) % n
    modulation = (np.asarray(b) + e) % n
    phase = int((c + f - np.dot(a, e)) % n)
    if shift.ndim == 0:
        return int(shift), int(modulation), phase
    return shift, modulation, phase
