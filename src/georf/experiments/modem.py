# SPDX-License-Identifier: Apache-2.0
"""Sample-domain experiments on the full modem: frames, not codewords.

Everything here is a simulation at complex baseband. No radio hardware is
involved and nothing here is a link budget.
"""

from collections import Counter
from functools import partial

import numpy as np
from scipy.signal import upfirdn

from .. import phy
from ..coding import bounds
from ..phy.channel import rayleigh_taps, simulate
from ..phy.pulse import SPS, rrc
from ..phy.receiver import sync_floor_db
from .harness import MIN_ERRORS, ci95, error_count, outcome_counts

ES_N0_SWEEPS = {
    "v1": (-5, -4, -3, -2, -1, 0),
    "v2": (2, 3, 4, 5, 6, 7),
    "v3": (1, 2, 3, 4, 5, 6),
    "v4": (1, 2, 3, 4, 5, 6),
    "v5": (-3, -2, -1, 0, 1, 2),
    "v6": (-5, -4, -3, -2, -1, 0),
}
# Operating points that `frame_error_rate` found, the same for both payload sizes.
WORKING_POINT_ES_N0_DB = {"v5": 0, "v6": -3}
# Levels above the v6 working point, by payload size, at which the receiver's error floor is looked for.
RECEIVER_FLOOR_SWEEPS = {256: (-2, -1, 0, 3), 1024: (-2, 0)}
# Mean levels in block Rayleigh fading, by payload size.
BLOCK_FADING_SWEEPS = {256: (0, 5, 10, 15, 20), 1024: (5, 15)}
# Frames per point of an error-floor search, by payload size.
FLOOR_FRAMES = {256: 30_000, 1024: 6_000}
# Levels from below the sync floor to the v6 working point, for a frame of two short blocks.
WEAK_SIGNAL_SWEEP = (-7, -6, -5, -4, -3)
WEAK_SIGNAL_PAYLOAD = 16
WEAK_SIGNAL_FRAMES = 40_000
# Ways a v6 frame fails after its decoders have settled on a codeword that was not sent.
WRONG_CODEWORD = ("CRC failed", "profile mismatch", "invalid length")


def bits_per_symbol(name: str) -> float:
    """Information bits per payload symbol, counting the outer code but not framing overhead."""
    p = phy.profile(name)
    return 8 / p.width * p.framing.rate


def _outcome(capture, name: str, data: bytes) -> str:
    try:
        return "ok" if phy.decode(capture, name) == data else "wrong payload"
    except ValueError as error:
        return str(error)


def receiver_outcome(name: str, size: int, es_n0_db: float, rng, **channel) -> str:
    """One frame with a new random payload, carrier phase and timing through the full receiver."""
    data = rng.integers(0, 256, size, dtype=np.uint8).tobytes()
    capture = simulate(
        phy.encode(data, name),
        es_n0_db,
        phase=float(2 * np.pi * rng.random()),
        delay=13 + float(SPS * rng.random()),
        seed=int(rng.integers(2**62)),
        **channel,
    )
    return _outcome(capture, name, data)


def floor_point(trial, frames: int, *, seed, quick: bool) -> dict:
    """Outcomes of `frames` v6 frames at one level, sorted into detected and undetected failures.

    A frame can fail because the preamble was not found or a block's decoder did
    not converge, which is detected at once, or because a decoder converged to a
    codeword that was not sent. The second kind is caught only by the header
    checks and the CRC-32; a frame that passes them with the wrong payload is an
    undetected error. A count of zero bounds a rate and does not measure it:
    the intervals say how far.
    """
    outcomes = outcome_counts(trial, frames, seed=seed, workers=0 if quick else None)
    failed = frames - outcomes.get("ok", 0)
    wrong = sum(outcomes.get(kind, 0) for kind in WRONG_CODEWORD)
    undetected = outcomes.get("wrong payload", 0)
    return {
        "frames": frames,
        "outcomes": outcomes,
        "frame_errors": failed,
        "fer": failed / frames,
        "fer_ci95": ci95(failed, frames),
        "wrong_codeword_frames": wrong,
        "wrong_codeword_rate_ci95": ci95(wrong, frames),
        "undetected_frames": undetected,
        "undetected_rate_ci95": ci95(undetected, frames),
    }


def _frame_errors(name, data, es_n0_db, *, seed, min_errors, max_frames, **channel) -> dict:
    waveform = phy.encode(data, name)
    outcomes = []

    def trial(index: int) -> bool:
        capture = simulate(waveform, es_n0_db, delay=13, seed=seed + index, **channel)
        outcomes.append(_outcome(capture, name, data))
        return outcomes[-1] != "ok"

    count = error_count(trial, max_trials=max_frames, min_errors=min_errors)
    return {
        "es_n0_db": es_n0_db,
        "frames": count["trials"],
        "frame_errors": count["errors"],
        "fer": count["rate"],
        "ci95": count["ci95"],
        "conclusive": count["conclusive"],
        "not_acquired": outcomes.count("preamble not acquired"),
        "outcomes": dict(sorted(Counter(outcomes).items())),
    }


def _decoded(waveform, name: str, data: bytes, es_n0_db: float, seeds, **channel) -> int:
    """How many of the noise seeds give the right payload under one channel condition."""
    return sum(
        _outcome(simulate(waveform, es_n0_db, seed=seed, **{"delay": 13, **channel}), name, data) == "ok"
        for seed in seeds
    )


def _echo(delay: float, level_db: float) -> list:
    return [(0, 1.0), (delay, 10 ** (level_db / 20) * np.exp(1j))]


def frame_error_rate(quick: bool = False) -> dict:
    """Frame error rate against Es/N0 for every profile, with the Shannon limit for scale.

    This is the result that the per-codeword benchmarks cannot give (audit A1,
    A5). The operating point is the lowest swept Es/N0 with at most 10 % frame
    errors; the gap is measured from the unconstrained Shannon limit at the
    profile's spectral efficiency.
    """
    rng = np.random.default_rng(5150)
    sizes = {256: phy.PROFILE_NAMES} if quick else {256: phy.PROFILE_NAMES, 1024: ("v4", "v5", "v6")}
    # Longer frames cost more per trial, so they get a smaller frame budget.
    max_frames = {256: 8, 1024: 8} if quick else {256: 400, 1024: 200}
    min_errors = 4 if quick else MIN_ERRORS
    profiles = {}
    for name in phy.PROFILE_NAMES:
        rate = bits_per_symbol(name)
        profiles[name] = {
            "bits_per_symbol": rate,
            "net_bits_per_hz_with_rrc": rate / 1.35,
            "shannon_es_n0_db": bounds.shannon_es_n0_db(rate),
            "shannon_eb_n0_db": bounds.shannon_eb_n0_db(rate),
            "sync_floor_es_n0_db": sync_floor_db(len(phy.profile(name).preamble)),
            "sweeps": {},
        }
    for size, names in sizes.items():
        data = rng.integers(0, 256, size, dtype=np.uint8).tobytes()
        for name in names:
            sweep = ES_N0_SWEEPS[name][::2] if quick else ES_N0_SWEEPS[name]
            points = [
                _frame_errors(
                    name,
                    data,
                    db,
                    seed=10_000 * size + 97 * db,
                    min_errors=min_errors,
                    max_frames=max_frames[size],
                )
                for db in sweep
            ]
            working = [p["es_n0_db"] for p in points if p["fer"] <= 0.1]
            entry = {"points": points}
            if working:
                entry["operating_point_es_n0_db"] = min(working)
                entry["gap_to_shannon_db"] = min(working) - profiles[name]["shannon_es_n0_db"]
            profiles[name]["sweeps"][str(size)] = entry
    return {
        "payload_bytes": sorted(sizes),
        "profiles": profiles,
        "scope": "AWGN, integer delay and constant phase; one frame per capture; simulation only",
    }


def waveform_audit(quick: bool = False) -> dict:
    """Waveform length per profile and decode checks at a high Es/N0.

    At 15 dB uncoded QPSK would also be error-free, so passing here says nothing
    about coding gain. Use `frame_error_rate` for that.
    """
    rng = np.random.default_rng(1024)
    trials = 2 if quick else 10
    rows = []
    for size in (16, 256, 1024):
        data = rng.integers(0, 256, size, dtype=np.uint8).tobytes()
        row = {"payload_bytes": size, "trials_per_profile": trials, "profiles": {}}
        for name in phy.PROFILE_NAMES:
            waveform = phy.encode(data, name)
            passed = sum(
                _outcome(simulate(waveform, 15, delay=13, seed=seed), name, data) == "ok"
                for seed in range(trials)
            )
            row["profiles"][name] = {"samples": len(waveform), "passed": passed}
        rows.append(row)
    return {"es_n0_db": 15, "rows": rows, "scope": "flat AWGN simulation; sanity check only"}


def impairments(quick: bool = False) -> dict:
    """Receiver tolerance to carrier offset, clock offset, timing, echoes and fading (audit A6, A7).

    Frequencies are in cycles per sample and delays in samples; multiply or
    divide by the sample rate (four times the symbol rate) for physical units.
    The multipath profile is a synthetic exponential one, not a 3GPP TDL.
    """
    rng = np.random.default_rng(77)
    seeds = range(2) if quick else range(5)
    data = rng.integers(0, 256, 256 if quick else 1024, dtype=np.uint8).tobytes()
    out = {"payload_bytes": len(data), "es_n0_db": 23, "seeds": len(seeds), "profiles": {}}
    for name in ("v4", "v5", "v6"):
        waveform = phy.encode(data, name)

        def passes(waveform=waveform, name=name, **channel):
            return _decoded(waveform, name, data, 23, seeds, **channel)

        echoes = {
            "-10 dB at 4 samples": (4, -10),
            "-6 dB at 4 samples": (4, -6),
            "-3 dB at 4 samples": (4, -3),
        }
        echoes["-6 dB at 2 samples"] = (2, -6)
        out["profiles"][name] = {
            "frame_samples": len(waveform),
            "carrier_offset_cycles_per_sample": {
                str(f): passes(cfo=f) for f in (1e-5, 1e-4, 1e-3, 2e-3, 3e-3, 5e-3)
            },
            "clock_offset_ppm": {str(v): passes(clock_ppm=v) for v in (20, 100, 300, 1000)},
            "fractional_delay_samples": {str(v): passes(delay=13 + v) for v in (0.25, 0.5, 0.75)},
            "two_ray_echo": {
                label: passes(taps=_echo(delay, level)) for label, (delay, level) in echoes.items()
            },
        }
    # The same impairments one decibel above each profile's working point, where they matter.
    near_seeds = range(500, 502) if quick else range(500, 540)
    near = {}
    for name, working_point in WORKING_POINT_ES_N0_DB.items():
        db = working_point + 1
        waveform = phy.encode(data, name)

        def decoded(waveform=waveform, name=name, db=db, **channel):
            return _decoded(waveform, name, data, db, near_seeds, **channel)

        near[name] = {
            "es_n0_db": db,
            "frames_per_condition": len(near_seeds),
            "no_impairment": decoded(),
            "carrier_offset_cycles_per_sample": {str(f): decoded(cfo=f) for f in (1e-4, 1e-3, 2e-3, 3e-3)},
            "clock_offset_ppm": {str(v): decoded(clock_ppm=v) for v in (20, 100, 300)},
            "fractional_delay_samples": {str(v): decoded(delay=13 + v) for v in (0.25, 0.5, 0.75)},
            "two_ray_echo": {
                "-10 dB at 4 samples": decoded(taps=_echo(4, -10)),
                "-6 dB at 4 samples": decoded(taps=_echo(4, -6)),
            },
        }
    out["one_db_above_working_point"] = near
    # Synthetic exponential power-delay profile, Rayleigh taps, static over the frame.
    short = rng.integers(0, 256, 256, dtype=np.uint8).tobytes()
    waveform = phy.encode(short, "v5")
    realizations = 5 if quick else 40
    multipath = {}
    for spread in (0.25, 0.5, 1.0):
        delays = np.arange(6) * spread * SPS / 2
        powers_db = -10 * np.log10(np.e) * delays / (spread * SPS)
        ok = 0
        for i in range(realizations):
            taps = rayleigh_taps(delays, powers_db, rng)
            ok += _outcome(simulate(waveform, 20, delay=13, seed=900 + i, taps=taps), "v5", short) == "ok"
        multipath[f"{spread} symbol rms-scale"] = {"realizations": realizations, "decoded": ok}
    fading = []
    for db in (5, 10, 15, 20, 25):
        frames = 10 if quick else 200
        ok = sum(
            _outcome(simulate(waveform, db, delay=13, seed=3000 + i, rayleigh=True), "v5", short) == "ok"
            for i in range(frames)
        )
        fading.append({"mean_es_n0_db": db, "frames": frames, "decoded": ok, "fer": 1 - ok / frames})
    out["v5_exponential_multipath_at_20_db"] = multipath
    out["v5_block_rayleigh_fading"] = fading
    out["scope"] = (
        "simulation only; the receiver has no equalizer, so delay spread beyond a fraction of a "
        "symbol is expected to fail; block fading is outage-limited whatever the code"
    )
    return out


def receiver_error_floor(quick: bool = False) -> dict:
    """How often v6 fails above its working point through the full receiver, and in which way.

    In white noise the receiver has to find the frame and track it; in block
    Rayleigh fading one gain, drawn per frame, scales the whole frame as well.
    Fading of that kind is limited by outage whatever the code, so each point
    carries the outage probability at the Shannon limit for the profile's rate,
    which no code can beat, and at the profile's working point, which is what
    this receiver should reach. The question here is what the failures are.
    """
    frames = {256: 4} if quick else FLOOR_FRAMES
    limit = bounds.shannon_es_n0_db(bits_per_symbol("v6"))
    white, faded = {}, {}
    for size, count in frames.items():
        sweep = RECEIVER_FLOOR_SWEEPS[size][:1] if quick else RECEIVER_FLOOR_SWEEPS[size]
        white[str(size)] = [
            {"es_n0_db": db}
            | floor_point(
                partial(receiver_outcome, "v6", size, db), count, seed=[6062, size, db + 100], quick=quick
            )
            for db in sweep
        ]
        sweep = BLOCK_FADING_SWEEPS[size][2:3] if quick else BLOCK_FADING_SWEEPS[size]
        faded[str(size)] = [
            {
                "mean_es_n0_db": db,
                "outage_at_shannon_limit": bounds.rayleigh_outage(limit, db),
                "outage_at_working_point": bounds.rayleigh_outage(WORKING_POINT_ES_N0_DB["v6"], db),
            }
            | floor_point(
                partial(receiver_outcome, "v6", size, db, rayleigh=True),
                count,
                seed=[6063, size, db + 100],
                quick=quick,
            )
            for db in sweep
        ]
    return {
        "profile": "v6",
        "payload_bytes": sorted(frames),
        "shannon_es_n0_db": limit,
        "working_point_es_n0_db": WORKING_POINT_ES_N0_DB["v6"],
        "white_noise": white,
        "block_rayleigh_fading": faded,
        "scope": (
            "simulation only; new random payload, carrier phase and timing per frame; "
            "no carrier or clock offset; one fading gain per frame"
        ),
    }


def weak_signal(quick: bool = False) -> dict:
    """What short v6 frames turn into below the working point, where most of them are lost.

    A 16-byte frame is two outer blocks, the header and the payload, of 24 and
    36 bytes with 16 checks each. A decoder that is given little more than noise
    usually gives up, but now and then it settles on some codeword all the
    same. The header's magic and the CRC-32 then have to catch it. This counts
    how often that happens in white noise at each level.
    """
    frames = 4 if quick else WEAK_SIGNAL_FRAMES
    return {
        "profile": "v6",
        "payload_bytes": WEAK_SIGNAL_PAYLOAD,
        "working_point_es_n0_db": WORKING_POINT_ES_N0_DB["v6"],
        "sync_floor_es_n0_db": sync_floor_db(len(phy.profile("v6").preamble)),
        "points": [
            {"es_n0_db": db}
            | floor_point(
                partial(receiver_outcome, "v6", WEAK_SIGNAL_PAYLOAD, db),
                frames,
                seed=[6066, db + 100],
                quick=quick,
            )
            for db in (WEAK_SIGNAL_SWEEP[-1:] if quick else WEAK_SIGNAL_SWEEP)
        ],
        "scope": (
            "simulation only; white noise; new random payload, carrier phase and timing per frame; "
            "no carrier or clock offset"
        ),
    }


def fit_fir(training, observation, taps: int) -> np.ndarray:
    """Least-squares FIR channel from an aligned known training signal."""
    x = np.asarray(training, dtype=complex)
    y = np.asarray(observation, dtype=complex)
    if (
        x.ndim != 1
        or y.ndim != 1
        or type(taps) is not int
        or not 1 <= taps <= 32
        or not taps <= len(x) <= 65536
        or len(y) != len(x) + taps - 1
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise ValueError("invalid training")
    system = np.zeros((len(y), taps), dtype=complex)
    for i in range(taps):
        system[i : i + len(x), i] = x
    solution, _, rank, _ = np.linalg.lstsq(system, y, rcond=None)
    if rank != taps:
        raise ValueError("unidentifiable channel")
    return solution


def fir_identification(quick: bool = False) -> dict:
    """Identify a five-tap sample-domain channel from 256 known symbols."""
    rng = np.random.default_rng(3101)
    x = upfirdn(rrc(), np.exp(2j * np.pi * rng.integers(0, 4, 256) / 4), up=SPS)
    h = np.array([0.8 + 0.2j, 0, 0.3 - 0.15j, 0, 0.12j])
    y = np.convolve(x, h)
    exact = fit_fir(x, y, len(h))
    noisy = fit_fir(x, y + 0.01 * (rng.normal(size=len(y)) + 1j * rng.normal(size=len(y))), len(h))
    return {
        "known_timing": True,
        "training_samples": len(x),
        "taps": len(h),
        "noiseless_max_error": float(abs(exact - h).max()),
        "noisy_nmse": float(np.linalg.norm(noisy - h) ** 2 / np.linalg.norm(h) ** 2),
        "scope": "aligned simulated FIR estimation only; no equalizer is integrated in the modem",
    }
