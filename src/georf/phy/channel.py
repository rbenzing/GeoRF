# SPDX-License-Identifier: Apache-2.0
"""Sample-domain channel simulator. Offline only; no radio hardware is driven.

Units are tied to the sample grid so that results can be scaled to a physical
link: with sample rate Fs (four times the symbol rate), a delay of d samples is
d / Fs seconds and a frequency of f cycles per sample is f * Fs hertz.
"""

from collections.abc import Sequence

import numpy as np

from .pulse import cubic_sample


def fractional_delay(x: np.ndarray, delay: float) -> np.ndarray:
    """Band-limited delay by a non-negative, possibly fractional, number of samples."""
    if delay < 0:
        raise ValueError("delay must be non-negative")
    n = len(x) + int(np.ceil(delay)) + 64
    spectrum = np.fft.fft(x, n)
    return np.fft.ifft(spectrum * np.exp(-2j * np.pi * np.fft.fftfreq(n) * delay))


def multipath(x: np.ndarray, taps: Sequence[tuple]) -> np.ndarray:
    """Tapped delay line. Each tap is (delay_samples, gain) or (delay, gain, doppler).

    `doppler` is a per-tap frequency shift in cycles per sample.
    """
    rays = []
    for tap in taps:
        delay, gain = tap[0], tap[1]
        ray = gain * fractional_delay(x, delay)
        if len(tap) > 2 and tap[2]:
            ray = ray * np.exp(2j * np.pi * tap[2] * np.arange(len(ray)))
        rays.append(ray)
    out = np.zeros(max(map(len, rays)), dtype=complex)
    for ray in rays:
        out[: len(ray)] += ray
    return out


def rayleigh_taps(delays, powers_db, rng, max_doppler: float = 0.0) -> list[tuple]:
    """Draw one realization of a Rayleigh tapped delay line from a power-delay profile.

    Average total power is one. Each tap is a single ray with a uniform arrival
    angle, so its Doppler shift is max_doppler * cos(angle) cycles per sample.
    Standard profiles (for example 3GPP TR 38.901 TDL-A to TDL-E) can be passed
    in as delays and powers; none are bundled here.
    """
    power = 10 ** (np.asarray(powers_db, dtype=float) / 10)
    power = power / power.sum()
    gains = np.sqrt(power / 2) * (rng.normal(size=len(power)) + 1j * rng.normal(size=len(power)))
    doppler = max_doppler * np.cos(2 * np.pi * rng.random(len(power)))
    return [(float(d), complex(g), float(f)) for d, g, f in zip(delays, gains, doppler, strict=True)]


def resample(x: np.ndarray, clock_ppm: float) -> np.ndarray:
    """Sample x with a receiver clock that runs fast by clock_ppm parts per million."""
    padded = np.concatenate((np.zeros(2, dtype=complex), x, np.zeros(3, dtype=complex)))
    t = np.arange(len(x)) * (1 + clock_ppm * 1e-6)
    return cubic_sample(padded, t[t < len(x)] + 2)


def simulate(
    iq,
    es_n0_db: float = 20.0,
    phase: float = 0.8,
    delay: float = 17,
    seed: int = 5,
    *,
    cfo: float = 0.0,
    clock_ppm: float = 0.0,
    taps: Sequence[tuple] | None = None,
    rayleigh: bool = False,
) -> np.ndarray:
    """Pass a transmit waveform through a simulated channel and add noise.

    es_n0_db is the symbol-energy to noise-density ratio at the matched-filter
    output for a unit-gain channel. The noise variance per complex sample is
    10^(-es_n0_db / 10); the per-sample SNR is 10*log10(samples per symbol)
    lower. With taps or Rayleigh fading it is the average over realizations.

    cfo is a carrier frequency offset in cycles per sample. rayleigh applies
    one block-fading gain to the whole waveform.
    """
    rng = np.random.default_rng(seed)
    x = np.asarray(iq, dtype=complex)
    if taps is not None:
        x = multipath(x, taps)
    if clock_ppm:
        x = resample(x, clock_ppm)
    whole = int(np.floor(delay))
    if delay != whole:
        x = fractional_delay(x, delay - whole)
    x = np.r_[np.zeros(whole), x * np.exp(1j * phase), np.zeros(32)]
    if cfo:
        x = x * np.exp(2j * np.pi * cfo * np.arange(len(x)))
    if rayleigh:
        x = x * (rng.normal() + 1j * rng.normal()) / np.sqrt(2)
    sigma = np.sqrt(10 ** (-es_n0_db / 10) / 2)
    return x + sigma * (rng.normal(size=len(x)) + 1j * rng.normal(size=len(x)))
