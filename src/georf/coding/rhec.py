# SPDX-License-Identifier: Apache-2.0
"""Resolved Heisenberg evaluation code (RHEC) over prime fields.

Evaluation of bounded-fiber-degree sections on the total space of O(-2) over
projective space. The family is a matrix-product code; see docs/theory. It is
a reference implementation with no cryptographic role.
"""

from itertools import product
from math import comb

import numpy as np

from .field import is_prime


def homogeneous(m: int, d: int):
    """Exponent tuples of the degree-d monomials in m variables, in lexicographic order."""
    if m == 1:
        yield (d,)
    else:
        for i in range(d + 1):
            for tail in homogeneous(m - 1, d - i):
                yield (i, *tail)


def directions(q: int, m: int, affine: bool = False) -> np.ndarray:
    """Normalized projective points (first nonzero coordinate 1); affine keeps a_0 = 1."""
    return np.asarray(
        [
            (0,) * i + (1,) + tail
            for i in range(1 if affine else m)
            for tail in product(range(q), repeat=m - i - 1)
        ],
        dtype=np.int64,
    )


def interpolate(q: int, t: int, known, count: int) -> int:
    """Lagrange interpolation at t from exactly `count` (point, value) helpers."""
    pairs = list(known)
    if len(pairs) != count or len({int(a) % q for a, _ in pairs}) != count:
        raise ValueError("need distinct helpers")
    total = 0
    for i, (a, y) in enumerate(pairs):
        w = 1
        for j, (b, _) in enumerate(pairs):
            if i != j:
                w = w * (t - b) * pow(int((a - b) % q), -1, q) % q
        total = (total + y * w) % q
    return int(total)


class RHEC:
    """F(a, t) = sum_j t^j P_j(a) with P_j homogeneous of degree D + 2j, j <= r."""

    def __init__(self, q: int, m: int, D: int = 1, r: int = 1, affine: bool = False):
        if q < 5 or not is_prime(q) or m < 2 or D < 1 or r < 1 or D + 2 * r >= q:
            raise ValueError("require prime q>=5, m>=2, D,r>=1, D+2r<q")
        self.q, self.m, self.D, self.r, self.affine = q, m, D, r, affine
        self.exponents = [list(homogeneous(m, D + 2 * j)) for j in range(r + 1)]
        self.k = sum(map(len, self.exponents))
        self.base = q ** (m - 1) if affine else (q**m - 1) // (q - 1)
        self.n = q * self.base
        self.d_lower = (q - r) * (q - D - 2 * r + (not affine)) * q ** (m - 2)

    def points(self) -> np.ndarray:
        return directions(self.q, self.m, self.affine)

    def evaluate(self, coeff, points=None) -> np.ndarray:
        """Codeword as a (points, q) array; column t is the fiber coordinate."""
        q = self.q
        coeff = np.asarray(coeff, dtype=np.int64)
        if coeff.shape != (self.k,) or np.any(coeff < 0) or np.any(coeff >= q):
            raise ValueError("invalid message")
        a = self.points() if points is None else np.asarray(points, dtype=np.int64)
        if a.ndim != 2 or a.shape[1] != self.m:
            raise ValueError("invalid points")
        powers = [np.ones_like(a)]
        for _ in range(self.D + 2 * self.r):
            powers.append(powers[-1] * a % q)
        out = np.zeros((len(a), q), dtype=np.int64)
        t = np.arange(q, dtype=np.int64)
        offset = 0
        for j, exps in enumerate(self.exponents):
            v = np.zeros(len(a), dtype=np.int64)
            for c, e in zip(coeff[offset : offset + len(exps)], exps, strict=True):
                if not c:
                    continue
                term = np.full(len(a), c, dtype=np.int64)
                for i, p in enumerate(e):
                    if p:
                        term = term * powers[p][:, i] % q
                v = (v + term) % q
            out = (out + v[:, None] * (t**j % q)[None, :]) % q
            offset += len(exps)
        return out

    def generator(self) -> np.ndarray:
        if self.k * self.n > 5_000_000:
            raise ValueError("dense generator too large; use evaluate")
        return np.array([self.evaluate(row).ravel() for row in np.eye(self.k, dtype=np.int64)])

    def recover_fiber(self, t: int, known) -> int:
        return interpolate(self.q, t, known, self.r + 1)

    def recover_chart_line(self, t: int, known) -> int:
        return interpolate(self.q, t, known, self.D + 2 * self.r + 1)

    def phase(self, coeff) -> np.ndarray:
        return np.exp(2j * np.pi * self.evaluate(coeff) / self.q)


def translate_message(code: RHEC, coeff, a, b, c) -> np.ndarray:
    """Coefficient-space action x -> x - a, then addition of b.x + c to P_0."""
    if not code.affine:
        raise ValueError("Weyl covariance is defined on the affine restriction")
    q = code.q
    a = np.asarray(a, dtype=int)
    b = np.asarray(b, dtype=int)
    if a.shape != (code.m - 1,) or b.shape != a.shape:
        raise ValueError("shape mismatch")
    out = np.zeros(code.k, dtype=np.int64)
    offset = 0
    for j, exps in enumerate(code.exponents):
        idx = {e: i + offset for i, e in enumerate(exps)}
        deg = code.D + 2 * j
        for i, e in enumerate(exps):
            val = int(coeff[offset + i])
            if not val:
                continue
            for tail in product(*(range(z + 1) for z in e[1:])):
                v = val
                for z, h, s in zip(e[1:], tail, a, strict=True):
                    v = v * comb(z, h) * pow(int(-s) % q, z - h, q) % q
                key = (deg - sum(tail), *tail)
                out[idx[key]] = (out[idx[key]] + v) % q
        if j == 0:
            out[idx[(deg,) + (0,) * (code.m - 1)]] += c
            for h, s in enumerate(b):
                e = [0] * code.m
                e[0] = deg - 1
                e[h + 1] = 1
                out[idx[tuple(e)]] += s
        offset += len(exps)
    return out % q
