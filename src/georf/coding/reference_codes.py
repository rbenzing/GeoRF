# SPDX-License-Identifier: Apache-2.0
"""Binary [32, 8] reference codes for the 8-bit, 16-slot comparisons.

Three references, in increasing strength under exhaustive ML decoding:

* `polar_nr_order` - an N = 32, K = 8 polar code that uses the reliability
  order of 3GPP TS 38.212. It is NOT a 5G NR configuration: NR uses polar
  coding only from 12 payload bits upward, always with a CRC. Minimum distance 8.
* `nr_small_block` - the (32, K) block code that NR actually specifies for 3 to
  11 bits, TS 38.212 clause 5.3.3.3.
* `searched_d12` - a [32, 8, 12] code with five minimum-weight words, found by
  computer search for this project. Tables of best-known codes list d = 13.
"""

import numpy as np

# TS 38.212 Table 5.3.1.2-1 restricted to indices below 32, least reliable first.
NR_POLAR_RELIABILITY_32 = (
    0, 1, 2, 4, 8, 16, 3, 5, 9, 6, 17, 10, 18, 12, 20, 24,
    7, 11, 19, 13, 14, 21, 26, 25, 22, 28, 15, 23, 27, 29, 30, 31,
)  # fmt: skip

# TS 38.212 Table 5.3.3.3-1, basis sequences M_{i,0} .. M_{i,10} for i = 0 .. 31.
# Checked bit for bit against ETSI TS 138 212 V15.2.0 and V18.8.0 and against two
# independent open-source implementations (2026-12-07).
NR_SMALL_BLOCK_BASIS = (
    "11000000001", "11100000011", "10010010111", "10110000101",
    "11110001001", "11001011101", "10101010111", "10011001101",
    "11011001011", "10111010011", "10100111011", "11100110101",
    "10010101111", "11010101011", "10001101001", "11001111011",
    "11101110010", "10011100100", "11011111000", "10000110000",
    "10100010001", "11010000011", "10001001101", "11101000111",
    "11111011110", "11000111001", "10110100110", "11110101110",
    "10101110100", "10111111100", "11111111111", "10000000000",
)  # fmt: skip

# Generator rows of the searched [32, 8, 12] code; bit 31 is coordinate 0.
SEARCHED_D12_ROWS = (
    0x805F5A90, 0x40912BC6, 0x2018D5DC, 0x104BE13D,
    0x08649E8B, 0x04AF8951, 0x0296963E, 0x0175E6F4,
)  # fmt: skip


def _message_bits(k: int) -> np.ndarray:
    """All 2**k messages as rows of bits, most significant bit first."""
    return (np.arange(2**k)[:, None] >> np.arange(k - 1, -1, -1)) & 1


def polar_nr_order() -> np.ndarray:
    """Codewords of the N = 32, K = 8 polar code on the eight most reliable rows."""
    kernel = np.array([[1, 0], [1, 1]], dtype=np.uint8)
    g = np.array([[1]], dtype=np.uint8)
    for _ in range(5):
        g = np.kron(g, kernel)
    return (_message_bits(8) @ g[sorted(NR_POLAR_RELIABILITY_32[-8:])]) % 2


def nr_small_block(k: int = 8) -> np.ndarray:
    """Codewords d_i = sum_{j<k} c_j M_{i,j} mod 2 of the NR (32, k) code, 3 <= k <= 11."""
    if not 3 <= k <= 11:
        raise ValueError("TS 38.212 clause 5.3.3.3 covers 3 to 11 bits")
    basis = np.array([[int(bit) for bit in row] for row in NR_SMALL_BLOCK_BASIS], dtype=np.uint8)
    return (_message_bits(k) @ basis[:, :k].T) % 2


def searched_d12() -> np.ndarray:
    rows = np.array(SEARCHED_D12_ROWS, dtype=np.uint64)
    g = ((rows[:, None] >> np.arange(31, -1, -1, dtype=np.uint64)) & 1).astype(np.uint8)
    return (_message_bits(8) @ g) % 2
