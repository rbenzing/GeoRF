# SPDX-License-Identifier: Apache-2.0
"""Wire profiles end to end: round trips, rejection paths, sync and tracking."""

import dataclasses
import hashlib
import unittest

import numpy as np

from georf import phy
from georf.coding import nbldpc
from georf.phy.channel import simulate
from georf.phy.pulse import rrc
from georf.phy.receiver import Demodulator, acquire, detection_threshold, log_likelihoods, sync_floor_db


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

    def test_v6_frame_format_is_frozen(self):
        frame = phy.profile("v6").framing.build(b"abc")
        self.assertEqual(len(frame), (8 + 16) + (7 + 16))  # header block, then payload and CRC block
        self.assertEqual(frame[:8], b"GR6\x01\x00\x00\x00\x03")
        self.assertEqual(frame[24:27], b"abc")
        self.assertEqual(
            hashlib.sha256(frame).hexdigest(),
            "52932139ca10e9aaee017f630c67694c2023a14f4f94d36d4837fbeb7b3e7bc5",
        )


def readers(stream: bytes, error_rate: float = 1e-3):
    """Hard and soft readers over a byte stream, as a demodulator would supply them.

    The soft reader gives the likelihoods of a channel that is wrong at
    `error_rate`, any other value being equally likely.
    """
    weight = np.log((1 - error_rate) * 255 / error_rate)
    cursor = [0]

    def read(count):
        cursor[0] += count
        return stream[cursor[0] - count : cursor[0]]

    def read_soft(count):
        scores = np.zeros((count, 256))
        scores[np.arange(count), np.frombuffer(read(count), dtype=np.uint8)] = weight
        return scores

    return read, read_soft


class SoftOuterCodeTests(unittest.TestCase):
    """Roadmap item: a frame-length code decoded iteratively from soft decisions (profile v6)."""

    @classmethod
    def setUpClass(cls):
        cls.data = np.random.default_rng(6).integers(0, 256, 1024, dtype=np.uint8).tobytes()

    def test_v6_decodes_where_v5_cannot(self):
        for seed in (700, 701, 702):
            v6 = attempt(simulate(phy.encode(self.data, "v6"), -2.5, delay=13, seed=seed), "v6")
            v5 = attempt(simulate(phy.encode(self.data, "v5"), -2.5, delay=13, seed=seed), "v5")
            self.assertEqual(v6, self.data)
            self.assertIsInstance(v5, ValueError)

    def test_long_payloads_are_split_into_nearly_equal_blocks(self):
        framing = phy.profile("v6").framing
        sizes = [1001, 1001, 1001, 1001, 1000]  # 5000 bytes and the CRC
        frame = framing.build(bytes(5000))
        self.assertEqual(len(frame), 24 + sum(k + nbldpc.checks(k) for k in sizes))
        self.assertEqual(len(framing.build(bytes(1024))), 24 + 1028 + 343)  # one block
        self.assertEqual(len(framing.build(bytes(1025))), 24 + 515 + 172 + 514 + 172)
        self.assertGreaterEqual(framing.max_frame_bytes, len(framing.build(bytes(phy.MAX_PAYLOAD))))
        data = self.data * 2 + b"tail"
        self.assertEqual(phy.decode(simulate(phy.encode(data, "v6"), 20, delay=9, seed=3), "v6"), data)

    def test_parse_corrects_errors_and_needs_soft_decisions(self):
        framing = phy.profile("v6").framing
        frame = bytearray(framing.build(self.data))
        rng = np.random.default_rng(61)
        for position in rng.choice(len(frame), 80, replace=False):
            frame[position] ^= int(rng.integers(1, 256))
        self.assertEqual(framing.parse(*readers(bytes(frame), error_rate=80 / len(frame))), self.data)
        with self.assertRaisesRegex(ValueError, "soft"):
            framing.parse(readers(bytes(frame))[0])

    def test_payload_corruption_beyond_the_code_is_detected(self):
        framing = phy.profile("v6").framing
        frame = bytearray(framing.build(self.data))
        for position in range(24, 24 + 700):
            frame[position] ^= 0x5A
        with self.assertRaises(ValueError):
            framing.parse(*readers(bytes(frame)))

    def test_likelihoods_are_scaled_by_the_estimated_amplitude_and_noise(self):
        rng = np.random.default_rng(62)
        book = np.asarray(phy.profile("v6").book)
        gain = 1.3 * np.exp(0.4j)  # what the preamble gave
        for amplitude, n0 in ((0.8, 1.6), (1.1, 0.5), (1.0, 0.02)):
            ids = rng.integers(0, 256, 400)
            noise = np.sqrt(n0 / 2) * (rng.normal(size=(400, 15)) + 1j * rng.normal(size=(400, 15)))
            received = amplitude * gain * book[ids] + noise
            references = gain * book
            correlation = (received @ references.conj().T).real
            energy = np.sum(np.abs(references) ** 2, axis=1)
            scores = log_likelihoods(correlation, energy, float(np.mean(np.abs(received) ** 2)), 15)
            # For equal-energy codewords the scores are 2 s / n0 times the correlations, plus a constant.
            slope = np.polyfit(
                (correlation - correlation.mean(axis=1, keepdims=True)).ravel(),
                (scores - scores.mean(axis=1, keepdims=True)).ravel(),
                1,
            )[0]
            with self.subTest(amplitude=amplitude, n0=n0):
                self.assertAlmostEqual(slope / (2 * amplitude / n0), 1.0, delta=0.1)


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
        for name in ("v1", "v4", "v5", "v6"):
            waveform = phy.encode(self.data, name)
            for cfo in (1e-4, -1e-3, 2e-3):
                with self.subTest(profile=name, cfo=cfo):
                    self.assertEqual(
                        attempt(simulate(waveform, 23, delay=13, seed=9, cfo=cfo), name), self.data
                    )

    def test_clock_offset_is_tracked(self):
        # The untracked receiver failed at 50 ppm on this frame.
        for name in ("v4", "v5", "v6"):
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

    def test_v6_with_combined_impairments_below_the_v5_operating_point(self):
        waveform = phy.encode(self.data, "v6")
        for seed in (9, 10, 11):
            capture = simulate(waveform, -2, delay=13.4, seed=seed, cfo=2e-4, clock_ppm=40)
            self.assertEqual(attempt(capture, "v6"), self.data)

    def test_tracking_starts_from_the_frequency_the_data_supports(self):
        profile = phy.profile("v6")
        matched = np.convolve(simulate(phy.encode(self.data, "v6"), 6, delay=13, seed=1, cfo=2e-4), rrc())
        good = acquire(matched, profile.preamble)
        # Move the estimate one step off, turning about the centre of the preamble as an estimator would.
        step = 4e-4
        centre = (len(profile.preamble) - 1) / 2
        off = dataclasses.replace(
            good, cfo=good.cfo - step, gain=good.gain * np.exp(2j * np.pi * step * centre)
        )
        evidence = {
            k: Demodulator(matched, off, 127, profile.book, frequency_offset=k * step).evidence(16)
            for k in (-1, 0, 1, 2, 3)
        }
        self.assertEqual(max(evidence, key=evidence.get), 1)
        self.assertEqual(Demodulator(matched, off, 127, profile.book).evidence(0), 0.0)

    def test_frames_lost_to_a_poor_frequency_estimate_now_decode(self):
        # Four frames of the 256-byte sweep at -2 dB whose preamble frequency estimate was two
        # to three standard deviations off; a single start slipped on each of them.
        data = np.random.default_rng(5150).integers(0, 256, 256, dtype=np.uint8).tobytes()
        waveform = phy.encode(data, "v6")
        for index in (111, 198, 237, 307):
            capture = simulate(waveform, -2, delay=13, seed=10_000 * 256 + 97 * -2 + index)
            with self.subTest(frame=index):
                self.assertEqual(attempt(capture, "v6"), data)


if __name__ == "__main__":
    unittest.main()
