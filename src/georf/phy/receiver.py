# SPDX-License-Identifier: Apache-2.0
"""Frame acquisition and tracking demodulation, shared by every profile.

Acquisition correlates the preamble in a few segments and combines them without
phase, so detection survives a carrier offset. The threshold comes from a stated
false-alarm probability, not from a hand-picked constant. After acquisition a
second-order loop tracks carrier phase and frequency and a first-order loop
tracks symbol timing, one inner codeword at a time, each driven by the
likelihood-weighted codewords. Tracking starts from the best of a few
carrier-frequency hypotheses around the preamble estimate. For an outer code that
takes soft input the demodulator also gives the likelihood of every codeword.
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

# The tracker is started from several carrier-frequency hypotheses, spaced by the
# standard deviation of the preamble estimate, and keeps the one that the first
# data blocks support best. The estimate itself comes first, so it wins ties.
START_STEPS = (0, -1, 1, -2, 2)
START_BLOCKS = 16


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


def _es_n0(acquisition: Acquisition) -> float:
    """Coarse Es/N0 from the acquisition statistic, which is about g / (1 + g) for Es/N0 = g."""
    fraction = min(max(acquisition.statistic, 1e-3), 1 - 1e-3)
    return fraction / (1 - fraction)


class Demodulator:
    """Decide inner codewords in order while tracking phase, frequency and timing."""

    def __init__(
        self,
        matched,
        acquisition: Acquisition,
        preamble_len: int,
        book,
        *,
        decide=None,
        frequency_offset: float = 0.0,
        sps=SPS,
    ):
        self._samples = np.concatenate((np.zeros(2, dtype=complex), matched, np.zeros(2, dtype=complex)))
        self._origin = acquisition.start + preamble_len * sps + 2
        self._sps = sps
        self._gain = acquisition.gain
        self._frequency = acquisition.cfo + frequency_offset
        # The preamble fixes the phase at its centre; a different frequency turns about that point.
        lever = preamble_len - (preamble_len - 1) / 2
        self._phase = 2 * np.pi * (acquisition.cfo * preamble_len + frequency_offset * lever)
        self._timing = 0.0
        self._book = np.asarray(book)
        self._width = self._book.shape[1]
        self._references = self._gain * self._book
        self._conjugate = self._references.conj()
        self._energy = np.sum(np.abs(self._references) ** 2, axis=1)
        self._decide = decide
        self._slope = timing_slope() * abs(self._gain) ** 2
        # Noise variance per symbol. It only sets how sharply the loops trust the best codeword.
        self._noise = abs(self._gain) ** 2 / _es_n0(acquisition)
        self._steps = np.arange(self._width)
        self._block = 0

    def available(self) -> int:
        """Whole inner codewords that still lie inside the capture."""
        last = len(self._samples) - 4 - self._origin - self._timing
        return max(0, int(last // self._sps + 1) // self._width - self._block)

    def _next(self):
        """Decide one inner codeword and advance the loops.

        Returns the decision, the correlation of the received block with every
        codeword and the received block. The loops are driven by all codewords
        weighted by their likelihood, not by the decision alone: at low Es/N0 a
        fifth of the decisions are wrong, and a loop that trusts them slips.
        """
        start = self._origin + self._block * self._width * self._sps + self._timing
        rotation = np.exp(-1j * (self._phase + 2 * np.pi * self._frequency * self._steps))
        received = cubic_sample_uniform(self._samples, start, self._width, self._sps) * rotation
        correlation = self._conjugate @ received
        score = 2 * correlation.real - self._energy
        index = int(score.argmax()) if self._decide is None else int(self._decide(received, self._gain))
        weight = np.exp((score - score.max()) / self._noise)
        weight /= weight.sum()
        expected = weight @ self._references  # the soft estimate of the transmitted block
        phase_error = float((weight @ correlation).imag / (weight @ self._energy))
        # Mueller-Muller detector: zero self-noise at lock for a Nyquist pulse.
        mm = np.sum(received[1:] * expected[:-1].conj() - received[:-1] * expected[1:].conj()).real
        timing_error = mm / ((self._width - 1) * self._slope)
        self._frequency += FREQUENCY_GAIN * phase_error / (2 * np.pi * self._width)
        self._phase += 2 * np.pi * self._frequency * self._width + PHASE_GAIN * phase_error
        self._timing -= TIMING_GAIN * float(np.clip(timing_error, -1.0, 1.0))
        self._block += 1
        return index, correlation.real, received

    def evidence(self, blocks: int) -> float:
        """Log-likelihood of the next blocks under this tracker's state; advances it."""
        total = 0.0
        for _ in range(min(blocks, self.available())):
            score = (2 * self._next()[1] - self._energy) / self._noise
            top = float(score.max())
            total += top + float(np.log(np.exp(score - top).sum()))
        return total

    def read(self, count: int) -> bytes:
        """Return the next `count` decoded bytes or raise if the capture ends first."""
        if count > self.available():
            raise ValueError("truncated frame")
        return bytes(self._next()[0] for _ in range(count))

    def read_soft(self, count: int) -> np.ndarray:
        """Log-likelihood of every codeword for each of the next `count` blocks.

        Row i, column b is log P(block i | codeword b sent) up to a constant per
        row. Tracking still runs on hard decisions. The amplitude and the noise
        variance that scale the result are estimated from these blocks.
        """
        if count > self.available():
            raise ValueError("truncated frame")
        correlation = np.empty((count, len(self._book)))
        power = 0.0
        for i in range(count):
            _, correlation[i], received = self._next()
            power += float(np.vdot(received, received).real)
        return log_likelihoods(correlation, self._energy, power / (count * self._width), self._width)


def demodulator(matched, acquisition: Acquisition, preamble_len: int, book, *, decide=None) -> Demodulator:
    """A demodulator started from the carrier-frequency hypothesis the data supports best.

    The frequency estimate of a short preamble at low Es/N0 is off by two
    standard deviations in a few frames in a hundred, and the tracking loop can
    slip while pulling that in. The standard deviation is taken as the
    Cramer-Rao bound for a tone of `preamble_len` samples, 6 / ((2 pi)^2 g N (N^2 - 1))
    in squared cycles per symbol at Es/N0 = g.
    """
    n = preamble_len
    sigma = float(np.sqrt(6 / ((2 * np.pi) ** 2 * _es_n0(acquisition) * n * (n * n - 1))))

    def start(step: int) -> Demodulator:
        return Demodulator(
            matched, acquisition, preamble_len, book, decide=decide, frequency_offset=step * sigma
        )

    return start(max(START_STEPS, key=lambda step: start(step).evidence(START_BLOCKS)))


def log_likelihoods(correlation, energy, power: float, width: int, steps: int = 5) -> np.ndarray:
    """Scale codeword correlations into log-likelihoods for white Gaussian noise.

    `correlation[i, b]` is Re<reference b, block i> and `energy[b]` the energy
    of reference b, both for references at the amplitude the preamble gave;
    `power` is the mean received power per symbol. The true amplitude is s
    times the reference one and the noise variance is n0. Both are fitted to
    the blocks by expectation-maximization over the unknown codewords, which
    uses every block and is not thrown off by wrong decisions at low Es/N0.
    """
    scale = 1.0
    floor = 1e-3 * power  # caps the assumed Es/N0 at 30 dB
    n0 = max(power - float(np.mean(energy)) / width, floor)
    for _ in range(steps):
        scores = (2 * scale * correlation - scale**2 * energy) / n0
        weights = np.exp(scores - scores.max(axis=1, keepdims=True))
        weights /= weights.sum(axis=1, keepdims=True)
        expected_energy = float(np.sum(weights * energy))
        scale = max(float(np.sum(weights * correlation)) / expected_energy, 1e-3)
        n0 = max(power - scale**2 * expected_energy / (len(correlation) * width), floor)
    return (2 * scale * correlation - scale**2 * energy) / n0
