# SPDX-License-Identifier: Apache-2.0
"""Pulse, channel simulator, IQ files and the finite delay-Doppler toy model."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from georf import phy
from georf.coding.decoders import ml_decode
from georf.coding.glued import parent_code
from georf.coding.weyl import weyl
from georf.phy import iqfile
from georf.phy.channel import fractional_delay, multipath, rayleigh_taps, resample, simulate
from georf.phy.delay_doppler import acquire_shift, cyclic_channel, estimate, pilot, unitary
from georf.phy.pulse import SPS, cubic_sample, rrc


class PulseTests(unittest.TestCase):
    def test_rrc_is_unit_energy_symmetric_and_nearly_nyquist(self):
        h = rrc()
        self.assertEqual(len(h), 33)
        self.assertAlmostEqual(float(h @ h), 1.0)
        np.testing.assert_allclose(h, h[::-1])
        g = np.convolve(h, h)
        centre = len(g) // 2
        isi = np.delete(g[centre % SPS :: SPS], centre // SPS)
        self.assertLess(10 * np.log10(np.sum(isi**2) / g[centre] ** 2), -35)

    def test_waveform_is_not_constant_envelope(self):
        # PSK symbols have constant modulus; the filtered waveform does not (finding B2).
        waveform = phy.encode(bytes(range(256)), "v2")[64:-64]
        power = np.abs(waveform) ** 2
        self.assertGreater(10 * np.log10(power.max() / power.mean()), 3.0)
        np.testing.assert_allclose(np.abs(phy.profile("v2").book), 1.0)

    def test_cubic_interpolation(self):
        x = np.sin(0.2 * np.arange(40)) + 0j
        t = np.array([5.0, 10.3, 20.75])
        np.testing.assert_allclose(cubic_sample(x, t), np.sin(0.2 * t), atol=2e-4)


class ChannelTests(unittest.TestCase):
    def test_es_n0_is_defined_at_the_matched_filter(self):
        # Finding B3: the knob is Es/N0, and the per-sample SNR is 10*log10(SPS) lower.
        silent = simulate(np.zeros(200_000), 10.0, delay=0, seed=1)
        self.assertAlmostEqual(np.var(silent), 10 ** (-1.0), delta=2e-3)
        waveform = phy.encode(bytes(range(256)), "v2")
        sample_snr = 10 * np.log10(np.mean(np.abs(waveform[64:-64]) ** 2) / 10 ** (-1.0))
        self.assertAlmostEqual(sample_snr, 10.0 - 10 * np.log10(SPS), delta=0.1)

    def test_default_path_is_reproducible(self):
        x = np.ones(8, dtype=complex)
        a, b = simulate(x, 20, seed=5), simulate(x, 20, seed=5)
        np.testing.assert_array_equal(a, b)
        self.assertEqual(len(a), 17 + 8 + 32)

    def test_fractional_delay_and_resampling(self):
        tone = np.exp(2j * np.pi * 0.05 * np.arange(400)) * np.hanning(400)
        delayed = fractional_delay(tone, 2.5)[:400]
        reference = np.exp(2j * np.pi * 0.05 * (np.arange(400) - 2.5)) * np.interp(
            np.arange(400) - 2.5, np.arange(400), np.hanning(400)
        )
        np.testing.assert_allclose(delayed[50:350], reference[50:350], atol=2e-3)
        fast = resample(tone, 1000.0)
        self.assertAlmostEqual(abs(fast[200] - tone[200] * np.exp(2j * np.pi * 0.05 * 0.2)), 0, delta=5e-3)
        with self.assertRaises(ValueError):
            fractional_delay(tone, -1.0)

    def test_multipath_and_rayleigh_profile(self):
        x = np.zeros(64, dtype=complex)
        x[10] = 1
        y = multipath(x, [(0, 1.0), (4, 0.5j)])
        self.assertAlmostEqual(y[10], 1.0, places=6)
        self.assertAlmostEqual(y[14], 0.5j, places=6)
        rng = np.random.default_rng(3)
        power = np.mean(
            [
                sum(abs(g) ** 2 for _, g, _ in rayleigh_taps([0, 2.5, 6], [0, -3, -9], rng))
                for _ in range(4000)
            ]
        )
        self.assertAlmostEqual(power, 1.0, delta=0.05)
        taps = rayleigh_taps([0, 1], [0, 0], rng, max_doppler=1e-4)
        self.assertTrue(all(abs(f) <= 1e-4 for _, _, f in taps))

    def test_block_fading_and_echo_are_survivable_at_high_snr(self):
        data = bytes(range(200))
        waveform = phy.encode(data, "v5")
        self.assertEqual(phy.decode(simulate(waveform, 30, seed=2, rayleigh=True), "v5"), data)
        echo = simulate(waveform, 23, seed=2, taps=[(0, 1.0), (1.5, 0.3 * np.exp(1j))])
        self.assertEqual(phy.decode(echo, "v5"), data)


class IqFileTests(unittest.TestCase):
    def test_raw_round_trip_and_size_check(self):
        limit = phy.profile("v1").max_samples
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "frame.iq"
            iqfile.save_raw(path, phy.encode(b"file exchange", "v1"))
            self.assertEqual(phy.decode(iqfile.load_raw(path, limit), "v1"), b"file exchange")
            path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                iqfile.load_raw(path, limit)
            path.write_bytes(bytes(64))
            with self.assertRaises(ValueError):
                iqfile.load_raw(path, 4)

    def test_sigmf_recording(self):
        limit = phy.profile(phy.DEFAULT_PROFILE).max_samples
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "capture"
            data_path, meta_path = iqfile.write_recording(
                base, phy.encode(b"hello"), profile=phy.DEFAULT_PROFILE
            )
            self.assertEqual(data_path.name, "capture.sigmf-data")
            metadata = json.loads(meta_path.read_text())
            self.assertEqual(set(metadata), {"global", "captures", "annotations"})
            self.assertEqual(metadata["global"]["core:datatype"], "cf32_le")
            self.assertIn("core:version", metadata["global"])
            self.assertEqual(metadata["captures"][0]["core:sample_start"], 0)
            self.assertEqual(metadata["annotations"][0]["core:sample_start"], 0)
            samples, read_back = iqfile.read_recording(base, limit)
            self.assertEqual(read_back["global"]["georf:profile"], phy.DEFAULT_PROFILE)
            self.assertEqual(phy.decode(samples), b"hello")
            with self.assertRaises(FileExistsError):
                iqfile.write_recording(base, phy.encode(b"other"), profile=phy.DEFAULT_PROFILE)

    def test_sigmf_rejects_tampering_and_unsupported_data(self):
        limit = phy.profile(phy.DEFAULT_PROFILE).max_samples
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "capture"
            data_path, meta_path = iqfile.write_recording(
                base, phy.encode(b"hello"), profile=phy.DEFAULT_PROFILE
            )
            original = data_path.read_bytes()
            data_path.write_bytes(original[:-8] + bytes(8))
            with self.assertRaises(ValueError):
                iqfile.read_recording(base, limit)
            data_path.write_bytes(original)
            metadata = json.loads(meta_path.read_text())
            metadata["global"]["core:datatype"] = "ci16_le"
            meta_path.write_text(json.dumps(metadata))
            with self.assertRaises(ValueError):
                iqfile.read_recording(base, limit)
            meta_path.write_text("{not json")
            with self.assertRaises(ValueError):
                iqfile.read_recording(base, limit)


class DelayDopplerTests(unittest.TestCase):
    def test_shift_acquisition_and_unitary_control(self):
        rng = np.random.default_rng(66)
        x = rng.normal(size=15) + 1j * rng.normal(size=15)
        np.testing.assert_allclose(np.linalg.norm(x), np.linalg.norm(unitary(x)))
        delay, doppler, gain, _ = acquire_shift(weyl(x, 3, 7) * (0.5 + 0.2j), x)
        self.assertEqual((delay, doppler), (3, 7))
        self.assertAlmostEqual(gain, 0.5 + 0.2j)

    def test_energy_term_is_needed_for_a_nonunitary_channel(self):
        book = cyclic_channel(parent_code().book, [(0, 0, 0.7), (1, 3, 0.4j)])
        ids = np.arange(0, len(book), 31)
        np.testing.assert_array_equal(ml_decode(book[ids], book), ids)

    def test_pilot_recovery(self):
        p = pilot()
        grid = [(a, b) for a in range(3) for b in range(-1, 2)]
        paths = [(0, 0, 0.9), (2, -1, 0.3j)]
        y = cyclic_channel(p, paths)
        estimated = estimate(y, p, grid, 2)
        np.testing.assert_allclose(cyclic_channel(p, estimated), y, atol=1e-12)
        self.assertEqual({(a, b) for a, b, _ in estimated}, {(a, b) for a, b, _ in paths})

    def test_bad_pilot_arguments(self):
        cases = [
            (np.zeros(15), np.zeros(15), [(0, 0)], 1),
            (np.zeros(14), np.ones(15), [(0, 0)], 1),
            (np.ones(15), np.ones(15), [(0, 0), (0, 0)], 2),
        ]
        for y, p, grid, paths in cases:
            with self.assertRaises(ValueError):
                estimate(y, p, grid, paths)


if __name__ == "__main__":
    unittest.main()
