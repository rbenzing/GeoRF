# SPDX-License-Identifier: Apache-2.0
"""The Monte Carlo harness, the experiment registry and the command-line tools."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from math import erfc, sqrt
from pathlib import Path
from unittest import mock

import numpy as np

from georf import cli, phy
from georf.coding import nbldpc
from georf.experiments import __main__ as runner
from georf.experiments import harness, modem, outer_code, short_block
from georf.experiments.harness import block_error_rates


def coin(rng) -> str:
    """A picklable trial for the parallel counter."""
    return "heads" if rng.random() < 0.25 else "tails"


def scripted_frame(rng) -> str:
    """A trial that fails in every way a v6 frame can."""
    kinds = ("ok", "ok", "outer code did not converge", "CRC failed", "invalid length", "wrong payload")
    return kinds[int(rng.integers(len(kinds)))]


class HarnessTests(unittest.TestCase):
    def test_bpsk_matches_theory(self):
        # One real symbol per block: P = Q(sqrt(2 Es/N0)).
        book = np.array([[1.0 + 0j], [-1.0 + 0j]])
        rng = np.random.default_rng(1)
        point = block_error_rates({"bpsk": book}, 4.0, rng=rng, max_blocks=400_000)
        expected = 0.5 * erfc(sqrt(10**0.4))
        low, high = point["codes"]["bpsk"]["ci95"]
        self.assertTrue(low <= expected <= high, (low, expected, high))
        self.assertTrue(point["codes"]["bpsk"]["conclusive"])
        self.assertGreaterEqual(point["codes"]["bpsk"]["errors"], harness.MIN_ERRORS)

    def test_points_without_enough_errors_are_flagged(self):
        book = np.array([[4.0 + 0j] * 8, [-4.0 + 0j] * 8])
        point = block_error_rates({"strong": book}, 10.0, rng=np.random.default_rng(2), max_blocks=4000)
        self.assertEqual(point["blocks"], 4000)
        self.assertFalse(point["codes"]["strong"]["conclusive"])

    def test_error_count_stops_on_errors_or_budget(self):
        enough = harness.error_count(lambda i: i % 2 == 0, max_trials=1000, min_errors=10)
        self.assertEqual((enough["trials"], enough["errors"], enough["conclusive"]), (19, 10, True))
        short = harness.error_count(lambda i: i == 3, max_trials=50, min_errors=10)
        self.assertEqual((short["trials"], short["errors"], short["conclusive"]), (50, 1, False))
        self.assertAlmostEqual(short["rate"], 0.02)
        self.assertTrue(short["ci95"][0] < 0.02 < short["ci95"][1])

    def test_outcome_counts_do_not_depend_on_the_number_of_workers(self):
        inline = harness.outcome_counts(coin, 1050, seed=[7, 11], chunk=200, workers=0)
        self.assertEqual(sum(inline.values()), 1050)
        self.assertEqual(sorted(inline), ["heads", "tails"])
        self.assertTrue(200 < inline["heads"] < 330)
        self.assertEqual(harness.outcome_counts(coin, 1050, seed=[7, 11], chunk=200, workers=2), inline)
        self.assertNotEqual(harness.outcome_counts(coin, 1050, seed=[7, 12], chunk=200, workers=0), inline)
        self.assertEqual(harness.outcome_counts(coin, 0, seed=1, workers=0), {})

    def test_frame_outcomes_name_the_way_a_frame_failed(self):
        rng = np.random.default_rng(5)
        self.assertEqual(outer_code.frame_outcome("v6", 64, 6.0, rng), "ok")
        self.assertEqual(outer_code.frame_outcome("v6", 64, -9.0, rng), "outer code did not converge")
        self.assertEqual(outer_code.frame_outcome("v5", 64, -9.0, rng), "uncorrectable Reed-Solomon block")
        data = bytes(range(64))
        point = modem._frame_errors("v6", data, 10, seed=1, min_errors=1, max_frames=2)
        self.assertEqual(point["outcomes"], {"ok": 2})
        lost = modem._frame_errors("v6", data, -12, seed=1, min_errors=2, max_frames=2)
        self.assertEqual(sum(lost["outcomes"].values()), 2)
        self.assertNotIn("ok", lost["outcomes"])

    def test_block_outcomes_in_fading_that_the_receiver_knows(self):
        rng = np.random.default_rng(6)
        book = np.asarray(phy.profile("v6").book)
        ids = rng.integers(0, 256, 400)
        # Without noise to speak of, every codeword is the most likely one whatever its gain.
        scores = outer_code._observe(book, ids, 60.0, rng, fading=True)
        np.testing.assert_array_equal(scores.argmax(axis=1), ids)
        # The same noise stream is used with and without fading, so earlier results are unchanged.
        plain = outer_code._observe(book, ids, 0.0, np.random.default_rng(8))
        faded = outer_code._observe(book, ids, 0.0, np.random.default_rng(8), fading=True)
        self.assertEqual(plain.shape, faded.shape)
        self.assertLess((faded.argmax(axis=1) == ids).mean(), (plain.argmax(axis=1) == ids).mean())
        self.assertEqual(outer_code.block_outcome(64, 20.0, rng, fading=True), "ok")
        self.assertEqual(outer_code.block_outcome(64, -9.0, rng, fading=True), "outer code did not converge")
        self.assertEqual(outer_code.block_outcome(64, 0.0, rng), "ok")
        point = outer_code._fading_sweeps({260: (12.0,)}, {260: 4}, True, seed=1)["260"][0]
        self.assertEqual((point["blocks"], point["failed_blocks"], point["wrong_codewords"]), (4, 0, 0))
        self.assertIsNone(point["smallest_wrong_codeword_distance"])
        # Wrong codewords are counted apart from blocks that did not converge, with their distances.
        script = iter(
            (
                "ok",
                "wrong codeword at distance 7",
                "outer code did not converge",
                "wrong codeword at distance 5",
            )
        )
        with mock.patch.object(outer_code, "block_outcome", lambda *_args, **_options: next(script)):
            point = outer_code._fading_sweeps({260: (12.0,)}, {260: 4}, True, seed=1)["260"][0]
        self.assertEqual((point["failed_blocks"], point["wrong_codewords"]), (3, 2))
        self.assertEqual(point["smallest_wrong_codeword_distance"], 5)

    def test_low_weight_search_is_exhaustive_over_few_information_bytes(self):
        pairs = outer_code.low_weight_search(8)
        triples = outer_code.low_weight_search(8, triples=True)
        self.assertEqual((pairs["lightest_weight"], triples["lightest_weight"]), (8, 7))
        self.assertEqual(pairs["codewords_by_weight"]["8"], 1)
        for found in (pairs, triples):
            light = found["lightest_codeword"]
            self.assertEqual(len(light["positions"]), found["lightest_weight"])
            # The reported word is a codeword: its information part encodes to exactly it.
            word = bytearray(24)
            for position, value in zip(light["positions"], light["values"], strict=True):
                word[position] = value
            self.assertEqual(nbldpc.encode(bytes(word[:8])), bytes(word))
        # The lightest header codeword has three nonzero information bytes; the pair search cannot see it.
        self.assertEqual(sum(1 for position in triples["lightest_codeword"]["positions"] if position < 8), 3)
        self.assertEqual(outer_code.low_weight_search(260)["lightest_weight"], 5)

    def test_receiver_outcomes_and_floor_points(self):
        rng = np.random.default_rng(9)
        self.assertEqual(modem.receiver_outcome("v6", 64, 10.0, rng), "ok")
        self.assertEqual(modem.receiver_outcome("v6", 64, -15.0, rng), "preamble not acquired")
        outcomes = {modem.receiver_outcome("v6", 64, 10.0, rng, rayleigh=True) for _ in range(12)}
        self.assertIn("ok", outcomes)
        self.assertLessEqual(outcomes, {"ok", "preamble not acquired", "outer code did not converge"})
        point = modem.floor_point(scripted_frame, 600, seed=3, quick=True)
        counts = point["outcomes"]
        self.assertEqual(sum(counts.values()), 600)
        self.assertEqual(point["frame_errors"], 600 - counts["ok"])
        self.assertEqual(point["wrong_codeword_frames"], counts["CRC failed"] + counts["invalid length"])
        self.assertEqual(point["undetected_frames"], counts["wrong payload"])
        self.assertTrue(point["fer_ci95"][0] < point["fer"] < point["fer_ci95"][1])
        self.assertTrue(point["undetected_rate_ci95"][0] < counts["wrong payload"] / 600)
        clean = modem.floor_point(coin, 50, seed=3, quick=True)
        self.assertEqual((clean["wrong_codeword_frames"], clean["undetected_frames"]), (0, 0))
        self.assertEqual(clean["frame_errors"], 50)  # neither outcome of a coin is "ok"

    def test_paired_comparison_and_fading_models(self):
        books = short_block.reference_books()
        self.assertEqual({b.shape for b in books.values()}, {(256, 16)})
        for b in books.values():
            np.testing.assert_allclose(np.sum(abs(b) ** 2, axis=1), 16)
        rng = np.random.default_rng(3)
        for channel in harness.CHANNELS:
            point = block_error_rates(
                books, 0.0, rng=rng, channel=channel, reference="v4_labeled", max_blocks=2000, min_errors=5
            )
            pairs = point["discordant_reference_only_vs_other_only"]
            self.assertNotIn("v4_labeled", pairs)
            for name, (reference_only, other_only) in pairs.items():
                difference = point["codes"]["v4_labeled"]["errors"] - point["codes"][name]["errors"]
                self.assertEqual(reference_only - other_only, difference)
        with self.assertRaises(ValueError):
            block_error_rates(books, 0.0, rng=rng, channel="rician")
        with self.assertRaises(ValueError):
            block_error_rates({"a": np.ones((2, 3)), "b": np.ones((2, 4))}, 0.0, rng=rng)

    def test_block_fading_is_worse_than_independent_fading(self):
        book = {"v4": short_block.reference_books()["v4_labeled"]}
        rng = np.random.default_rng(4)
        iid = block_error_rates(book, 4.0, rng=rng, channel="rayleigh_iid", max_blocks=20000)
        block = block_error_rates(book, 4.0, rng=rng, channel="rayleigh_block", max_blocks=20000)
        self.assertGreater(block["codes"]["v4"]["bler"], 5 * iid["codes"]["v4"]["bler"])

    def test_confidence_interval(self):
        low, high = harness.ci95(0, 1000)
        self.assertEqual(low, 0.0)
        self.assertAlmostEqual(high, 1 - 0.025 ** (1 / 1000), places=6)


class RegistryTests(unittest.TestCase):
    def test_every_experiment_runs_in_quick_mode(self):
        for name in runner.EXPERIMENTS:
            with self.subTest(experiment=name):
                report = runner.run(name, quick=True)
                self.assertTrue(report["description"])
                json.dumps(report)  # must be serializable

    def test_quick_runs_never_write_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "results"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(runner.main(["run", "fir_identification", "--quick", "--out", str(out)]), 0)
            self.assertFalse(out.exists())
            with redirect_stdout(io.StringIO()):
                runner.main(["run", "fir_identification", "--out", str(out)])
            written = (out / "fir_identification.json").read_bytes()
            self.assertNotIn(b"\r", written)  # same bytes on every platform
            report = json.loads(written)
            self.assertEqual(report["experiment"], "fir_identification")
            self.assertIn("numpy", report["environment"])

    def test_custom_controls_are_valid_codes(self):
        from georf.coding.field import rank

        self.assertEqual(rank(short_block.custom_polar_39_9(), 2), 9)
        self.assertEqual(rank(short_block.custom_sparse_39_9(), 2), 9)

    def test_rates_and_fir_validation(self):
        self.assertAlmostEqual(modem.bits_per_symbol("v4"), 8 / 15)
        self.assertAlmostEqual(modem.bits_per_symbol("v5"), 8 / 15 * 223 / 255)
        self.assertAlmostEqual(modem.bits_per_symbol("v6"), 8 / 15 * 3 / 4)
        self.assertAlmostEqual(modem.bits_per_symbol("v1"), 8 / 39)
        self.assertLess(modem.fir_identification()["noiseless_max_error"], 1e-12)
        with self.assertRaises(ValueError):
            modem.fit_fir(np.zeros(10), np.zeros(12), 3)


class CliTests(unittest.TestCase):
    def run_cli(self, *argv) -> str:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            cli.main([str(a) for a in argv])
        return buffer.getvalue()

    def test_encode_decode_sigmf_and_raw(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "in.bin").write_bytes(b"command line payload")
            self.run_cli("encode", p / "in.bin", p / "capture")
            self.assertTrue((p / "capture.sigmf-meta").exists())
            self.run_cli("decode", p / "capture", p / "out.bin")
            self.assertEqual((p / "out.bin").read_bytes(), b"command line payload")
            with self.assertRaises(ValueError):
                self.run_cli("decode", "--profile", "v4", p / "capture", p / "wrong.bin")
            self.run_cli("encode", "--profile", "v2", "--raw", p / "in.bin", p / "legacy.iq")
            self.run_cli("decode", "--profile", "v2", "--raw", p / "legacy.iq", p / "legacy.bin")
            self.assertEqual((p / "legacy.bin").read_bytes(), b"command line payload")
            (p / "big.bin").write_bytes(bytes(phy.MAX_PAYLOAD + 1))
            with self.assertRaises(ValueError):
                self.run_cli("encode", p / "big.bin", p / "big")

    def test_profiles_listing(self):
        rows = json.loads(self.run_cli("profiles"))
        self.assertEqual([row["profile"] for row in rows], list(phy.PROFILE_NAMES))
        self.assertEqual([row["framing"] for row in rows[-2:]], ["ConcatenatedFraming", "LdpcFraming"])

    def test_secure_demo(self):
        result = json.loads(self.run_cli("secure-demo", "--profile", "v5"))
        self.assertEqual(result["handshake"], "PASS")
        self.assertEqual(result["replay"], "rejected")
        self.assertEqual(result["tamper"], "rejected")


if __name__ == "__main__":
    unittest.main()
