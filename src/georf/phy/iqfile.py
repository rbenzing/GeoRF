# SPDX-License-Identifier: Apache-2.0
"""IQ recordings on disk: SigMF datasets, plus raw complex64 for legacy captures.

A SigMF recording is `<name>.sigmf-data` (little-endian complex float32) and
`<name>.sigmf-meta` (JSON). Files are created exclusively so an existing
capture is never overwritten. The metadata is a label, not authentication.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

from .pulse import SPS

DATATYPE = "cf32_le"
SIGMF_VERSION = "1.2.6"
_BYTES_PER_SAMPLE = 8


def _paths(base) -> tuple[Path, Path]:
    base = str(base)
    return Path(base + ".sigmf-data"), Path(base + ".sigmf-meta")


def save_raw(path, iq) -> None:
    np.asarray(iq, dtype="<c8").tofile(path)


def load_raw(path, max_samples: int) -> np.ndarray:
    """Read raw complex64 samples after checking the file size."""
    size = Path(path).stat().st_size
    if size % _BYTES_PER_SAMPLE or size > _BYTES_PER_SAMPLE * max_samples:
        raise ValueError("invalid IQ file size")
    return np.fromfile(path, dtype="<c8")


def write_recording(base, iq, *, profile: str, description: str = "") -> tuple[Path, Path]:
    """Write one frame as a SigMF recording and return (data path, metadata path)."""
    data_path, meta_path = _paths(base)
    if data_path.exists() or meta_path.exists():
        raise FileExistsError(f"recording already exists: {base}")
    samples = np.asarray(iq, dtype="<c8")
    if samples.ndim != 1:
        raise ValueError("one-dimensional IQ required")
    raw = samples.tobytes()
    metadata = {
        "global": {
            "core:datatype": DATATYPE,
            "core:version": SIGMF_VERSION,
            "core:num_channels": 1,
            "core:sha512": hashlib.sha512(raw).hexdigest(),
            "core:description": description or "GeoRF-PQ simulated complex baseband frame",
            "core:extensions": [{"name": "georf", "version": "1.0.0", "optional": True}],
            "georf:profile": profile,
            "georf:samples_per_symbol": SPS,
        },
        "captures": [{"core:sample_start": 0}],
        "annotations": [
            {"core:sample_start": 0, "core:sample_count": len(samples), "core:label": "georf frame"}
        ],
    }
    with data_path.open("xb") as f:
        f.write(raw)
    with meta_path.open("x", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
        f.write("\n")
    return data_path, meta_path


def read_recording(base, max_samples: int) -> tuple[np.ndarray, dict]:
    """Read a SigMF recording, checking datatype, size and the dataset hash."""
    data_path, meta_path = _paths(base)
    if meta_path.stat().st_size > 1_000_000:
        raise ValueError("metadata too large")
    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        info = metadata["global"]
        datatype = info["core:datatype"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError("invalid SigMF metadata") from error
    if datatype != DATATYPE or info.get("core:num_channels", 1) != 1:
        raise ValueError("unsupported SigMF datatype")
    samples = load_raw(data_path, max_samples)
    expected = info.get("core:sha512")
    if expected is not None and hashlib.sha512(samples.tobytes()).hexdigest() != expected:
        raise ValueError("SigMF dataset hash mismatch")
    return samples, metadata
