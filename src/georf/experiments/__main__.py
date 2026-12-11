# SPDX-License-Identifier: Apache-2.0
"""Run registered experiments and write their results as JSON.

    python -m georf.experiments list
    python -m georf.experiments run reference_comparison frame_error_rate
    python -m georf.experiments run all --quick

Full runs write to research/results/<name>.json. Quick runs are smoke tests:
they print a summary and never write evidence files.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from . import algebra, decoders, delay_doppler, modem, outer_code, short_block
from .harness import environment

EXPERIMENTS = {
    "certificate": algebra.certificate,
    "scaling": algebra.scaling,
    "rhec": algebra.rhec,
    "rate_study": algebra.rate_study,
    "bounds_table": algebra.bounds_table,
    "label_design": algebra.label_design,
    "v1_codes": short_block.v1_codes,
    "v1_controls": short_block.v1_controls,
    "glued_controls": short_block.glued_controls,
    "reference_comparison": short_block.reference_comparison,
    "factorized_timing": decoders.factorized_timing,
    "weyl_control": delay_doppler.weyl_control,
    "shift_acquisition": delay_doppler.shift_acquisition,
    "block_channel": delay_doppler.block_channel,
    "pilot_budget": delay_doppler.pilot_budget,
    "inner_capacity": outer_code.inner_capacity,
    "ideal_sync_frame_error_rate": outer_code.ideal_sync_frame_error_rate,
    "error_floor": outer_code.error_floor,
    "codeword_fading": outer_code.codeword_fading,
    "low_weight_codewords": outer_code.low_weight_codewords,
    "frame_error_rate": modem.frame_error_rate,
    "waveform_audit": modem.waveform_audit,
    "impairments": modem.impairments,
    "receiver_error_floor": modem.receiver_error_floor,
    "weak_signal": modem.weak_signal,
    "fir_identification": modem.fir_identification,
}
DEFAULT_OUTPUT = Path("research/results")


def run(name: str, quick: bool = False) -> dict:
    """Run one experiment and wrap its result with the environment that produced it."""
    function = EXPERIMENTS[name]
    return {
        "experiment": name,
        "description": (function.__doc__ or "").strip().splitlines()[0],
        "quick": quick,
        "environment": environment(),
        "result": function(quick=quick),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m georf.experiments", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    runner = commands.add_parser("run")
    runner.add_argument("names", nargs="+", help="experiment names, or 'all'")
    runner.add_argument("--quick", action="store_true", help="small smoke run; writes no files")
    runner.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if args.command == "list":
        for name, function in EXPERIMENTS.items():
            print(f"{name:22} {(function.__doc__ or '').strip().splitlines()[0]}")
        return 0
    names = list(EXPERIMENTS) if args.names == ["all"] else args.names
    unknown = [name for name in names if name not in EXPERIMENTS]
    if unknown:
        parser.error(f"unknown experiment(s): {', '.join(unknown)}")
    for name in names:
        start = time.perf_counter()
        report = run(name, quick=args.quick)
        elapsed = time.perf_counter() - start
        if args.quick:
            print(f"{name}: ok ({elapsed:.1f} s, quick run, nothing written)")
            continue
        args.out.mkdir(parents=True, exist_ok=True)
        target = args.out / f"{name}.json"
        # Fixed line endings: evidence files must be byte-identical on every platform.
        target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: wrote {target} ({elapsed:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
