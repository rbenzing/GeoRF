# SPDX-License-Identifier: Apache-2.0
"""The inner codebook as a channel, and the frame-level codes with ideal synchronization.

Symbol-level simulation in white noise, or in block fading with one gain per
inner codeword. The receiver here is given the timing, the carrier, the gain
and the noise variance. `modem.frame_error_rate` runs the same frames through
the real receiver, which has to estimate all four; the difference between the
two is what synchronization costs. The search for light codewords at the end
is exact and involves no channel.
"""

from functools import partial

import numpy as np

from .. import phy
from ..coding import bounds, nbldpc
from ..coding.gf256 import MUL
from .harness import MIN_ERRORS, ci95, error_count, outcome_counts
from .modem import FLOOR_FRAMES, bits_per_symbol, floor_point

ES_N0_SWEEPS = {
    "v5": (-1.5, -1.0, -0.5, 0.0, 0.5),
    "v6": (-4.0, -3.75, -3.5, -3.25, -3.0, -2.5),
}
# Levels above the v6 waterfall, by payload size, at which the error floor is looked for.
FLOOR_SWEEPS = {256: (-3.0, -2.5, -2.0, -1.0), 1024: (-3.25, -2.5)}
# Mean levels in block fading with one gain per inner codeword: for the capacity of the
# inner codebook, then across the v6 waterfall and above it. The last two are keyed by the
# information bytes of an outer block: 260 and 1028 carry a 256-byte and a 1 KiB payload.
FADING_CAPACITY_SWEEP = (-4.0, -3.0, -2.0, -1.0, -0.5, 0.0, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0)
FADING_WATERFALL_SWEEPS = {260: (0.0, 0.5, 1.0, 1.5, 2.0), 1028: (0.0, 0.5, 1.0, 1.5)}
FADING_WATERFALL_BLOCKS = {260: 600, 1028: 200}
FADING_FLOOR_SWEEPS = {260: (3.0, 4.0, 6.0, 8.0, 12.0), 1028: (3.0, 6.0)}
FADING_FLOOR_BLOCKS = {260: 30_000, 1028: 6_000}
WRONG_CODEWORD_AT = "wrong codeword at distance "
# Information bytes of the outer blocks searched for light codewords: the header, the
# payload block of a 16-byte frame, and those of a 256-byte and a 1 KiB frame.
LOW_WEIGHT_CODES = (8, 20, 260, 1028)
# Blocks this short are also searched with three nonzero information bytes.
LOW_WEIGHT_TRIPLES = 32
LOW_WEIGHT_CAP = 12


def _observe(book: np.ndarray, ids: np.ndarray, es_n0_db: float, rng, fading: bool = False) -> np.ndarray:
    """Exact log-likelihood of every codeword for each transmitted one.

    With `fading`, every codeword has its own Rayleigh gain of unit mean power,
    which the receiver knows, and es_n0_db is the mean over the gains.
    """
    n0 = 10 ** (-es_n0_db / 10)
    sent = book[ids]
    noise = np.sqrt(n0 / 2) * (rng.normal(size=sent.shape) + 1j * rng.normal(size=sent.shape))
    energy = np.sum(np.abs(book) ** 2, axis=1)
    if not fading:
        return (2 * ((sent + noise) @ book.conj().T).real - energy) / n0
    gain = (rng.normal(size=(len(ids), 1)) + 1j * rng.normal(size=(len(ids), 1))) / np.sqrt(2)
    aligned = gain.conj() * (gain * sent + noise)
    return (2 * (aligned @ book.conj().T).real - np.abs(gain) ** 2 * energy) / n0


def _capacity_row(book: np.ndarray, es_n0_db: float, blocks: int, rng, fading: bool = False) -> dict:
    """Monte Carlo mutual information between a uniformly chosen codeword and its observation."""
    width = book.shape[1]
    loss = []
    wrong = 0
    for _ in range(0, blocks, 2000):
        ids = rng.integers(0, len(book), 2000)
        scores = _observe(book, ids, es_n0_db, rng, fading)
        top = scores.max(axis=1)
        total = top + np.log(np.exp(scores - top[:, None]).sum(axis=1))
        loss.append((total - scores[np.arange(len(ids)), ids]) / np.log(2))
        wrong += int((scores.argmax(axis=1) != ids).sum())
    loss = np.concatenate(loss)
    bits = 8 - float(loss.mean())
    if fading:
        unconstrained = bounds.rayleigh_ergodic_capacity(es_n0_db)
    else:
        unconstrained = float(np.log2(1 + 10 ** (es_n0_db / 10)))
    return {
        "es_n0_db": es_n0_db,
        "bits_per_symbol": bits / width,
        "standard_error": float(loss.std(ddof=1) / np.sqrt(len(loss)) / width),
        "unconstrained_bits_per_symbol": unconstrained,
        "largest_outer_rate": bits / 8,
        "byte_error_rate": wrong / len(loss),
    }


def inner_capacity(quick: bool = False) -> dict:
    """Information the 256-word inner codebook can carry per symbol, against Es/N0.

    This is the mutual information between a uniformly chosen codeword and its
    noisy observation. It bounds what any outer code can deliver over this
    inner code with soft decisions, and it is below the unconstrained Shannon
    capacity because the input is restricted to 256 fixed words of 15 symbols.
    """
    rng = np.random.default_rng(2601)
    book = np.asarray(phy.profile("v6").book)
    blocks = 2000 if quick else 100_000
    return {
        "codebook": "v4 labels on 5-PSK, 256 words of 15 symbols",
        "blocks_per_point": blocks,
        "rows": [_capacity_row(book, db, blocks, rng) for db in ((-6, -4, -2) if quick else range(-8, 5))],
        "scope": "white noise, known gain and noise variance; Monte Carlo estimate of mutual information",
    }


def frame_outcome(name: str, size: int, es_n0_db: float, rng) -> str:
    """Send one frame with a new random payload: "ok", "wrong payload" or the decoder's complaint."""
    data = rng.integers(0, 256, size, dtype=np.uint8).tobytes()
    profile = phy.profile(name)
    ids = np.frombuffer(profile.framing.build(data), dtype=np.uint8)
    scores = _observe(np.asarray(profile.book), ids, es_n0_db, rng)
    cursor = [0]

    def take(count: int) -> np.ndarray:
        cursor[0] += count
        return scores[cursor[0] - count : cursor[0]]

    def read(count: int) -> bytes:
        return take(count).argmax(axis=1).astype(np.uint8).tobytes()

    try:
        return "ok" if profile.framing.parse(read, take) == data else "wrong payload"
    except ValueError as error:
        return str(error)


def ideal_sync_frame_error_rate(quick: bool = False) -> dict:
    """Frame error rate of v5 and v6 when synchronization and channel knowledge are perfect.

    Both profiles use the same inner codebook, so this compares the outer codes
    alone: hard-decision Reed-Solomon against the soft-decision LDPC code. The
    normal approximation is for an unconstrained input with the same number of
    channel uses and payload bits; it is a benchmark, not a bound.
    """
    rng = np.random.default_rng(6060)
    sizes = (256,) if quick else (256, 1024)
    max_trials = {256: 6, 1024: 6} if quick else {256: 3000, 1024: 600}
    min_errors = 3 if quick else MIN_ERRORS
    profiles = {}
    for name, sweep in ES_N0_SWEEPS.items():
        rate = bits_per_symbol(name)
        entry = {
            "bits_per_symbol": rate,
            "shannon_es_n0_db": bounds.shannon_es_n0_db(rate),
            "sweeps": {},
        }
        for size in sizes:
            profile = phy.profile(name)
            symbols = len(profile.framing.build(bytes(size))) * profile.width
            points = []
            for db in sweep[::3] if quick else sweep:

                def trial(_index: int, size=size, db=db, name=name) -> bool:
                    return frame_outcome(name, size, db, rng) != "ok"

                count = error_count(trial, max_trials=max_trials[size], min_errors=min_errors)
                points.append(
                    {
                        "es_n0_db": db,
                        "frames": count["trials"],
                        "frame_errors": count["errors"],
                        "fer": count["rate"],
                        "ci95": count["ci95"],
                        "conclusive": count["conclusive"],
                        "normal_approximation_fer": bounds.normal_approximation_bler(symbols, 8 * size, db),
                    }
                )
            entry["sweeps"][str(size)] = {"frame_symbols": symbols, "points": points}
        profiles[name] = entry
    return {
        "payload_bytes": list(sizes),
        "profiles": profiles,
        "scope": "white noise; ideal timing, carrier, gain and noise variance; new random payload per frame",
    }


def error_floor(quick: bool = False) -> dict:
    """How often v6 fails above its waterfall with ideal synchronization, and in which way.

    A frame can fail because a block's decoder did not converge, which is
    detected, or because it converged to a codeword that was not sent. The
    second kind is caught only by the header checks and the CRC-32; a frame
    that passes them with the wrong payload is an undetected error. A count of
    zero bounds a rate and does not measure it: the intervals say how far.
    """
    frames = {256: 4} if quick else FLOOR_FRAMES
    sweeps = {
        str(size): [
            {"es_n0_db": db}
            | floor_point(
                partial(frame_outcome, "v6", size, db),
                count,
                seed=[6061, size, round(db * 100) + 10_000],
                quick=quick,
            )
            for db in (FLOOR_SWEEPS[size][:1] if quick else FLOOR_SWEEPS[size])
        ]
        for size, count in frames.items()
    }
    return {
        "profile": "v6",
        "payload_bytes": sorted(frames),
        "sweeps": sweeps,
        "scope": "white noise; ideal timing, carrier, gain and noise variance; new random payload per frame",
    }


def block_outcome(k: int, es_n0_db: float, rng, fading: bool = False) -> str:
    """Send one v6 outer block of k random bytes and say what its decoder did.

    "ok", the decoder's complaint, or the number of bytes in which the codeword
    it settled on differs from the one that was sent.
    """
    sent = np.frombuffer(nbldpc.encode(rng.integers(0, 256, k, dtype=np.uint8).tobytes()), dtype=np.uint8)
    scores = _observe(np.asarray(phy.profile("v6").book), sent, es_n0_db, rng, fading)
    try:
        decoded = np.frombuffer(nbldpc.encode(nbldpc.decode(k, scores)), dtype=np.uint8)
    except ValueError as error:
        return str(error)
    distance = int((decoded != sent).sum())
    return f"{WRONG_CODEWORD_AT}{distance}" if distance else "ok"


def _fading_sweeps(levels: dict, blocks: dict, quick: bool, *, seed: int) -> dict:
    """Outcomes of outer blocks in codeword fading at every mean Es/N0 of `levels`, by block size."""
    sweeps = {}
    for k in [260] if quick else levels:
        count = 4 if quick else blocks[k]
        points = []
        for db in levels[k][-1:] if quick else levels[k]:
            outcomes = outcome_counts(
                partial(block_outcome, k, db, fading=True),
                count,
                seed=[seed, k, round(db * 100) + 10_000],
                workers=0 if quick else None,
            )
            failed = count - outcomes.get("ok", 0)
            wrong = {
                int(kind.removeprefix(WRONG_CODEWORD_AT)): n
                for kind, n in outcomes.items()
                if kind.startswith(WRONG_CODEWORD_AT)
            }
            points.append(
                {
                    "es_n0_db": db,
                    "blocks": count,
                    "outcomes": outcomes,
                    "failed_blocks": failed,
                    "failure_rate": failed / count,
                    "failure_rate_ci95": ci95(failed, count),
                    "wrong_codewords": sum(wrong.values()),
                    "wrong_codeword_rate_ci95": ci95(sum(wrong.values()), count),
                    "smallest_wrong_codeword_distance": min(wrong, default=None),
                }
            )
        sweeps[str(k)] = points
    return sweeps


def codeword_fading(quick: bool = False) -> dict:
    """The v6 outer code in Rayleigh block fading with one gain per inner codeword, ideal synchronization.

    This is the channel an ideal interleaver and a perfect channel estimate
    would give the outer code. A deeply faded codeword is all but erased, so a
    wrong codeword at distance d needs only d deep fades, and its rate falls
    with a power of Es/N0 where in white noise it falls exponentially. Low-weight
    codewords therefore show here first, and the distances found bound the
    minimum distance of the code from above. The capacity rows say what the
    inner codebook can carry in this fading: a fade takes a whole byte with it,
    which costs far more than the unconstrained ergodic limit suggests.
    """
    rng = np.random.default_rng(2602)
    book = np.asarray(phy.profile("v6").book)
    blocks = 2000 if quick else 100_000
    rate = bits_per_symbol("v6")
    return {
        "profile": "v6",
        "bits_per_symbol": rate,
        "ergodic_limit_es_n0_db": bounds.rayleigh_ergodic_es_n0_db(rate),
        "inner_capacity": {
            "blocks_per_point": blocks,
            "rows": [
                _capacity_row(book, db, blocks, rng, fading=True)
                for db in (FADING_CAPACITY_SWEEP[::4] if quick else FADING_CAPACITY_SWEEP)
            ],
        },
        "waterfall": _fading_sweeps(FADING_WATERFALL_SWEEPS, FADING_WATERFALL_BLOCKS, quick, seed=6064),
        "above_the_waterfall": _fading_sweeps(FADING_FLOOR_SWEEPS, FADING_FLOOR_BLOCKS, quick, seed=6065),
        "scope": (
            "one Rayleigh gain per inner codeword, known to the receiver; Es/N0 is the mean over "
            "the gains; ideal timing, carrier and noise variance; outer blocks of random bytes, "
            "without the frame header or the CRC-32"
        ),
    }


def low_weight_search(k: int, triples: bool = False, cap: int = LOW_WEIGHT_CAP) -> dict:
    """Codewords of the k-byte code with one or two nonzero information bytes, by weight.

    With `triples`, three as well. The search is exhaustive over those
    codewords, so the lightest one found is an upper bound on the minimum
    distance, and an exact one only if no lighter codeword has more nonzero
    information bytes. Codewords that differ by a scalar factor count once.
    """
    parity = np.empty((k, nbldpc.checks(k)), dtype=np.uint8)
    for i in range(k):
        parity[i] = np.frombuffer(nbldpc.encode(bytes(i * [0] + [1] + (k - i - 1) * [0])), dtype=np.uint8)[k:]
    multiples = MUL[1:]  # row y - 1 multiplies by y
    counts = np.zeros(cap + 1, dtype=np.int64)
    lightest = (k + parity.shape[1] + 1, {})

    def note(weights: np.ndarray, information: tuple) -> None:
        nonlocal lightest
        counts[:] += np.bincount(weights[weights <= cap], minlength=cap + 1)
        if weights.min() < lightest[0]:
            factors = np.unravel_index(int(weights.argmin()), weights.shape)
            values = (1, *(int(factor) + 1 for factor in factors))
            lightest = (int(weights.min()), dict(zip(information, values, strict=True)))

    for i in range(k):
        note(np.asarray(1 + np.count_nonzero(parity[i])), (i,))
        for j in range(i + 1, k):
            pair = parity[i] ^ multiples[:, parity[j]]
            note(2 + np.count_nonzero(pair, axis=1), (i, j))
            for third in range(j + 1, k) if triples else ():
                triple = pair[:, None, :] ^ multiples[:, parity[third]][None, :, :]
                note(3 + np.count_nonzero(triple, axis=2), (i, j, third))
    info = bytearray(k)
    for position, value in lightest[1].items():
        info[position] = value
    word = np.frombuffer(nbldpc.encode(bytes(info)), dtype=np.uint8)
    return {
        "information_bytes": k,
        "parity_bytes": parity.shape[1],
        "nonzero_information_bytes_searched": 3 if triples else 2,
        "lightest_weight": lightest[0],
        "codewords_by_weight": {str(w): int(n) for w, n in enumerate(counts) if n},
        "lightest_codeword": {
            "positions": np.flatnonzero(word).tolist(),
            "values": word[word != 0].tolist(),
        },
    }


def low_weight_codewords(quick: bool = False) -> dict:
    """The lightest codewords of the v6 outer codes that have few nonzero information bytes.

    A decoder that settles on a wrong codeword has added a codeword to the one
    that was sent, and the light ones are the likely ones. This is an exact
    search, not a simulation, but a partial one: it bounds each minimum
    distance from above and counts the light codewords of one kind.
    """
    return {
        "profile": "v6",
        "heaviest_weight_counted": LOW_WEIGHT_CAP,
        "codes": [
            low_weight_search(k, triples=k <= LOW_WEIGHT_TRIPLES)
            for k in (LOW_WEIGHT_CODES[:1] if quick else LOW_WEIGHT_CODES)
        ],
        "scope": (
            "exhaustive over codewords with at most two nonzero information bytes, three for "
            "blocks of at most 32; codewords with more are not searched"
        ),
    }
