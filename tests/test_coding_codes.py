# SPDX-License-Identifier: Apache-2.0
"""Algebraic properties of the code families: parameters, distance, recovery."""

import unittest
from itertools import product

import numpy as np

from georf.coding.field import codebook, distance, nullspace, rank, solve_erasures
from georf.coding.glued import (
    GluedCode,
    direct_sum_rs_control,
    independent_parent_generator,
    parent_code,
)
from georf.coding.rhec import RHEC, translate_message
from georf.coding.veronese import blowup, generators, recover_local, scale_four
from georf.coding.weyl import compose, weyl, weyl_grid


class VeroneseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gs = generators()

    def test_blowup_point_counts(self):
        for m in (2, 3, 4):
            _, t, image = blowup(3, m)
            self.assertEqual(len(t), 3 * (3**m - 1) // 2)
            self.assertEqual(len(np.unique(image, axis=0)), 3**m)
            self.assertEqual(sum(t == 0), (3**m - 1) // 2)
            self.assertEqual(len(np.unique(image[t != 0], axis=0)), sum(t != 0))

    def test_distances(self):
        self.assertEqual(distance(self.gs["nested_geometry"], 3)[0], 18)
        self.assertEqual(distance(self.gs["random_search"], 3)[0], 19)

    def test_four_dimensional_family(self):
        codes = scale_four()
        self.assertEqual(codes["nested_geometry_4d"].shape, (8, 120))
        self.assertEqual(distance(codes["nested_geometry_4d"], 3)[0], 48)
        self.assertEqual(distance(codes["random_search_4d"], 3)[0], 64)

    def test_all_single_erasures(self):
        _, w = codebook(self.gs["nested_geometry"], 3)
        self.assertTrue(np.all(w.reshape(-1, 13, 3).sum(axis=2) % 3 == 0))
        for j in range(39):
            x = w.copy()
            start = j // 3 * 3
            helpers = [k for k in range(start, start + 3) if k != j]
            x[:, j] = -x[:, helpers].sum(axis=1) % 3
            np.testing.assert_array_equal(x, w)
        for row in w[::73]:
            for j in range(39):
                x = row.copy()
                x[j] = -1
                np.testing.assert_array_equal(recover_local(x), row)

    def test_fiber_identity_holds_for_every_message(self):
        for a, b in product(range(3), repeat=2):
            self.assertEqual(sum((a + b * t) % 3 for t in range(3)) % 3, 0)

    def test_global_erasure_solve(self):
        g = self.gs["nested_geometry"]
        w = codebook(g, 3)[1][42]
        x = w.copy()
        x[:17] = -1
        np.testing.assert_array_equal(solve_erasures(g, x, 3), w)
        self.assertIsNone(solve_erasures(g, np.full(39, -1), 3))
        x = w.copy()
        x[0] = (x[0] + 1) % 3
        with self.assertRaises(ValueError):
            solve_erasures(g, x, 3)

    def test_noninjective_generator_rejected(self):
        with self.assertRaises(ValueError):
            codebook(np.array([[1, 2, 0], [2, 1, 0]]), 3)


class FieldTests(unittest.TestCase):
    def test_nullspace_is_the_kernel(self):
        rng = np.random.default_rng(4)
        for q in (3, 5, 7):
            h = rng.integers(0, q, (3, 8))
            basis = nullspace(h, q)
            self.assertTrue(np.all(h @ basis.T % q == 0))
            self.assertEqual(rank(basis, q) + rank(h, q), 8)


class RHECTests(unittest.TestCase):
    def test_exact_small_distance(self):
        for affine, expected in [(False, 12), (True, 8)]:
            c = RHEC(5, 2, affine=affine)
            g = c.generator()
            self.assertEqual(rank(g, 5), c.k)
            self.assertEqual(distance(g, 5)[0], expected)
            self.assertEqual(c.d_lower, expected)

    def test_large_example_parameters_and_witness(self):
        c = RHEC(7, 6)
        self.assertEqual((c.n, c.k, c.d_lower), (137256, 62, 72030))
        self.assertEqual(RHEC(7, 6, affine=True).d_lower, 57624)
        # Minimum-weight witness B = a0 (a1 - a0)(a1 - 2 a0), A = 0.
        witness = np.zeros(c.k, dtype=int)
        idx = {e: i + len(c.exponents[0]) for i, e in enumerate(c.exponents[1])}
        for e, coefficient in [((1, 2, 0, 0, 0, 0), 1), ((2, 1, 0, 0, 0, 0), -3), ((3, 0, 0, 0, 0, 0), 2)]:
            witness[idx[e]] = coefficient % 7
        self.assertEqual(np.count_nonzero(c.evaluate(witness)), c.d_lower)

    def test_matrix_product_form(self):
        for affine in (False, True):
            c = RHEC(5, 2, affine=affine)
            msg = np.random.default_rng(8).integers(0, 5, c.k)
            blocks = []
            offset = 0
            for exps in c.exponents:
                blocks.append(
                    [
                        sum(
                            int(msg[offset + i]) * np.prod([int(a) ** d for a, d in zip(pt, e, strict=True)])
                            for i, e in enumerate(exps)
                        )
                        % 5
                        for pt in c.points()
                    ]
                )
                offset += len(exps)
            vandermonde = np.array([[t**j % 5 for t in range(5)] for j in range(c.r + 1)])
            np.testing.assert_array_equal(np.array(blocks).T @ vandermonde % 5, c.evaluate(msg))

    def test_disjoint_fiber_helpers(self):
        c = RHEC(7, 3, affine=True)
        w = c.evaluate(np.arange(c.k) % 7)
        for t in range(7):
            helpers = [x for x in range(7) if x != t]
            for i in range(0, 6, 2):
                u, v = helpers[i : i + 2]
                for row in w:
                    self.assertEqual(c.recover_fiber(t, [(u, row[u]), (v, row[v])]), row[t])

    def test_unknown_weyl_element_is_ambiguous(self):
        c = RHEC(5, 2, affine=True)
        zero = np.zeros(c.k, dtype=int)
        g = (np.array([0]), np.array([1]), 0)
        other = translate_message(c, zero, *g)
        self.assertTrue(np.any(other))
        np.testing.assert_allclose(
            weyl_grid(c.phase(zero).reshape(5, 5), *g, 5), c.phase(other).reshape(5, 5)
        )

    def test_covariance_and_composition(self):
        c = RHEC(7, 3, affine=True)
        rng = np.random.default_rng(12)
        for _ in range(12):
            msg = rng.integers(0, 7, c.k)
            s = c.phase(msg).reshape(7, 7, 7)
            g = (rng.integers(0, 7, 2), rng.integers(0, 7, 2), int(rng.integers(0, 7)))
            h = (rng.integers(0, 7, 2), rng.integers(0, 7, 2), int(rng.integers(0, 7)))
            np.testing.assert_allclose(
                weyl_grid(s, *g, 7), c.phase(translate_message(c, msg, *g)).reshape(s.shape)
            )
            np.testing.assert_allclose(
                weyl_grid(weyl_grid(s, *h, 7), *g, 7), weyl_grid(s, *compose(g, h, 7), 7)
            )

    def test_projective_action_rejected(self):
        c = RHEC(5, 2)
        with self.assertRaises(ValueError):
            translate_message(c, np.zeros(c.k, dtype=int), [0], [0], 0)

    def test_invalid_parameters(self):
        for args in [(4, 2), (5, 1), (5, 2, 3, 1), (9, 2)]:
            with self.assertRaises(ValueError):
                RHEC(*args)


class WeylTests(unittest.TestCase):
    def test_composition_law(self):
        x = np.arange(5) + 1j * np.arange(5)[::-1]
        g, h = (2, 3, 1), (4, 2, 2)
        np.testing.assert_allclose(weyl(weyl(x, *h), *g), weyl(x, *compose(g, h, 5)), atol=1e-12)
        self.assertNotEqual(compose(g, h, 5), compose(h, g, 5))

    def test_unitary(self):
        x = np.random.default_rng(1).normal(size=15) + 0j
        self.assertAlmostEqual(np.linalg.norm(weyl(x, 4, -2, 3)), np.linalg.norm(x))
        with self.assertRaises(ValueError):
            weyl(np.array(1.0), 0, 0)


class GluedCodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = parent_code()

    def test_parent_generator_matches_matrix_product_form(self):
        np.testing.assert_array_equal(independent_parent_generator(), RHEC(5, 2).generator())

    def test_constraint_and_invariants(self):
        c = self.c
        self.assertTrue(np.all(c.H @ c.basis.T % 5 == 0))
        self.assertEqual((c.n, c.k, c.invariants()["d"]), (15, 5, 6))
        self.assertEqual(GluedCode(tuple(range(5))).invariants()["d"], 12)

    def test_every_maximal_erasure_pattern_is_correctable(self):
        # d - 1 = 5 erasures: any 10 surviving columns must have full rank.
        from itertools import combinations

        for removed in combinations(range(15), 5):
            keep = [i for i in range(15) if i not in removed]
            self.assertEqual(rank(self.c.G[:, keep], 5), 5)

    def test_all_local_erasures(self):
        c = self.c
        w = c.words.reshape(-1, 5, 3)
        np.testing.assert_array_equal((2 * w[:, :, 1] - w[:, :, 0]) % 5, w[:, :, 2])
        np.testing.assert_array_equal((2 * w[:, :, 1] - w[:, :, 2]) % 5, w[:, :, 0])
        np.testing.assert_array_equal((3 * (w[:, :, 0] + w[:, :, 2])) % 5, w[:, :, 1])
        for row in c.words[::101]:
            for j in range(c.n):
                z = row.copy()
                z[j] = -1
                np.testing.assert_array_equal(c.recover(z), row)
        self.assertIsNone(c.recover(np.full(c.n, -1)))

    def test_recovery_rejects_noninteger_input(self):
        for invalid in (np.full(15, 0.5), np.full(15, np.nan), np.full(15, 2**63, dtype=np.uint64)):
            with self.assertRaises(ValueError):
                self.c.recover(invalid)

    def test_direct_sum_control_is_weak(self):
        self.assertEqual(distance(direct_sum_rs_control(15, 5), 5)[0], 4)


if __name__ == "__main__":
    unittest.main()
