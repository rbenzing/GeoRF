# SPDX-License-Identifier: Apache-2.0
"""Reed-Solomon outer code: correction up to parity/2, detection beyond it."""

import unittest

import numpy as np

from georf.coding.rs import ReedSolomon


class ReedSolomonTests(unittest.TestCase):
    def corrupt(self, rng, codeword, count):
        word = bytearray(codeword)
        for position in rng.choice(len(word), count, replace=False):
            word[position] ^= int(rng.integers(1, 256))
        return bytes(word)

    def test_systematic_and_clean_decode(self):
        rs = ReedSolomon(32)
        message = bytes(range(223))
        codeword = rs.encode(message)
        self.assertEqual(len(codeword), 255)
        self.assertEqual(codeword[:223], message)
        self.assertEqual(rs.decode(codeword), message)

    def test_corrects_up_to_half_the_parity(self):
        rng = np.random.default_rng(255)
        for parity in (2, 8, 32):
            rs = ReedSolomon(parity)
            for length in (1, 8, 100, 255 - parity):
                message = rng.bytes(length)
                codeword = rs.encode(message)
                for errors in range(parity // 2 + 1):
                    if errors > len(codeword):
                        continue
                    with self.subTest(parity=parity, length=length, errors=errors):
                        self.assertEqual(rs.decode(self.corrupt(rng, codeword, errors)), message)

    def test_too_many_errors_never_returns_the_original_silently(self):
        rng = np.random.default_rng(7)
        rs = ReedSolomon(32)
        message = rng.bytes(223)
        codeword = rs.encode(message)
        rejected = 0
        for _ in range(200):
            try:
                self.assertNotEqual(rs.decode(self.corrupt(rng, codeword, 17)), message)
            except ValueError:
                rejected += 1
        # Miscorrection needs the word to land within 16 of another codeword.
        self.assertGreaterEqual(rejected, 199)

    def test_parity_symbols_are_protected_too(self):
        rs = ReedSolomon(32)
        codeword = bytearray(rs.encode(b"header00"))
        for i in range(8, 24):
            codeword[i] ^= 0x5A
        self.assertEqual(rs.decode(bytes(codeword)), b"header00")

    def test_invalid_arguments(self):
        for parity in (0, 1, 3, 256, 2.0):
            with self.assertRaises(ValueError):
                ReedSolomon(parity)
        rs = ReedSolomon(32)
        for message in (b"", bytes(224)):
            with self.assertRaises(ValueError):
                rs.encode(message)
        for codeword in (bytes(32), bytes(256)):
            with self.assertRaises(ValueError):
                rs.decode(codeword)


if __name__ == "__main__":
    unittest.main()
