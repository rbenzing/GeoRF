# SPDX-License-Identifier: Apache-2.0
"""Run every check a change must pass: lint, format, tests, and optionally the build.

    python scripts/check.py            # lint + format + tests
    python scripts/check.py --build    # also build the wheel into a temporary directory

Exits non-zero on the first failure. This is the single source of truth for
"is the tree green"; CI runs the same steps.
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="also build the wheel")
    args = parser.parse_args()
    python = sys.executable
    steps = [
        ("lint", [python, "-m", "ruff", "check", "."]),
        ("format", [python, "-m", "ruff", "format", "--check", "."]),
        ("tests", [python, "-m", "unittest", "discover", "-s", "tests"]),
    ]
    with tempfile.TemporaryDirectory() as out:
        if args.build:
            steps.append(("build", [python, "-m", "build", "--wheel", "--outdir", out]))
        for name, command in steps:
            print(f"== {name}: {' '.join(command[2:])}", flush=True)
            if subprocess.run(command, cwd=ROOT).returncode:
                print(f"FAILED: {name}")
                return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
