# SPDX-License-Identifier: Apache-2.0
"""Symbol-level block error rates of the short codes and their references.

These are per-codeword results with ideal synchronization and exact ML. They
say nothing about frame error rate; see `modem.frame_error_rate` for that.
"""

from math import log2, log10

import numpy as np

from ..coding import bounds, labeling, reference_codes, selection
from ..coding.field import codebook, distance, messages, rank, rref, solve_erasures
from ..coding.glued import direct_sum_rs_control, parent_code, prefix_labels
from ..coding.modulation import geometry, pad_unit, psk, qpsk, union_bound
from ..coding.veronese import blowup, generators, recover_local
from ..phy.delay_doppler import cyclic_channel, unitary
from .harness import block_error_rates, require


def _eb_n0(es_n0_db: float, bits: float, symbols: int) -> float:
    return float(es_n0_db - 10 * log10(bits / symbols))


def v1_codes(quick: bool = False) -> dict:
    """The four [39, 6] ternary codes: block error rate and erasure recovery."""
    rng = np.random.default_rng(67206)
    gs = generators()
    books = {name: psk(3)[codebook(g, 3)[1]] for name, g in gs.items()}
    n, k = 39, 6
    limit = {"max_blocks": 2000, "min_errors": 10} if quick else {"max_blocks": 60000}
    points = []
    for channel in ("awgn", "rayleigh_iid", "rayleigh_block"):
        for db in (-3, -1, 1, 3):
            point = block_error_rates(books, db, rng=rng, channel=channel, batch=1000, **limit)
            point["eb_n0_db"] = _eb_n0(db, k * log2(3), n)
            points.append(point)
    erasures = []
    count = 50 if quick else 500
    for probability in (0.05, 0.15, 0.3, 0.5):
        masks = rng.random((count, n)) < probability
        ids = rng.integers(0, 729, count)
        words = codebook(gs["nested_geometry"], 3)[1][ids]
        local_total = local_blocks = 0
        for row, mask in zip(words, masks, strict=True):
            x = row.copy()
            x[mask] = -1
            y = recover_local(x)
            require(np.array_equal(y[y >= 0], row[y >= 0]), "local recovery is never wrong")
            local_total += int(np.sum(mask & (y >= 0)))
            local_blocks += int(np.all(y >= 0))
        recovered = {}
        for name, g in gs.items():
            code_words = codebook(g, 3)[1][ids]
            ok = 0
            for row, mask in zip(code_words, masks, strict=True):
                x = row.copy()
                x[mask] = -1
                z = solve_erasures(g, x, 3)
                ok += int(z is not None and np.array_equal(z, row))
            recovered[name] = ok / count
        total = int(masks.sum())
        erasures.append(
            {
                "probability": probability,
                "frames": count,
                "missing_symbols": total,
                "local_repaired": local_total,
                "local_fraction": local_total / max(total, 1),
                "local_full_blocks": local_blocks / count,
                "global_success": recovered,
            }
        )
    _, t, image = blowup(3, 3)
    return {
        "n": n,
        "k": k,
        "q": 3,
        "code_rate": k / n,
        "geometry": {
            "dimension": 3,
            "exceptional_points": int((t == 0).sum()),
            "cone_points": len(np.unique(image, axis=0)),
            "resolved_points": len(t),
        },
        "codes": {
            name: {"distance": distance(g, 3)[0], "griesmer_bound": bounds.griesmer_distance(n, k, 3)}
            for name, g in gs.items()
        },
        "points": points,
        "erasures": erasures,
        "scope": "ideal synchronization and channel knowledge; exhaustive ML; sparse LDGM is not LDPC",
    }


def custom_polar_39_9() -> np.ndarray:
    """Non-standard control: a punctured polar transform with greedy row choice. Not 3GPP."""
    kernel = np.array([[1, 0], [1, 1]], dtype=int)
    g = kernel.copy()
    for _ in range(5):
        g = np.kron(g, kernel) % 2
    order = np.array([int(f"{i:06b}"[::-1], 2) for i in range(64)])[:39]
    punctured = g[:, order]
    chosen: list[int] = []
    for i in sorted(range(64), key=lambda i: (-int(punctured[i].sum()), -i)):
        candidate = [*chosen, i]
        if rank(punctured[candidate], 2) == len(candidate):
            chosen = candidate
        if len(chosen) == 9:
            break
    return punctured[chosen]


def custom_sparse_39_9(seed: int = 203) -> np.ndarray:
    """Non-standard control: generator of a random column-weight-3 parity-check code. Not 5G LDPC."""
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(64):
        h = np.zeros((30, 39), dtype=int)
        for j in range(39):
            h[rng.choice(30, 3, replace=False), j] = 1
        reduced, r = rref(h, 2)
        if r != 30:
            continue
        pivots = [int(np.flatnonzero(row)[0]) for row in reduced[:r]]
        free = [i for i in range(39) if i not in pivots]
        g = np.zeros((9, 39), dtype=int)
        g[:, free] = np.eye(9, dtype=int)
        g[:, pivots] = reduced[:r, free].T
        require(not np.any(g @ h.T % 2), "generator satisfies the parity checks")
        weights = (messages(2, 9) @ g % 2)[1:].sum(axis=1)
        d = int(weights.min())
        key = (d, -int((weights == d).sum()))
        if best is None or key > best[0]:
            best = key, g
    if best is None:
        raise RuntimeError("no full rank sparse parity matrix")
    return best[1]


def v1_controls(quick: bool = False) -> dict:
    """Nine-bit, 39-symbol comparison of the ternary codes with two custom binary controls."""
    rng = np.random.default_rng(818)
    bits = messages(2, 9)
    books = {
        name: psk(3)[codebook(g, 3)[1][:512]] for name, g in generators().items() if name != "sparse_ldgm"
    }
    for name, g in (("punctured_polar", custom_polar_39_9()), ("sparse_parity_check", custom_sparse_39_9())):
        books[name] = (1 - 2 * (bits @ g % 2)).astype(complex)
    limit = {"max_blocks": 2000, "min_errors": 10} if quick else {"max_blocks": 60000}
    points = []
    for channel in ("awgn", "rayleigh_iid"):
        for db in (-6, -5, -4, -3):
            point = block_error_rates(books, db, rng=rng, channel=channel, batch=1000, **limit)
            point["eb_n0_db"] = _eb_n0(db, 9, 39)
            points.append(point)
    return {
        "payload_bits": 9,
        "symbols": 39,
        "points": points,
        "scope": "custom punctured polar transform (not 3GPP) and custom sparse parity-check code "
        "(not 5G LDPC); exact ML; same symbol energy; different modulation",
    }


def glued_controls(quick: bool = False) -> dict:
    """The full [15, 5, 6] code against a random code and the weak direct-sum control."""
    rng = np.random.default_rng(20261207)
    c = parent_code()
    random = np.c_[np.eye(c.k, dtype=int), rng.integers(0, 5, (c.k, c.n - c.k))]
    direct_sum = direct_sum_rs_control(c.n, c.k)
    controls = {
        "glued": c.book,
        "random": c.const[codebook(random, 5)[1]],
        "direct_sum_rs_d4": c.const[codebook(direct_sum, 5)[1]],
    }
    distances = {"glued": c.invariants()["d"], "random": distance(random, 5)[0]}
    distances["direct_sum_rs_d4"] = distance(direct_sum, 5)[0]
    limit = {"max_blocks": 1000, "min_errors": 10} if quick else {"max_blocks": 40000}
    points = []
    for model in ("awgn", "cyclic_two_path"):
        paths = [(0, 0, 1)] if model == "awgn" else [(0, 0, np.sqrt(0.65)), (2, 1, np.sqrt(0.35) * 1j)]
        books = {name: cyclic_channel(b, paths) for name, b in controls.items()}
        books["glued_unitary"] = cyclic_channel(unitary(c.book), paths)
        # Equal average received energy per symbol across codebooks.
        books = {name: b / np.sqrt(np.mean(abs(b) ** 2)) for name, b in books.items()}
        for db in (0, 3, 6):
            point = block_error_rates(books, db, rng=rng, batch=500, **limit)
            point["channel"] = model
            point["eb_n0_db"] = _eb_n0(db, c.k * log2(5), c.n)
            points.append(point)
    return {
        "distances": distances,
        "griesmer_bound": bounds.griesmer_distance(c.n, c.k, 5),
        "locality_bound_r2": bounds.locality_distance(c.n, c.k, 2),
        "points": points,
        "scope": "receiver knows the full channel; finite cyclic model, not physical multipath; "
        "the direct-sum control is deliberately weak (d = 4) and is not a tuned baseline",
    }


def reference_books() -> dict[str, np.ndarray]:
    """The 8-bit, 16-slot codebooks. Geometric books carry one known unit symbol of padding."""
    full = parent_code().book
    random_ids = np.random.default_rng(701).choice(len(full), 256, replace=False)
    return {
        "v2_prefix": pad_unit(psk(5)[prefix_labels()]),
        "v3_selected": pad_unit(selection.book()),
        "v4_labeled": pad_unit(labeling.book()),
        "random_subset": pad_unit(full[random_ids]),
        "polar_nr_order_not_nr": qpsk(reference_codes.polar_nr_order()),
        "nr_small_block_38212": qpsk(reference_codes.nr_small_block(8)),
        "searched_d12": qpsk(reference_codes.searched_d12()),
    }


def reference_comparison(quick: bool = False) -> dict:
    """Eight bits in 16 complex slots: the byte codebooks against three binary references.

    The polar entry uses the NR reliability order but is not an NR configuration.
    The NR-conformant reference for 8 bits is the TS 38.212 clause 5.3.3.3 code.
    The normal approximation is a finite-blocklength reference, not a bound.
    The padding symbol costs the geometric books 10*log10(16/15) = 0.28 dB.
    """
    rng = np.random.default_rng(424242)
    books = reference_books()
    limit = {"max_blocks": 2000, "min_errors": 10} if quick else {"max_blocks": 200000}
    points = []
    for channel in ("awgn", "rayleigh_iid", "rayleigh_block"):
        for db in (-4, -2, 0, 2, 4):
            point = block_error_rates(books, db, rng=rng, channel=channel, reference="v4_labeled", **limit)
            point["eb_n0_db"] = _eb_n0(db, 8, 16)
            if channel == "awgn":
                point["normal_approximation_bler"] = bounds.normal_approximation_bler(16, 8, db)
                point["union_bound"] = {name: union_bound(b, db) for name, b in books.items()}
            points.append(point)
    return {
        "information_bits": 8,
        "complex_slots": 16,
        "energy_per_block": 16,
        "bits_per_slot": 0.5,
        "shannon_es_n0_db": bounds.shannon_es_n0_db(0.5),
        "geometry": {name: geometry(b) for name, b in books.items()},
        "points": points,
        "scope": "symbol-level, exact ML, ideal synchronization and channel knowledge; not a frame "
        "or link result; with eight information bits all sensible codes lie within a few "
        "tenths of a dB of the finite-blocklength limit",
    }
