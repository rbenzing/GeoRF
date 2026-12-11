# SPDX-License-Identifier: Apache-2.0
"""Frozen byte codebooks of the wire profiles, decoders, bounds and reference codes."""

import hashlib
import unittest

import numpy as np
from scipy.integrate import quad

from georf.coding import bounds, labeling, reference_codes, selection, veronese
from georf.coding.decoders import FactorizedDecoder, ml_decode
from georf.coding.field import codebook
from georf.coding.glued import parent_code, prefix_labels
from georf.coding.label_profile import IDS, MULTIPLIERS
from georf.coding.modulation import chord_distance, geometry, pad_unit, psk, qpsk, union_bound


def sha256(array, dtype) -> str:
    return hashlib.sha256(np.ascontiguousarray(np.asarray(array).astype(dtype)).tobytes()).hexdigest()


class FrozenProfileTests(unittest.TestCase):
    """The label tables are the wire format. These digests must never change."""

    def test_label_table_digests(self):
        expected = {
            "v1": (
                veronese.byte_labels(),
                "89c1c6b63741c95528c041af6ddd3164200dd0511bbf129f9675909bcf789dae",
            ),
            "v2": (prefix_labels(), "9b2636bd9a826deb2b9186c658177663e28c9892f63d637f89f31b720ae826b0"),
            "v3": (selection.labels(), "5a71763e21c27c4c8ef195f4d944c5f20686d092e3715eb8ce7981a91b298ad8"),
            "v4": (labeling.labels(), "c02bc3b52b65829195f9b3808fbad03cd5bdd3825392fe969151d6dd87b223e4"),
        }
        for name, (labels, digest) in expected.items():
            with self.subTest(profile=name):
                self.assertEqual(sha256(labels, "<u1"), digest)
                self.assertFalse(labels.flags.writeable)
                self.assertEqual(len(np.unique(labels, axis=0)), 256)

    def test_v3_selection(self):
        ids = selection.selected_ids()
        self.assertEqual(len(set(ids)), 256)
        self.assertEqual(
            sha256(ids, "<u2"), "e4b545b83ddd20e71376d4db0e020b1c023642941ef30a01bd9eff4c47897c49"
        )
        w = selection.labels().reshape(-1, 5, 3)
        np.testing.assert_array_equal((w[:, :, 0] + w[:, :, 2] - 2 * w[:, :, 1]) % 5, 0)
        b = selection.book()
        np.testing.assert_array_equal(ml_decode(b, b), np.arange(256))
        g = geometry(b)
        self.assertAlmostEqual(g["min_squared_distance"], 15)
        self.assertEqual(g["nearest_pairs"], 22)

    def test_v4_profile(self):
        self.assertEqual(len(set(IDS)), 256)
        self.assertEqual(len(MULTIPLIERS), 15)
        self.assertTrue(all(m in (1, 2) for m in MULTIPLIERS))
        self.assertEqual(
            sha256((*MULTIPLIERS, *IDS), "<u2"),
            "6b16604e404f3dc496f7871d5b31d4b31b5ddb28b05cbf3fb658813d8ff2a45f",
        )
        b = labeling.book()
        np.testing.assert_allclose(abs(b), 1)
        np.testing.assert_array_equal(ml_decode(b, b), np.arange(256))

    def test_v4_distance_and_union_bound(self):
        new = geometry(labeling.book())
        self.assertAlmostEqual(new["min_squared_distance"], 16.909830056250527)
        self.assertEqual(new["nearest_pairs"], 6)
        self.assertLess(union_bound(labeling.book(), 2), union_bound(selection.book(), 2))

    def test_local_recovery_after_inverse_labeling(self):
        inverse = np.array([pow(m, -1, 5) for m in MULTIPLIERS])
        w = (labeling.labels() * inverse % 5).reshape(-1, 5, 3)
        coefficients = np.array([1, -2, 1])
        for j in range(3):
            others = [k for k in range(3) if k != j]
            recovered = -(w[:, :, others] @ coefficients[others]) * pow(int(coefficients[j]) % 5, -1, 5) % 5
            np.testing.assert_array_equal(recovered, w[:, :, j])

    def test_refinement_only_accepts_improving_feasible_swaps(self):
        w = parent_code().words * np.array(MULTIPLIERS) % 5
        new, history = labeling.refine(w, np.array(IDS), steps=1)
        self.assertEqual(len(set(new.tolist())), 256)
        d = chord_distance(w[new, None, :], w[None, new, :])[np.triu_indices(256, 1)]
        self.assertGreaterEqual(int(d.min()), labeling.FLOOR)
        self.assertTrue(all(x < 0 for x in history))


class DecoderTests(unittest.TestCase):
    def test_ml_decode_matches_brute_force_distance(self):
        rng = np.random.default_rng(5)
        book = rng.normal(size=(40, 6)) + 1j * rng.normal(size=(40, 6))
        h = rng.normal(size=(64, 6)) + 1j * rng.normal(size=(64, 6))
        ids = rng.integers(40, size=64)
        y = h * book[ids] + 0.3 * (rng.normal(size=h.shape) + 1j * rng.normal(size=h.shape))
        brute = np.array([np.argmin(np.sum(abs(y[i] - h[i] * book) ** 2, axis=1)) for i in range(64)])
        np.testing.assert_array_equal(ml_decode(y, book, h), brute)
        np.testing.assert_array_equal(ml_decode(book, book), np.arange(40))

    def test_factorized_equals_dense_on_ternary_fibers(self):
        rng = np.random.default_rng(19)
        for g in (veronese.generators()["nested_geometry"], veronese.scale_four()["nested_geometry_4d"]):
            labels = codebook(g, 3)[1]
            book = psk(3)[labels]
            n = g.shape[1]
            h = (rng.normal(size=(32, n)) + 1j * rng.normal(size=(32, n))) / np.sqrt(2)
            rx = (
                h * book[rng.integers(len(book), size=32)]
                + rng.normal(size=(32, n))
                + 1j * rng.normal(size=(32, n))
            )
            decoder = FactorizedDecoder(labels, psk(3), group=3)
            self.assertEqual(len(decoder.local), 9)
            np.testing.assert_array_equal(decoder.decode(rx, h), ml_decode(rx, book, h))

    def test_factorized_equals_dense_on_parent_and_v4(self):
        rng = np.random.default_rng(33)
        c = parent_code()
        h = rng.normal(size=(128, 15)) + 1j * rng.normal(size=(128, 15))
        noise = rng.normal(size=h.shape) + 1j * rng.normal(size=h.shape)
        y = h * c.book[rng.integers(len(c.book), size=128)] + noise
        np.testing.assert_array_equal(c.decode(y, h), ml_decode(y, c.book, h))
        self.assertEqual(c.decoder.products_per_block, 375)
        symbolwise = FactorizedDecoder(labeling.labels(), psk(5))
        self.assertEqual(symbolwise.products_per_block, 75)
        b = labeling.book()
        y = h * b[rng.integers(256, size=128)] + noise
        np.testing.assert_array_equal(symbolwise.decode(y, h), ml_decode(y, b, h))
        np.testing.assert_array_equal(symbolwise.decode(b), np.arange(256))

    def test_factorized_rejects_bad_input(self):
        decoder = FactorizedDecoder(labeling.labels(), psk(5))
        for bad in (np.zeros(14), np.zeros((1, 14)), np.full((1, 15), np.nan)):
            with self.assertRaises(ValueError):
                decoder.decode(bad)
        with self.assertRaises(ValueError):
            FactorizedDecoder(labeling.labels(), np.array([1, 2, 1, 1, 1]))
        with self.assertRaises(ValueError):
            FactorizedDecoder(labeling.labels(), psk(5), group=4)


class BoundsTests(unittest.TestCase):
    def test_griesmer(self):
        self.assertEqual(bounds.griesmer_distance(15, 5, 5), 10)
        self.assertEqual(bounds.griesmer_distance(39, 6, 3), 24)
        self.assertEqual(bounds.griesmer_distance(120, 8, 3), 78)
        self.assertEqual(bounds.griesmer_distance(32, 8, 2), 14)
        self.assertEqual(bounds.griesmer_length(3, 4, 2), 7)  # the [7, 3, 4] simplex code meets it

    def test_locality_bound(self):
        self.assertEqual(bounds.locality_distance(15, 5, 2), 9)
        self.assertEqual(bounds.locality_distance(39, 6, 2), 32)

    def test_shannon_limits(self):
        self.assertAlmostEqual(bounds.shannon_es_n0_db(8 / 15), -3.4943, places=3)
        self.assertAlmostEqual(bounds.shannon_eb_n0_db(8 / 15), -0.7643, places=3)
        self.assertAlmostEqual(bounds.shannon_es_n0_db(1.0), 0.0)

    def test_rayleigh_fading_limits(self):
        # The closed form against numerical integration of E[log2(1 + g x)], x exponential.
        for db in (-10.0, -3.0, 0.0, 10.0, 25.0):
            expected, _ = quad(lambda x, g=10 ** (db / 10): np.log2(1 + g * x) * np.exp(-x), 0, np.inf)
            self.assertAlmostEqual(bounds.rayleigh_ergodic_capacity(db), expected, places=6)
            # Fading costs capacity at every level (Jensen's inequality).
            self.assertLess(bounds.rayleigh_ergodic_capacity(db), np.log2(1 + 10 ** (db / 10)))
        for rate in (0.2, 0.4, 1.0, 3.0):
            needed = bounds.rayleigh_ergodic_es_n0_db(rate)
            self.assertAlmostEqual(bounds.rayleigh_ergodic_capacity(needed), rate, places=9)
            self.assertGreater(needed, bounds.shannon_es_n0_db(rate))
        self.assertAlmostEqual(bounds.rayleigh_outage(4.0, 4.0), 1 - np.exp(-1))
        self.assertAlmostEqual(bounds.rayleigh_outage(-3.0, 17.0), 0.01, delta=1e-4)
        values = [bounds.rayleigh_outage(-3.0, db) for db in (0, 5, 10, 20)]
        self.assertEqual(values, sorted(values, reverse=True))

    def test_normal_approximation(self):
        self.assertAlmostEqual(bounds.normal_approximation_bler(16, 8, 2.0), 1.39e-3, delta=2e-5)
        values = [bounds.normal_approximation_bler(16, 8, db) for db in (-4, -2, 0, 2, 4)]
        self.assertEqual(values, sorted(values, reverse=True))


class ReferenceCodeTests(unittest.TestCase):
    @staticmethod
    def spectrum(words):
        weights = np.count_nonzero(words[1:], axis=1)
        return int(weights.min()), int((weights == weights.min()).sum())

    def test_polar_with_nr_order_is_weak_under_ml(self):
        w = reference_codes.polar_nr_order()
        self.assertEqual(w.shape, (256, 32))
        self.assertEqual(len(np.unique(w, axis=0)), 256)
        self.assertEqual(self.spectrum(w), (8, 12))

    def test_nr_small_block_table(self):
        table = "".join(reference_codes.NR_SMALL_BLOCK_BASIS)
        self.assertEqual(len(table), 32 * 11)
        self.assertEqual(
            hashlib.sha256(table.encode()).hexdigest(),
            "67b0ff4c95a5c2470950804a180e11a0b09118bf4d7805be9e010be6e93b807d",
        )
        # Structural checks that do not depend on the digest. The first six
        # basis sequences span the first-order Reed-Muller code RM(1, 5), and
        # the minimum distances are the published ones: 16, 12 and 10.
        self.assertEqual(self.spectrum(reference_codes.nr_small_block(6)), (16, 62))
        published = {3: 16, 4: 16, 5: 16, 6: 16, 7: 12, 8: 12, 9: 12, 10: 12, 11: 10}
        for k, d in published.items():
            w = reference_codes.nr_small_block(k)
            self.assertEqual(len(np.unique(w, axis=0)), 2**k)
            self.assertEqual(self.spectrum(w)[0], d)
        for k in (2, 12):
            with self.assertRaises(ValueError):
                reference_codes.nr_small_block(k)

    def test_searched_code(self):
        w = reference_codes.searched_d12()
        self.assertEqual(len(np.unique(w, axis=0)), 256)
        self.assertEqual(self.spectrum(w), (12, 5))

    def test_reference_books_have_equal_energy(self):
        books = [qpsk(reference_codes.polar_nr_order()), pad_unit(labeling.book())]
        for b in books:
            np.testing.assert_allclose(np.linalg.norm(b, axis=1) ** 2, 16)
            np.testing.assert_array_equal(ml_decode(b, b), np.arange(256))
        self.assertAlmostEqual(geometry(books[0])["min_squared_distance"], 16)


if __name__ == "__main__":
    unittest.main()
