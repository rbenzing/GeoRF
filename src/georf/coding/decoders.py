# SPDX-License-Identifier: Apache-2.0
"""Exact maximum-likelihood block decoders for small codebooks."""

import numpy as np


def ml_decode(received, book, channel=None) -> np.ndarray:
    """Exact ML codeword indices for y = h*s + n with white Gaussian noise.

    `channel` is the known per-symbol gain h; None means the candidates in
    `book` already include the channel. The candidate energy term is kept, so
    the result is exact for any codebook, not only constant-modulus ones.
    """
    rx = np.atleast_2d(np.asarray(received, dtype=complex))
    book = np.asarray(book)
    if channel is None:
        correlation = rx @ book.conj().T
        energy = np.sum(np.abs(book) ** 2, axis=1)
    else:
        h = np.broadcast_to(np.asarray(channel, dtype=complex), rx.shape)
        correlation = (rx * h.conj()) @ book.conj().T
        energy = (np.abs(h) ** 2) @ (np.abs(book) ** 2).T
    return (2 * correlation.real - energy).argmax(axis=1)


class FactorizedDecoder:
    """Exact ML for constant-modulus codebooks with shared partial metrics.

    Coordinates are split into groups of `group` symbols. Every distinct label
    pattern that occurs in a group is correlated once per received block, and
    each codeword score is a sum of those partial metrics. With group=1 this is
    per-symbol factorization; with group equal to the fiber width it is the
    fiber-level factorization of the geometric codes.
    """

    def __init__(self, labels, alphabet, group: int = 1):
        labels = np.asarray(labels)
        alphabet = np.asarray(alphabet, dtype=complex)
        if labels.ndim != 2 or group < 1 or labels.shape[1] % group:
            raise ValueError("labels must be a matrix whose width is a multiple of group")
        if not np.allclose(np.abs(alphabet), np.abs(alphabet[0])):
            raise ValueError("constant-modulus alphabet required")
        self.size, self.n = labels.shape
        self.group = group
        self.groups = self.n // group
        patterns, inverse = np.unique(labels.reshape(-1, group), axis=0, return_inverse=True)
        self.local = alphabet[patterns]
        self.index = np.asarray(inverse).reshape(self.size, self.groups)

    @property
    def products_per_block(self) -> int:
        """Complex multiplications per received block, excluding channel compensation."""
        return self.groups * len(self.local) * self.group

    def decode(self, received, channel=1) -> np.ndarray:
        y = np.atleast_2d(np.asarray(received, dtype=complex))
        if y.ndim != 2 or y.shape[1] != self.n or not np.isfinite(y).all():
            raise ValueError("invalid samples")
        h = np.broadcast_to(np.asarray(channel, dtype=complex), y.shape)
        if not np.isfinite(h).all():
            raise ValueError("invalid channel")
        z = (y * h.conj()).reshape(len(y), self.groups, self.group)
        partial = (z @ self.local.conj().T).real
        score = np.zeros((len(y), self.size))
        for j in range(self.groups):
            score += partial[:, j, self.index[:, j]]
        return score.argmax(axis=1)
