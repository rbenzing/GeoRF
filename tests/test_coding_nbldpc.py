# SPDX-License-Identifier: Apache-2.0
"""The LDPC outer code over GF(256): field tables, frozen construction, encoder and decoder."""

import hashlib
import unittest

import numpy as np

from georf.coding import gf256, nbldpc
from georf.coding.rs import ReedSolomon


def slow_multiply(a: int, b: int) -> int:
    """Carry-less multiplication reduced by the field polynomial; independent of the tables."""
    product = 0
    while b:
        if b & 1:
            product ^= a
        a <<= 1
        if a & 0x100:
            a ^= gf256.PRIMITIVE
        b >>= 1
    return product


def confident(word: bytes, error_rate: float = 1e-3) -> np.ndarray:
    """Log-likelihoods of a channel that delivers each byte of `word` and is wrong at `error_rate`.

    A wrong byte is equally likely to be any of the other 255 values.
    """
    scores = np.zeros((len(word), 256))
    weight = np.log((1 - error_rate) * 255 / error_rate)
    scores[np.arange(len(word)), np.frombuffer(word, dtype=np.uint8)] = weight
    return scores


class FieldTests(unittest.TestCase):
    def test_tables_match_polynomial_arithmetic(self):
        rng = np.random.default_rng(256)
        for a, b in rng.integers(0, 256, (2000, 2)).tolist():
            self.assertEqual(int(gf256.MUL[a, b]), slow_multiply(a, b))
        self.assertFalse(gf256.MUL[0].any() or gf256.MUL[:, 0].any())

    def test_inverses_and_generator(self):
        for a in range(1, 256):
            self.assertEqual(int(gf256.MUL[a, gf256.INV[a]]), 1)
        self.assertEqual(sorted(gf256.EXP[:255]), list(range(1, 256)))  # alpha is primitive
        self.assertEqual(gf256.EXP[:255], gf256.EXP[255:])

    def test_reed_solomon_still_uses_the_same_field(self):
        # Digest taken before the tables moved from rs.py to gf256.py.
        codeword = ReedSolomon(32).encode(bytes(range(223)))
        self.assertEqual(hashlib.sha256(codeword).hexdigest()[:16], "5d02d5a3dedac3f5")


class ConstructionTests(unittest.TestCase):
    def test_parity_count(self):
        self.assertEqual([nbldpc.checks(k) for k in (1, 47, 48, 49, 260, 1028)], [16, 16, 16, 17, 87, 343])
        self.assertEqual(nbldpc.RATE, 0.75)
        for bad in (0, -1, nbldpc.MAX_INFO + 1, 2.0, "8"):
            with self.assertRaises(ValueError):
                nbldpc.checks(bad)

    def test_structure(self):
        for k in (1, 20, 260, 1028):
            c = nbldpc.code(k)
            with self.subTest(k=k):
                self.assertEqual(c.placement.shape, (k, 3))
                self.assertTrue(all(len(set(row)) == 3 for row in c.placement.tolist()))
                load = np.bincount(c.placement.ravel(), minlength=c.m)
                self.assertLessEqual(load.max() - load.min(), 1)
                self.assertEqual(c.edges, 3 * k + 2 * c.m - 1)
                self.assertTrue(c.edge_coefficient.all())
                # Staircase: check c holds parity bytes c and c - 1, first in its row.
                self.assertEqual(c.edge_symbol[c.check_edges[:, 0]].tolist(), list(range(k, k + c.m)))
                self.assertEqual(c.edge_symbol[c.check_edges[1:, 1]].tolist(), list(range(k, k + c.m - 1)))
                # Coefficients within a check are distinct.
                for row in c.check_edges.tolist():
                    values = [int(c.edge_coefficient[e]) for e in row if e < c.edges]
                    self.assertEqual(len(values), len(set(values)))

    def test_long_code_has_no_two_bytes_sharing_two_checks(self):
        c = nbldpc.code(1028)
        incidence = np.zeros((c.k, c.m), dtype=np.int32)
        incidence[np.arange(c.k)[:, None], c.placement] = 1
        shared = incidence @ incidence.T
        np.fill_diagonal(shared, 0)
        self.assertEqual(shared.max(), 1)

    def test_frozen_codes(self):
        # (structure digest, digest of one codeword). Never update these: a
        # different code is a new wire profile.
        frozen = {
            4: ("684af217521fd126df9d67e1db9ccbbd62fec867aff4fd9324d20ef820969ae1",
                "f4fed7c61b4ea2537977bcc21ebdcae96cf1e732ca113ddd8594d01e71e61f37"),
            260: ("7719bdc9273c3cbae8fdb342afdaaedd86bf9185fb36c0b96307a54a1c59fe7a",
                  "0729612d9d6ac5cd80014893ccb8aa6ecedaa3f6d699d5e0193e3f87a50b443d"),
            1028: ("336b2f2465dea7e7a30414aded8683a77ce0047a52422586407ec5c45004ad85",
                   "27c606eabd9afe9c419acb18cc286df27152753653311bb872b9dfafe51e8158"),
        }  # fmt: skip
        for k, (structure, codeword) in frozen.items():
            c = nbldpc.code(k)
            packed = (
                c.placement.astype("<u2").tobytes()
                + c.edge_symbol.astype("<u2").tobytes()
                + c.edge_coefficient.tobytes()
            )
            self.assertEqual(hashlib.sha256(packed).hexdigest(), structure)
            message = bytes(i * 7 % 256 for i in range(k))
            self.assertEqual(hashlib.sha256(nbldpc.encode(message)).hexdigest(), codeword)


class EncoderTests(unittest.TestCase):
    def test_codewords_satisfy_every_check(self):
        rng = np.random.default_rng(87)
        for k in (1, 5, 47, 260):
            c = nbldpc.code(k)
            message = rng.integers(0, 256, k, dtype=np.uint8).tobytes()
            word = nbldpc.encode(message)
            self.assertEqual(len(word), k + nbldpc.checks(k))
            self.assertEqual(word[:k], message)
            # Recompute every check with scalar arithmetic that shares nothing with the encoder.
            sums = [0] * c.m
            check_of_edge = np.repeat(np.arange(c.m), (c.check_edges < c.edges).sum(axis=1))
            for edge in range(c.edges):
                term = slow_multiply(int(c.edge_coefficient[edge]), word[int(c.edge_symbol[edge])])
                sums[int(check_of_edge[edge])] ^= term
            self.assertFalse(any(sums))

    def test_code_is_linear(self):
        rng = np.random.default_rng(88)
        a, b = (rng.integers(0, 256, 260, dtype=np.uint8) for _ in range(2))
        both = np.frombuffer(nbldpc.encode((a ^ b).tobytes()), dtype=np.uint8)
        separate = np.frombuffer(nbldpc.encode(a.tobytes()), dtype=np.uint8) ^ np.frombuffer(
            nbldpc.encode(b.tobytes()), dtype=np.uint8
        )
        np.testing.assert_array_equal(both, separate)
        self.assertFalse(any(nbldpc.encode(bytes(260))))

    def test_known_light_codewords(self):
        # Found by experiments.outer_code.low_weight_search. They bound the minimum distance of
        # the 260-byte and 1 KiB payload codes at 5, and are a fact about the frozen codes.
        for k, (first, second, factor), support in (
            (260, (79, 235, 216), [79, 235, 278, 307, 341]),
            (1028, (170, 1012, 249), [170, 1012, 1141, 1293, 1337]),
        ):
            info = bytearray(k)
            info[first], info[second] = 1, factor
            word = np.frombuffer(nbldpc.encode(bytes(info)), dtype=np.uint8)
            self.assertEqual(np.flatnonzero(word).tolist(), support)

    def test_invalid_sizes_are_rejected(self):
        for bad in (b"", bytes(nbldpc.MAX_INFO + 1)):
            with self.assertRaises(ValueError):
                nbldpc.encode(bad)


class DecoderTests(unittest.TestCase):
    def test_clean_word_needs_no_iteration(self):
        message = bytes(range(200))
        self.assertEqual(nbldpc.decode(200, confident(nbldpc.encode(message)), max_iterations=1), message)

    def test_corrects_confident_wrong_bytes(self):
        rng = np.random.default_rng(89)
        message = rng.integers(0, 256, 260, dtype=np.uint8).tobytes()
        word = bytearray(nbldpc.encode(message))
        for position in rng.choice(len(word), 25, replace=False):
            word[position] ^= int(rng.integers(1, 256))
        self.assertNotEqual(bytes(word[:260]), message)
        self.assertEqual(nbldpc.decode(260, confident(bytes(word), error_rate=25 / len(word))), message)

    def test_erased_bytes_are_filled_in(self):
        rng = np.random.default_rng(90)
        message = rng.integers(0, 256, 260, dtype=np.uint8).tobytes()
        scores = confident(nbldpc.encode(message))
        scores[rng.choice(len(scores), 60, replace=False)] = 0.0  # no information about these bytes
        self.assertEqual(nbldpc.decode(260, scores), message)

    def test_soft_decoding_in_noise(self):
        # 256 orthogonal signals in unit-variance noise stand in for the inner codebook:
        # the log-likelihood of value x is the amplitude times the observation in dimension x.
        rng = np.random.default_rng(91)
        amplitude = 3.8  # about 7 bits of information per byte; the code needs 6
        message = rng.integers(0, 256, 260, dtype=np.uint8).tobytes()
        word = np.frombuffer(nbldpc.encode(message), dtype=np.uint8)
        observed = rng.normal(size=(len(word), 256))
        observed[np.arange(len(word)), word] += amplitude
        self.assertGreater(np.mean(observed.argmax(axis=1) != word), 0.1)  # one hard decision in six is wrong
        self.assertEqual(nbldpc.decode(260, amplitude * observed), message)

    def test_failure_is_reported(self):
        rng = np.random.default_rng(92)
        with self.assertRaisesRegex(ValueError, "did not converge"):
            nbldpc.decode(260, rng.normal(size=(260 + 87, 256)))

    def test_invalid_input_is_rejected(self):
        good = confident(nbldpc.encode(bytes(20)))
        bad = good.copy()
        bad[3, 7] = np.nan
        for scores in (good[:-1], good[:, :255], bad, good.ravel()):
            with self.assertRaises(ValueError):
                nbldpc.decode(20, scores)
        with self.assertRaises(ValueError):
            nbldpc.decode(0, good)


if __name__ == "__main__":
    unittest.main()
