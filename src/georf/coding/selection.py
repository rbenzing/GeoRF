# SPDX-License-Identifier: Apache-2.0
"""Codeword selection (expurgation) for the profile v3 byte codebook.

256 of the 3125 parent words are kept by greedy farthest-point sampling. The
result is a nonlinear subcode; it keeps the parent fiber identities.
"""

from functools import lru_cache

import numpy as np

from .glued import parent_code
from .modulation import chord_distance


@lru_cache(maxsize=1)
def selected_ids() -> tuple[int, ...]:
    """Parent indices chosen by max-min distance; ties go to the lowest index."""
    words = parent_code().words
    nearest = np.full(len(words), np.iinfo(np.int64).max, dtype=np.int64)
    ids: list[int] = []
    idx = 0
    for _ in range(256):
        ids.append(idx)
        nearest = np.minimum(nearest, chord_distance(words, words[idx]))
        nearest[ids] = -1
        idx = int(nearest.argmax())
    return tuple(ids)


@lru_cache(maxsize=1)
def labels() -> np.ndarray:
    out = parent_code().words[list(selected_ids())]
    out.flags.writeable = False
    return out


@lru_cache(maxsize=1)
def book() -> np.ndarray:
    out = parent_code().const[labels()]
    out.flags.writeable = False
    return out
