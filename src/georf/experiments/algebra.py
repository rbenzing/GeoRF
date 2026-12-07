# SPDX-License-Identifier: Apache-2.0
"""Exact, finite checks of the code families, and their distance against standard bounds."""

from itertools import combinations, product

import numpy as np

from ..coding import bounds, labeling
from ..coding.field import codebook, distance, rank
from ..coding.glued import GluedCode, parent_code
from ..coding.label_profile import IDS, MULTIPLIERS
from ..coding.rhec import RHEC, translate_message
from ..coding.veronese import generators, locality_two, scale_four
from ..coding.weyl import compose, weyl_grid
from .harness import require


def certificate(quick: bool = False) -> dict:
    """Exhaustive injectivity, fiber parity and single-erasure checks of the ternary codes."""
    for a, b in product(range(3), repeat=2):
        require(sum((a + b * t) % 3 for t in range(3)) % 3 == 0, "fiber identity")
    out = {}
    for name, g in {"3d": generators()["nested_geometry"], "4d": scale_four()["nested_geometry_4d"]}.items():
        _, w = codebook(g, 3)
        fibers = w.reshape(len(w), -1, 3)
        require(len(np.unique(w, axis=0)) == len(w), "injective")
        require(bool(np.all(fibers.sum(axis=2) % 3 == 0)), "fiber parity")
        for j in range(3):
            other = [i for i in range(3) if i != j]
            require(np.array_equal(fibers[:, :, j], (-fibers[:, :, other].sum(axis=2)) % 3), "recovery")
        out[name] = {
            "codewords": len(w),
            "coordinates": w.shape[1],
            "minimum_distance": int(np.count_nonzero(w[1:], axis=1).min()),
            "single_erasure_cases": len(w) * w.shape[1],
            "injective": True,
            "fiber_parity": True,
        }
    return out


def scaling(quick: bool = False) -> dict:
    """Parameters and two-helper locality of the ternary families."""
    out = {}
    for name, g in {**generators(), **scale_four()}.items():
        d, weights = distance(g, 3)
        helpers = locality_two(g)
        out[name] = {
            "n": g.shape[1],
            "k": len(g),
            "d": d,
            "weight_count_at_d": weights[d],
            "two_helper_coordinates": sum(h is not None for h in helpers),
            "generator": g.tolist(),
        }
    return out


def rhec(quick: bool = False) -> dict:
    """Exact small parameters, the distance witness, local recovery and Weyl covariance."""
    rng = np.random.default_rng(941)
    result = {}
    for affine in (False, True):
        code = RHEC(5, 2, affine=affine)
        g = code.generator()
        d, _ = distance(g, 5)
        require(rank(g, 5) == code.k and d == code.d_lower, "exact distance equals the bound")
        result["affine" if affine else "projective"] = {
            "n": code.n,
            "k": code.k,
            "d_exact": d,
            "words_checked": 5**code.k,
            "slice_ranks": [rank(g[:, t::5], 5) for t in range(5)],
        }
    code = RHEC(7, 6)
    word = code.evaluate(rng.integers(0, 7, code.k))
    fiber_checks = 100 if quick else 1000
    for _ in range(fiber_checks):
        i = int(rng.integers(0, code.base))
        t = int(rng.integers(0, 7))
        u, v = rng.choice([x for x in range(7) if x != t], 2, replace=False)
        recovered = code.recover_fiber(t, [(int(u), word[i, u]), (int(v), word[i, v])])
        require(recovered == word[i, t], "fiber recovery")
    # Minimum-weight witness B = a0 (a1 - a0)(a1 - 2 a0).
    witness = np.zeros(code.k, dtype=int)
    idx = {e: i + len(code.exponents[0]) for i, e in enumerate(code.exponents[1])}
    for e, c in [((1, 2, 0, 0, 0, 0), 1), ((2, 1, 0, 0, 0, 0), -3), ((3, 0, 0, 0, 0, 0), 2)]:
        witness[idx[e]] = c % 7
    witness_weight = int(np.count_nonzero(code.evaluate(witness)))
    require(witness_weight == code.d_lower, "witness meets the bound")
    result["six_dimensional"] = {
        "n": code.n,
        "k": code.k,
        "d_exact_by_bound_and_witness": code.d_lower,
        "witness_weight": witness_weight,
        "fiber_checks": fiber_checks,
    }
    code = RHEC(7, 3, affine=True)
    shape = (7,) * 3
    worst = 0.0
    trials = 16 if quick else 128
    for _ in range(trials):
        coeff = rng.integers(0, 7, code.k)
        g = (rng.integers(0, 7, 2), rng.integers(0, 7, 2), int(rng.integers(0, 7)))
        h = (rng.integers(0, 7, 2), rng.integers(0, 7, 2), int(rng.integers(0, 7)))
        s = code.phase(coeff).reshape(shape)
        predicted = code.phase(translate_message(code, coeff, *g)).reshape(shape)
        composed = weyl_grid(weyl_grid(s, *h, 7), *g, 7) - weyl_grid(s, *compose(g, h, 7), 7)
        error = max(float(np.max(abs(weyl_grid(s, *g, 7) - predicted))), float(np.max(abs(composed))))
        require(error < 1e-10, "Weyl covariance")
        worst = max(worst, error)
        x = rng.integers(0, 7, 2)
        v = rng.integers(0, 7, 2)
        if not np.any(v):
            v[0] = 1
        t = int(rng.integers(0, 7))
        line = np.column_stack([np.ones(7, dtype=int), (x + np.arange(7)[:, None] * v) % 7])
        values = code.evaluate(coeff, line)[:, t]
        helpers = [(i, int(values[i])) for i in (1, 2, 3, 4)]
        require(code.recover_chart_line(0, helpers) == values[0], "chart-line recovery")
    result["weyl"] = {"closure_and_group_trials": trials, "max_error": worst, "chart_line_checks": trials}
    return result


def rate_study(quick: bool = False) -> list:
    """Every puncturing of the [15, 5] parent to whole fibers that stays injective."""
    out = []
    for fiber in [(0, 1, 2), (0, 1, 2, 3), (0, 1, 2, 3, 4)]:
        c = GluedCode(fiber=fiber, affine=True)
        for count in range(3, 6):
            for charts in combinations(range(5), count):
                columns = [i * len(fiber) + j for i in charts for j in range(len(fiber))]
                k = rank(c.G[:, columns], 5)
                if k != c.k:
                    continue
                out.append(
                    {
                        "fiber": list(fiber),
                        "charts": list(charts),
                        "n": len(columns),
                        "k": k,
                        "d": int(np.count_nonzero(c.words[1:, columns], axis=1).min()),
                        "rate": k / len(columns),
                        "local_helpers": 2 if len(fiber) > 2 else None,
                    }
                )
    return out


def _random_distance_histogram(n: int, k: int, q: int, trials: int, seed: int) -> dict:
    """Minimum distances of random systematic [n, k] codes over GF(q)."""
    rng = np.random.default_rng(seed)
    # One representative per projective message is enough for the minimum weight.
    messages = np.array([m for m in product(range(q), repeat=k) if next((v for v in m if v), 0) == 1])
    histogram: dict[int, int] = {}
    for _ in range(trials):
        g = np.concatenate((np.eye(k, dtype=int), rng.integers(0, q, (k, n - k))), axis=1)
        d = int(np.count_nonzero(messages @ g % q, axis=1).min())
        histogram[d] = histogram.get(d, 0) + 1
    return dict(sorted(histogram.items()))


def bounds_table(quick: bool = False) -> dict:
    """Each geometric code against random codes and standard upper bounds (audit A3).

    Locality 2 comes from the three-symbol fibers. Locality is a storage metric:
    it costs distance and has no demonstrated benefit on a noisy link.
    """
    trials = 500 if quick else 20000
    histogram = _random_distance_histogram(15, 5, 5, trials, seed=15)
    geometric_d = parent_code().invariants()["d"]
    better = sum(count for d, count in histogram.items() if d > geometric_d)
    rows = [
        {
            "code": "[15, 5] over GF(5), profiles v2-v5",
            "d": geometric_d,
            "griesmer_bound": bounds.griesmer_distance(15, 5, 5),
            "locality_bound_r2": bounds.locality_distance(15, 5, 2),
            "random_systematic_trials": trials,
            "random_d_histogram": histogram,
            "fraction_of_random_codes_with_larger_d": better / trials,
        }
    ]
    ternary = {**generators(), **scale_four()}
    for name, control in (("nested_geometry", "random_search"), ("nested_geometry_4d", "random_search_4d")):
        g = ternary[name]
        k, n = g.shape
        rows.append(
            {
                "code": f"[{n}, {k}] over GF(3), {name}",
                "d": distance(g, 3)[0],
                "random_search_control_d": distance(ternary[control], 3)[0],
                "griesmer_bound": bounds.griesmer_distance(n, k, 3),
                "locality_bound_r2": bounds.locality_distance(n, k, 2),
            }
        )
    return {
        "rows": rows,
        "note": "Upper bounds are not always achievable; best-known values are tabulated at codetables.de.",
    }


def label_design(quick: bool = False) -> dict:
    """Re-run the labeling search and confirm it reproduces the frozen v4 profile."""
    if quick:
        return {"skipped": "the full search takes tens of seconds; run without --quick"}
    multipliers, ids, reports, history = labeling.design()
    require(
        tuple(int(m) for m in multipliers) == MULTIPLIERS and tuple(int(i) for i in ids) == IDS,
        "design differs from the frozen public profile; never change the wire format silently",
    )
    return {
        "reproduces_frozen_profile": True,
        "multipliers": [int(m) for m in multipliers],
        "candidate_results": reports,
        "accepted_swaps": len(history),
        "objective_deltas": history,
    }
