# SPDX-License-Identifier: Apache-2.0
"""Low-density parity-check codes over GF(256) with a staircase parity part.

The outer code of wire profile v6. A block of k information bytes gets
m = checks(k) parity bytes, and the codeword is the information followed by the
parity. The parity-check matrix is H = [A | T] over the field in `gf256`:

* T is lower bidiagonal. Check c holds parity bytes c and c - 1, so the parity
  is computed in one pass and encoding takes time linear in k. This is the
  structure of an irregular repeat-accumulate code.
* A has three nonzero entries per column. The three checks of each information
  byte are chosen by progressive edge growth: the first is a check with the
  fewest information bytes so far, and each further one is a check as far from
  those already chosen as the graph built so far allows. With two checks per
  byte the code has codewords of weight four and a measured error floor; see
  ADR-0008.
* The entry for the t-th byte of check c, counting its own parity byte, the
  previous parity byte and then its information bytes in order, is
  alpha^(37 t + 11 c).

Everything above, including the order in which ties are broken, is part of the
wire format. `tests/test_coding_nbldpc.py` pins the result with digests.

Decoding is sum-product on probability vectors over the 256 field elements. A
check is a convolution over the additive group of the field, which is (Z_2)^8,
so it becomes a product after a Walsh-Hadamard transform.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.linalg import hadamard

from .gf256 import EXP, INV, MUL

CHECKS_PER_INFO = 3
INFO_PER_CHECK = 9
RATE = INFO_PER_CHECK / (INFO_PER_CHECK + CHECKS_PER_INFO)  # of long blocks: 3/4
MIN_CHECKS = 16  # short blocks get a lower rate, which they need
MAX_INFO = 4096
MAX_ITERATIONS = 40

_FLOOR = 1e-12  # smallest probability a check may send; keeps products away from zero
_HADAMARD = hadamard(256).astype(float)
_TIE_BREAK = 2654435761  # multiplicative hash; fixes the order in which equal candidates are taken
_NOT_CONVERGED = "outer code did not converge"


def checks(k: int) -> int:
    """Parity bytes of a block with k information bytes."""
    if type(k) is not int or not 1 <= k <= MAX_INFO:
        raise ValueError("block size outside 1..MAX_INFO")
    return max(MIN_CHECKS, -(-CHECKS_PER_INFO * k // INFO_PER_CHECK))


@dataclass(frozen=True, eq=False)
class Code:
    """One code of the family, as index arrays over its E nonzero entries ("edges").

    Index E in `check_edges` and `symbol_edges` is padding for rows that are
    shorter than the widest one.
    """

    k: int
    m: int
    placement: np.ndarray  # (k, 3): the checks of each information byte
    edge_symbol: np.ndarray  # (E,)
    edge_coefficient: np.ndarray  # (E,) nonzero field elements
    check_edges: np.ndarray  # (m, widest check)
    symbol_edges: np.ndarray  # (k + m, 3)
    to_check: np.ndarray  # (E, 256): y -> y / h, turns P(x) into P(h x = y)
    from_check: np.ndarray  # (E, 256): x -> h x, the way back

    @property
    def n(self) -> int:
        return self.k + self.m

    @property
    def edges(self) -> int:
        return len(self.edge_symbol)


def _distances(neighbours: np.ndarray, starts: list[int]) -> np.ndarray:
    """Breadth-first distance of every check from the nearest of `starts`.

    Two checks are adjacent when they share a byte. All checks are reachable,
    because the staircase joins each one to the next.
    """
    distance = np.full(len(neighbours), -1)
    distance[starts] = 0
    frontier = np.array(starts)
    step = 0
    while frontier.size:
        step += 1
        reached = neighbours[frontier].ravel()
        reached = reached[reached >= 0]
        frontier = np.unique(reached[distance[reached] < 0])
        distance[frontier] = step
    return distance


def _place(k: int, m: int) -> np.ndarray:
    """Progressive edge growth of the information part on top of the parity staircase."""
    limit = -(-CHECKS_PER_INFO * k // m)  # most information bytes any check should hold
    order = (np.arange(m, dtype=np.uint64) * np.uint64(_TIE_BREAK)) % np.uint64(2**32)
    neighbours = np.full((m, (CHECKS_PER_INFO - 1) * (limit + 1) + 2), -1)
    used = np.zeros(m, dtype=int)

    def join(a: int, b: int) -> None:
        nonlocal neighbours
        for x, y in ((a, b), (b, a)):
            if used[x] == neighbours.shape[1]:
                neighbours = np.pad(neighbours, ((0, 0), (0, 4)), constant_values=-1)
            neighbours[x, used[x]] = y
            used[x] += 1

    for c in range(m - 1):
        join(c, c + 1)
    load = np.zeros(m, dtype=int)
    placement = np.zeros((k, CHECKS_PER_INFO), dtype=int)
    for i in range(k):
        chosen = [int(np.lexsort((order, load))[0])]
        while len(chosen) < CHECKS_PER_INFO:
            distance = _distances(neighbours, chosen)
            allowed = load < limit
            allowed[chosen] = False
            if not allowed.any():
                allowed[:] = True
                allowed[chosen] = False
            candidates = np.flatnonzero(allowed)
            keys = (order[candidates], load[candidates], -distance[candidates])
            chosen.append(int(candidates[np.lexsort(keys)[0]]))
        placement[i] = chosen
        load[chosen] += 1
        for a in range(CHECKS_PER_INFO):
            for b in range(a + 1, CHECKS_PER_INFO):
                join(chosen[a], chosen[b])
    return placement


@lru_cache(maxsize=16)
def code(k: int) -> Code:
    """The code for blocks of k information bytes. Deterministic; cached."""
    m = checks(k)
    placement = _place(k, m)
    rows: list[list[int]] = [[k + c, k + c - 1] if c else [k] for c in range(m)]
    for i, chosen in enumerate(placement.tolist()):
        for check in chosen:
            rows[check].append(i)
    edge_symbol = np.array([symbol for row in rows for symbol in row])
    exponents = [(37 * t + 11 * c) % 255 for c, row in enumerate(rows) for t in range(len(row))]
    edge_coefficient = np.array(EXP, dtype=np.uint8)[exponents]
    total = len(edge_symbol)
    check_edges = np.full((m, max(len(row) for row in rows)), total)
    symbol_edges = np.full((k + m, CHECKS_PER_INFO), total)
    filled = np.zeros(k + m, dtype=int)
    edge = 0
    for c, row in enumerate(rows):
        for t, symbol in enumerate(row):
            check_edges[c, t] = edge
            symbol_edges[symbol, filled[symbol]] = edge
            filled[symbol] += 1
            edge += 1
    arrays = (placement, edge_symbol, edge_coefficient, check_edges, symbol_edges)
    to_check, from_check = MUL[INV[edge_coefficient]], MUL[edge_coefficient]
    for array in (*arrays, to_check, from_check):
        array.flags.writeable = False
    return Code(k, m, *arrays, to_check, from_check)


def _syndrome(c: Code, word: np.ndarray) -> np.ndarray:
    products = np.append(MUL[c.edge_coefficient, word[c.edge_symbol]], np.uint8(0))
    return np.bitwise_xor.reduce(products[c.check_edges], axis=1)


def encode(info: bytes) -> bytes:
    """Return the codeword: the information bytes followed by checks(len(info)) parity bytes."""
    c = code(len(info))
    word = np.zeros(c.n, dtype=np.uint8)
    word[: c.k] = np.frombuffer(info, dtype=np.uint8)
    partial = _syndrome(c, word).tolist()  # information part of every check
    own = c.edge_coefficient[c.check_edges[:, 0]].tolist()
    previous = [0, *c.edge_coefficient[c.check_edges[1:, 1]].tolist()]
    parity = 0
    for check in range(c.m):
        parity = int(MUL[INV[own[check]], partial[check] ^ int(MUL[previous[check], parity])])
        word[c.k + check] = parity
    return word.tobytes()


def decode(k: int, log_likelihood, max_iterations: int = MAX_ITERATIONS) -> bytes:
    """Recover k information bytes from per-byte log-likelihoods, or raise ValueError.

    `log_likelihood[v, x]` is log P(observation of byte v | byte v = x) up to a
    constant per row; its shape is (k + checks(k), 256). The result always
    satisfies every check; whether it is the transmitted word is for the
    frame's CRC to say.
    """
    c = code(k)
    scores = np.asarray(log_likelihood, dtype=float)
    if scores.shape != (c.n, 256) or not np.isfinite(scores).all():
        raise ValueError("invalid likelihoods")
    channel = np.exp(scores - scores.max(axis=1, keepdims=True))
    channel /= channel.sum(axis=1, keepdims=True)
    word = channel.argmax(axis=1).astype(np.uint8)
    to_checks = channel[c.edge_symbol]
    real = c.check_edges < c.edges
    present = c.symbol_edges < c.edges  # parity bytes are in two checks, the last one in one
    one = np.ones((1, 256))
    for _ in range(max_iterations):
        if not _syndrome(c, word).any():
            return word[:k].tobytes()
        spectrum = np.take_along_axis(to_checks, c.to_check, axis=1) @ _HADAMARD
        rows = np.concatenate((spectrum, one))[c.check_edges]
        before = np.cumprod(rows, axis=1)
        after = np.cumprod(rows[:, ::-1], axis=1)[:, ::-1]
        others = np.empty_like(rows)  # product over the other bytes of the check
        others[:, 0] = after[:, 1]
        others[:, -1] = before[:, -2]
        others[:, 1:-1] = before[:, :-2] * after[:, 2:]
        spectrum = np.empty_like(spectrum)
        spectrum[c.check_edges[real]] = others[real]
        from_checks = np.maximum(spectrum @ _HADAMARD / 256, _FLOOR)
        from_checks = np.take_along_axis(from_checks, c.from_check, axis=1)
        from_checks /= from_checks.sum(axis=1, keepdims=True)
        incoming = np.concatenate((from_checks, one))[c.symbol_edges]
        word = (channel * incoming.prod(axis=1)).argmax(axis=1).astype(np.uint8)
        to_checks = np.empty_like(from_checks)
        for slot in range(CHECKS_PER_INFO):
            others = channel.copy()  # channel times the messages from the other checks
            for other in range(CHECKS_PER_INFO):
                if other != slot:
                    others *= incoming[:, other]
            to_checks[c.symbol_edges[present[:, slot], slot]] = others[present[:, slot]]
        to_checks /= to_checks.sum(axis=1, keepdims=True)
    if _syndrome(c, word).any():
        raise ValueError(_NOT_CONVERGED)
    return word[:k].tobytes()
