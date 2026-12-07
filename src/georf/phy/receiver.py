# SPDX-License-Identifier: Apache-2.0
"""Frame acquisition and decision-directed demodulation, shared by every profile.

Acquisition correlates the preamble in a few segments and combines them without
phase, so detection survives a carrier offset. The threshold comes from a stated
false-alarm probability, not from a hand-picked constant. After acquisition a
second-order loop tracks carrier phase and frequency and a first-order loop
tracks symbol timing, one inner codeword at a time.
"""

from dataclasses import dataclass

import numpy as np
from scipy.signal import correlate
from scipy.stats import beta

from .pulse import SPS, cubic_sample, cubic_sample_uniform, timing_slope

SEGMENTS = 4
# False-alarm probability per timing hypothesis. A maximum-size capture has
# about a million hypotheses, so this is roughly 1e-3 per capture.
PFA_PER_LAG = 1e-9

PHASE_GAIN = 0.25
FREQUENCY_GAIN = 0.02
TIMING_GAIN = 0.05


def detection_threshold(n_symbols: int, segments: int = SEGMENTS, pfa: float = PFA_PER_LAG) -> float:
    """Threshold on the acquisition statistic for a per-hypothesis false-alarm rate.

    With noise only, the statistic is the energy fraction of a random vector in
    a `segments`-dimensional subspace of n_symbols dimensions, which follows a
    Beta(segments, n_symbols - segments) law. With signal present the statistic
    is about g / (1 + g) for Es/N0 = g, so the threshold is also the SNR floor
    of the synchronizer: g_min = threshold / (1 - threshold).
    """
    return float(beta.isf(pfa, segments, n_symbols - segments))


def sync_floor_db(n_symbols: int, segments: int = SEGMENTS, pfa: float = PFA_PER_LAG) -> float:
    """Es/N0 at which the mean acquisition statistic equals the threshold."""
    threshold = detection_threshold(n_symbols, segments, pfa)
    return float(10 * np.log10(threshold / (1 - threshold)))


def _segment_bounds(n: int, count: int) -> list[tuple[int, int]]:
    edges = np.linspace(0, n, count + 1).round().astype(int)
    return list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True))


@dataclass(frozen=True)
class Acquisition:
    start: float  # index of preamble symbol 0 in the matched-filter output
    gain: complex  # channel gain referred to preamble symbol 0
    cfo: float  # carrier offset in cycles per symbol
    statistic: float


def acquire(matched: np.ndarray, preamble: np.ndarray, sps: int = SPS) -> Acquisition:
    """Find the preamble; estimate timing, carrier offset and channel gain."""
    n = len(preamble)
    span = (n - 1) * sps + 1
    if len(matched) < span + 4:
        raise ValueError("truncated preamble")
    lags = len(matched) - span + 1
    comb = np.zeros(span)
    comb[::sps] = 1
    energy = correlate(np.abs(matched) ** 2, comb, mode="valid")
    statistic = np.zeros(lags)
    bounds = _segment_bounds(n, SEGMENTS)
    for first, last in bounds:
        template = np.zeros((last - first - 1) * sps + 1, dtype=complex)
        template[::sps] = preamble[first:last]
        partial = correlate(matched[first * sps :], template, mode="valid")[:lags]
        statistic += np.abs(partial) ** 2 / (last - first)
    statistic /= np.maximum(energy, 1e-15)
    peak = int(statistic.argmax())
    if statistic[peak] < detection_threshold(n):
        raise ValueError("preamble not acquired")

    offset = 0.0
    if 0 < peak < lags - 1:
        before, at, after = statistic[peak - 1 : peak + 2]
        curvature = before - 2 * at + after
        if curvature < 0:
            offset = float(np.clip(0.5 * (before - after) / curvature, -0.5, 0.5))
    start = peak + offset

    padded = np.concatenate((np.zeros(2, dtype=complex), matched, np.zeros(2, dtype=complex)))
    positions = np.clip(start + 2 + np.arange(n) * sps, 1, len(padded) - 2.001)
    tone = cubic_sample(padded, positions) * preamble.conj()
    index = np.arange(n)
    # Maximum-likelihood frequency estimate of a known-symbol tone, searched over
    # the range in which segment correlation still detects the frame.
    limit = 0.5 / max(last - first for first, last in bounds)
    grid = np.linspace(-limit, limit, 257)
    spectrum = np.abs(np.exp(-2j * np.pi * np.outer(grid, index)) @ tone) ** 2
    best = int(spectrum.argmax())
    cfo = float(grid[best])
    if 0 < best < len(grid) - 1:
        before, at, after = spectrum[best - 1 : best + 2]
        curvature = before - 2 * at + after
        if curvature < 0:
            cfo += float(0.5 * (before - after) / curvature * (grid[1] - grid[0]))
    gain = complex(np.mean(tone * np.exp(-2j * np.pi * cfo * index)))
    if abs(gain) < 1e-8:
        raise ValueError("invalid channel")
    return Acquisition(start, gain, cfo, float(statistic[peak]))


class Demodulator:
    """Decide inner codewords in order while tracking phase, frequency and timing."""

    def __init__(self, matched, acquisition: Acquisition, preamble_len: int, book, *, decide=None, sps=SPS):
        self._samples = np.concatenate((np.zeros(2, dtype=complex), matched, np.zeros(2, dtype=complex)))
        self._origin = acquisition.start + preamble_len * sps + 2
        self._sps = sps
        self._gain = acquisition.gain
        self._frequency = acquisition.cfo
        self._phase = 2 * np.pi * acquisition.cfo * preamble_len
        self._timing = 0.0
        self._book = np.asarray(book)
        self._width = self._book.shape[1]
        self._references = self._gain * self._book
        self._conjugate = self._references.conj()
        self._energy = np.sum(np.abs(self._references) ** 2, axis=1)
        self._decide = decide
        self._slope = timing_slope() * abs(self._gain) ** 2
        self._steps = np.arange(self._width)
        self._block = 0

    def available(self) -> int:
        """Whole inner codewords that still lie inside the capture."""
        last = len(self._samples) - 4 - self._origin - self._timing
        return max(0, int(last // self._sps + 1) // self._width - self._block)

    def _next(self) -> int:
        start = self._origin + self._block * self._width * self._sps + self._timing
        rotation = np.exp(-1j * (self._phase + 2 * np.pi * self._frequency * self._steps))
        received = cubic_sample_uniform(self._samples, start, self._width, self._sps) * rotation
        if self._decide is None:
            index = int((2 * (self._conjugate @ received).real - self._energy).argmax())
        else:
            index = int(self._decide(received, self._gain))
        reference = self._references[index]
        phase_error = float(np.angle(np.vdot(reference, received)))
        # Mueller-Muller detector: zero self-noise at lock for a Nyquist pulse.
        mm = np.sum(received[1:] * reference[:-1].conj() - received[:-1] * reference[1:].conj()).real
        timing_error = mm / ((self._width - 1) * self._slope)
        self._frequency += FREQUENCY_GAIN * phase_error / (2 * np.pi * self._width)
        self._phase += 2 * np.pi * self._frequency * self._width + PHASE_GAIN * phase_error
        self._timing -= TIMING_GAIN * float(np.clip(timing_error, -1.0, 1.0))
        self._block += 1
        return index

    def read(self, count: int) -> bytes:
        """Return the next `count` decoded bytes or raise if the capture ends first."""
        if count > self.available():
            raise ValueError("truncated frame")
        return bytes(self._next() for _ in range(count))
