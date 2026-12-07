# SPDX-License-Identifier: Apache-2.0
"""Wire profiles end to end: round trips, rejection paths, sync and tracking."""

import hashlib
import unittest

import numpy as np

from georf import phy
from georf.phy.channel import simulate
from georf.phy.pulse import rrc
from georf.phy.receiver import acquire, detection_threshold, sync_floor_db


def attempt(samples, profile):
    try:
        return phy.decode(samples, profile)
    except ValueError as error:
        return error


class ProfileTests(unittest.TestCase):
    def test_round_trip_every_profile(self):
        for name in phy.PROFILE_NAMES:
            for data in (b"", bytes(range(256)), b"geometric link" * 23):
                with self.subTest(profile=name, size=len(data)):
                    tx = phy.encode(data, name)
                    self.assertEqual(phy.decode(simulate(tx, 22, phase=1.7, delay=23, seed=113), name), data)

    def test_default_profile_is_v5(self):
        self.assertEqual(phy.DEFAULT_PROFILE, "v5")
        self.assertEqual(phy.decode(simulate(phy.encode(b"default"), 20)), b"default")

    def test_profiles_do_not_decode_each_other(self):
        for tx in phy.PROFILE_NAMES:
            waveform = phy.encode(b"version check", tx)
            for rx in phy.PROFILE_NAMES:
                if rx != tx:
                    with self.subTest(tx=tx, rx=rx), self.assertRaises(ValueError):
                        phy.decode(waveform, rx)

    def test_malformed_input_is_rejected(self):
        truncated = phy.encode(b"payload", "v2")[:500]
        bad = (
            np.array([]),
            np.zeros((2, 3)),
            np.array([np.nan + 0j]),
            np.zeros(100),
            np.zeros(400),
            truncated,
        )
        for name in phy.PROFILE_NAMES:
            for x in bad:
                with self.subTest(profile=name, shape=np.shape(x)), self.assertRaises(ValueError):
                    phy.decode(x, name)
            with self.assertRaises(ValueError):
                phy.encode(b"a" * (phy.MAX_PAYLOAD + 1), name)
            with self.assertRaises(ValueError):
                phy.encode(bytearray(b"not bytes"), name)
        with self.assertRaises(ValueError):
            phy.encode(b"x", "v9")

    def test_noise_only_capture_is_rejected(self):
        rng = np.random.default_rng(222)
        for _ in range(20):
            noise = rng.normal(size=1400) + 1j * rng.normal(size=1400)
            for name in ("v1", "v2", "v5"):
                with self.assertRaises(ValueError):
                    phy.decode(noise, name)

    def test_factorized_decision_matches_dense(self):
        data = bytes(range(256))
        for name in ("v1", "v4", "v5"):
            capture = simulate(phy.encode(data, name), 22, seed=31)
            self.assertEqual(phy.decode(capture, name, factorized=True), data)

    def test_frozen_preambles(self):
        digests = {
            "v1": "fc951cb38df0f679a1b06a4627e9dacf72b26b63cb7f4f4c0b9a4592022f2fab",
            "v2": "0f658a3641aad700739abe8da11dd543fa2828d3aad0e5993ed6393b3617fb8d",
        }
        for name, digest in digests.items():
            symbols = phy.profile(name).preamble
            index = (np.round(np.angle(symbols) / (2 * np.pi / 3)).astype(int) % 3).astype("<u1")
            self.assertEqual(hashlib.sha256(index.tobytes()).hexdigest(), digest)
        for name in ("v3", "v4"):
            np.testing.assert_array_equal(phy.profile(name).preamble, phy.profile("v2").preamble)

    def test_v5_preamble_has_low_sidelobes(self):
        preamble = phy.profile("v5").preamble
        self.assertEqual(len(preamble), 127)
        self.assertTrue(np.all(np.abs(preamble.real) == 1) and not np.any(preamble.imag))
        autocorrelation = np.abs(np.correlate(preamble, preamble, "full"))
        self.assertEqual(np.delete(autocorrelation, 126).max(), 8)

    def test_v5_frame_format_is_frozen(self):
        frame = phy.profile("v5").framing.build(b"abc")
        self.assertEqual(len(frame), 8 + 32 + 3 + 4 + 32)
        self.assertEqual(frame[:8], b"GR5\x01\x00\x00\x00\x03")
        self.assertEqual(
            hashlib.sha256(frame).hexdigest(),
            "c226750a6e907631ed97523e5151982f4d2f3745ccbbf295902d607d5b31c654",
        )


class OuterCodeTests(unittest.TestCase):
    """Finding A1: one frame-level code instead of a thousand independent bytes."""

    @classmethod
    def setUpClass(cls):
        cls.data = np.random.default_rng(1).integers(0, 256, 1024, dtype=np.uint8).tobytes()

    def test_v5_decodes_where_v4_cannot(self):
        for seed in (700, 701, 702):
            v5 = attempt(simulate(phy.encode(self.data, "v5"), 0.5, delay=13, seed=seed), "v5")
            v4 = attempt(simulate(phy.encode(self.data, "v4"), 0.5, delay=13, seed=seed), "v4")
            self.assertEqual(v5, self.data)
            self.assertIsInstance(v4, ValueError)

    def test_header_survives_errors_that_break_the_legacy_header(self):
        framing = phy.profile("v5").framing
        frame = bytearray(framing.build(b"payload"))
        for i in range(16):  # corrupt 16 of the 40 header bytes, magic and length included
            frame[i] ^= 0xFF
        stream = bytes(frame)
        cursor = [0]

        def read(count):
            cursor[0] += count
            return stream[cursor[0] - count : cursor[0]]

        self.assertEqual(framing.parse(read), b"payload")

    def test_payload_corruption_beyond_the_code_is_detected(self):
        framing = phy.profile("v5").framing
        frame = bytearray(framing.build(bytes(300)))
        for i in range(40, 40 + 60):
            frame[i] ^= 0x01
        stream = bytes(frame)
        cursor = [0]

        def read(count):
            cursor[0] += count
            return stream[cursor[0] - count : cursor[0]]

        with self.assertRaises(ValueError):
            framing.parse(read)


class SynchronizerTests(unittest.TestCase):
    """Findings A4 and A6: threshold from false-alarm probability; carrier and clock tracking."""

    @classmethod
    def setUpClass(cls):
        cls.data = np.random.default_rng(2).integers(0, 256, 1024, dtype=np.uint8).tobytes()

    def test_threshold_follows_the_false_alarm_law(self):
        # Beta(1, N-1) has the closed form P(x > t) = (1 - t)^(N - 1).
        for n in (64, 96, 127):
            self.assertAlmostEqual((1 - detection_threshold(n, 1, 1e-9)) ** (n - 1), 1e-9, delta=1e-12)
        self.assertAlmostEqual(detection_threshold(96), 0.268, places=3)
        self.assertLess(sync_floor_db(96), -4.0)
        self.assertLess(sync_floor_db(127), -5.5)

    def test_false_alarm_rate_under_noise_matches_the_design(self):
        # At a deliberately loose 1e-2 per lag the empirical rate must be close.
        from georf.phy import receiver

        rng = np.random.default_rng(8)
        preamble = phy.profile("v5").preamble
        threshold = detection_threshold(127, pfa=1e-2)
        noise = rng.normal(size=120_000) + 1j * rng.normal(size=120_000)
        matched = np.convolve(noise, rrc())[32:-32]
        comb = np.zeros(505)
        comb[::4] = 1
        energy = np.correlate(np.abs(matched) ** 2, comb, "valid")
        statistic = np.zeros(len(energy))
        for first, last in receiver._segment_bounds(127, receiver.SEGMENTS):
            template = np.zeros((last - first - 1) * 4 + 1, dtype=complex)
            template[::4] = preamble[first:last]
            partial = np.correlate(matched[first * 4 :], template, "valid")[: len(energy)]
            statistic += np.abs(partial) ** 2 / (last - first)
        rate = np.mean(statistic / energy > threshold)
        self.assertGreater(rate, 0.005)
        self.assertLess(rate, 0.02)

    def test_acquisition_below_the_old_fixed_threshold(self):
        # The former fixed thresholds stopped at -1.4 dB (v2-v5) and -2.5 dB (v1).
        for name, es_n0 in (("v1", -3.0), ("v2", -3.0), ("v5", -4.0)):
            waveform = phy.encode(b"sync", name)
            for seed in range(8):
                matched = np.convolve(simulate(waveform, es_n0, delay=13, seed=seed), rrc())
                acquisition = acquire(matched, phy.profile(name).preamble)
                self.assertAlmostEqual(acquisition.start, 32 + 13, delta=1.0)

    def test_acquisition_estimates(self):
        waveform = phy.encode(b"estimate", "v5")
        matched = np.convolve(simulate(waveform, 25, phase=0.6, delay=13.25, seed=4, cfo=5e-4), rrc())
        acquisition = acquire(matched, phy.profile("v5").preamble)
        self.assertAlmostEqual(acquisition.start, 45.25, delta=0.1)
        self.assertAlmostEqual(acquisition.cfo, 5e-4 * 4, delta=2e-5)
        self.assertAlmostEqual(abs(acquisition.gain), 1.0, delta=0.05)

    def test_carrier_offset_is_tracked(self):
        # The untracked receiver failed at 5e-6 cycles per sample on this frame.
        for name in ("v1", "v4", "v5"):
            waveform = phy.encode(self.data, name)
            for cfo in (1e-4, -1e-3, 2e-3):
                with self.subTest(profile=name, cfo=cfo):
                    self.assertEqual(
                        attempt(simulate(waveform, 23, delay=13, seed=9, cfo=cfo), name), self.data
                    )

    def test_clock_offset_is_tracked(self):
        # The untracked receiver failed at 50 ppm on this frame.
        for name in ("v4", "v5"):
            waveform = phy.encode(self.data, name)
            for ppm in (-100, 50, 300):
                with self.subTest(profile=name, ppm=ppm):
                    capture = simulate(waveform, 23, delay=13, seed=9, clock_ppm=ppm)
                    self.assertEqual(attempt(capture, name), self.data)

    def test_fractional_timing_and_combined_impairments(self):
        waveform = phy.encode(self.data, "v5")
        for delay in (13.25, 13.5, 13.75):
            self.assertEqual(attempt(simulate(waveform, 23, delay=delay, seed=9), "v5"), self.data)
        capture = simulate(waveform, 6, delay=13.4, seed=9, cfo=5e-4, clock_ppm=40)
        self.assertEqual(attempt(capture, "v5"), self.data)


if __name__ == "__main__":
    unittest.main()
