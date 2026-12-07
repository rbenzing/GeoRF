# SPDX-License-Identifier: Apache-2.0
"""Marked-point constrained subcode of RHEC(5, 2): the [15, 5, 6] code over GF(5).

It is the parent of the byte codebooks of wire profiles v2 to v5. The single
constraint A([1:0]) = B([0:1]) is a coefficient condition, not a new
resolution theorem, and no equivalence or novelty claim is made.
"""

from functools import lru_cache

import numpy as np

from .decoders import FactorizedDecoder
from .field import codebook, nullspace, rank, solve_erasures
from .modulation import psk
from .rhec import RHEC, interpolate


class GluedCode:
    """RHEC(5, 2, 1, 1) with A([1:0]) = B([0:1]), restricted to fiber points `fiber`."""

    q = 5

    def __init__(self, fiber=(0, 1, 2), affine: bool = False):
        self.parent = RHEC(5, 2, affine=False)
        self.fiber = tuple(fiber)
        if (
            len(self.fiber) < 2
            or len(set(self.fiber)) != len(self.fiber)
            or any(t not in range(5) for t in self.fiber)
        ):
            raise ValueError("invalid fiber")
        p = self.parent.points()
        g = self.parent.generator().reshape(self.parent.k, len(p), 5)
        i = int(np.flatnonzero((p == [1, 0]).all(axis=1))[0])
        j = int(np.flatnonzero((p == [0, 1]).all(axis=1))[0])
        self.H = (g[:, i, 0] - g[:, j, 1] + g[:, j, 0])[None, :] % 5
        self.basis = nullspace(self.H, 5)
        self.points = p[:5] if affine else p
        punctured = g[:, : len(self.points), :][:, :, self.fiber].reshape(self.parent.k, -1)
        self.G = (self.basis @ punctured) % 5
        self.k, self.n = self.G.shape
        if rank(self.G, 5) != self.k:
            raise ValueError("puncturing loses injectivity")
        self.messages, self.words = codebook(self.G, 5)
        self.const = psk(5)
        self.book = self.const[self.words]
        self.nfib = len(self.points)
        self.width = len(self.fiber)
        self.decoder = FactorizedDecoder(self.words, self.const, group=self.width)

    def encode(self, message) -> np.ndarray:
        m = np.asarray(message)
        if m.shape != (self.k,) or not np.issubdtype(m.dtype, np.integer) or np.any((m < 0) | (m >= 5)):
            raise ValueError("invalid message")
        return m @ self.G % 5

    def decode(self, received, channel=1) -> np.ndarray:
        """Exact ML codeword indices for a known diagonal channel."""
        return self.decoder.decode(received, channel)

    def recover(self, word) -> np.ndarray | None:
        """Fill erasures (-1): fiber interpolation first, then a global solve."""
        raw = np.asarray(word)
        if (
            raw.shape != (self.n,)
            or not np.issubdtype(raw.dtype, np.integer)
            or np.any((raw < -1) | (raw >= 5))
        ):
            raise ValueError("invalid erasures")
        w = raw.astype(np.int64, copy=True)
        for row in w.reshape(self.nfib, self.width):
            known = [(t, int(v)) for t, v in zip(self.fiber, row, strict=True) if v >= 0]
            if len(known) >= 2:
                for i, t in enumerate(self.fiber):
                    v = interpolate(5, t, known[:2], 2)
                    if row[i] >= 0 and row[i] != v:
                        raise ValueError("inconsistent fiber")
                    row[i] = v
        return solve_erasures(self.G, w, 5)

    def invariants(self) -> dict:
        weights = np.count_nonzero(self.words[1:], axis=1)
        d = int(weights.min())
        return {
            "n": self.n,
            "k": self.k,
            "d": d,
            "rate": self.k / self.n,
            "minimum_weight_words": int((weights == d).sum()),
            "weight_distribution": np.bincount(weights, minlength=self.n + 1).tolist(),
            "cross_constraint_rank": rank(self.H, 5),
            "basis_rank": rank(self.basis, 5),
        }


@lru_cache(maxsize=1)
def parent_code() -> GluedCode:
    """The [15, 5, 6] affine code shared by profiles v2 to v5. Treat as read-only."""
    return GluedCode(affine=True)


@lru_cache(maxsize=1)
def prefix_labels() -> np.ndarray:
    """Profile v2 byte codebook: the first 256 words in message order."""
    labels = parent_code().words[:256].copy()
    labels.flags.writeable = False
    return labels


def independent_parent_generator() -> np.ndarray:
    """The RHEC(5, 2) generator in matrix-product form, without RHEC.evaluate."""
    a, b = RHEC(5, 2).points().T
    t = np.arange(5)
    linear = np.stack([b, a])
    cubic = np.stack([b**3, a * b * b, a * a * b, a**3]) % 5
    return np.concatenate([np.repeat(linear, 5, axis=1), (cubic[:, :, None] * t).reshape(4, -1)]) % 5


def direct_sum_rs_control(n: int, k: int, q: int = 5) -> np.ndarray:
    """Weak control: a direct sum of short Reed-Solomon codes.

    A direct sum has the minimum distance of its weakest block, so for
    [15, 5] over GF(5) this control has d = 4. It is not a tuned baseline.
    """
    sizes = [q] * (n // q) + ([n % q] if n % q else [])
    dims = [k // len(sizes) + (i < k % len(sizes)) for i in range(len(sizes))]
    g = np.zeros((k, n), dtype=int)
    r = c = 0
    for s, d in zip(sizes, dims, strict=True):
        g[r : r + d, c : c + s] = np.array([np.arange(s) ** j % q for j in range(d)])
        r += d
        c += s
    return g
