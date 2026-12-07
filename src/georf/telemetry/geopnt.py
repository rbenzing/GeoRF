# SPDX-License-Identifier: Apache-2.0
"""Coarse, consent-based location context for telemetry records.

Use only inside authenticated TLS. The context is unverified metadata: it makes
no claim of physical presence, and it must never feed the waveform, a key or an
authorization decision. Without consent nothing is retained, including time.
"""

import math
import struct
from dataclasses import dataclass

# Magic, presence flag, resolution, H3 cell, UTC minute, uncertainty bucket (metres).
HEADER = struct.Struct(">4sBBQQI")
_MAGIC = b"GP31"
MAX_RESOLUTION = 5
MAX_PAYLOAD = 16000
_MAX_MINUTE = 4223371679


def _h3():
    try:
        import h3
    except ImportError as error:
        raise RuntimeError("Install georf-pq[geo] for H3 support") from error
    return h3


def _int(value, low: int, high: int, name: str) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name)
    return value


@dataclass(frozen=True)
class Context:
    cell: str | None = None
    minute: int | None = None
    uncertainty_m: int | None = None

    @classmethod
    def from_fix(cls, latitude, longitude, uncertainty_m, utc_seconds, *, resolution=4, consent=False):
        """Coarsen an externally supplied fix. Returns an empty context without consent."""
        if consent is not True:
            return cls()
        _int(resolution, 0, MAX_RESOLUTION, "resolution")
        values = (latitude, longitude, uncertainty_m, utc_seconds)
        if any(type(x) not in (float, int) or not math.isfinite(x) for x in values):
            raise ValueError("invalid fix")
        if not (
            -90 <= latitude <= 90
            and -180 <= longitude <= 180
            and 0 <= uncertainty_m <= 1_000_000
            and 0 <= utc_seconds <= 253402300799
        ):
            raise ValueError("fix outside supported bounds")
        # Uncertainty is rounded up to 100 m buckets; time is rounded down to the minute.
        return cls(
            _h3().latlng_to_cell(latitude, longitude, resolution),
            int(utc_seconds // 60),
            max(100, 100 * math.ceil(uncertainty_m / 100)),
        )

    def fields(self) -> tuple[int, int, int, int, int]:
        """Canonical header fields; raises ValueError for a partial or invalid context."""
        if self.cell is None:
            if self.minute is not None or self.uncertainty_m is not None:
                raise ValueError("partial context")
            return 0, 0, 0, 0, 0
        h = _h3()
        if (
            type(self.cell) is not str
            or len(self.cell) != 15
            or self.cell != self.cell.lower()
            or not h.is_valid_cell(self.cell)
        ):
            raise ValueError("invalid H3 cell")
        resolution = _int(h.get_resolution(self.cell), 0, MAX_RESOLUTION, "resolution")
        minute = _int(self.minute, 0, _MAX_MINUTE, "minute")
        uncertainty = _int(self.uncertainty_m, 100, 1_000_000, "uncertainty")
        if uncertainty % 100:
            raise ValueError("noncanonical uncertainty")
        return 1, resolution, int(self.cell, 16), minute, uncertainty

    def coarsen(self, resolution: int) -> "Context":
        """Reduce precision. Precision can never be increased."""
        present, current, _, _, _ = self.fields()
        if not present:
            return self
        _int(resolution, 0, current, "cannot increase precision")
        return Context(_h3().cell_to_parent(self.cell, resolution), self.minute, self.uncertainty_m)

    def fresh(self, now_minute: int, max_age: int = 5, future_tolerance: int = 1) -> bool:
        """Timestamp plausibility only. This is not replay protection."""
        _int(now_minute, 0, _MAX_MINUTE, "now")
        _int(max_age, 0, 1440, "age")
        _int(future_tolerance, 0, 60, "future")
        self.fields()
        return self.minute is not None and -future_tolerance <= now_minute - self.minute <= max_age


def pack(payload: bytes, context: Context | None = None) -> bytes:
    context = Context() if context is None else context
    if type(payload) is not bytes or len(payload) > MAX_PAYLOAD or type(context) is not Context:
        raise ValueError("invalid telemetry")
    return HEADER.pack(_MAGIC, *context.fields()) + payload


def unpack(record: bytes) -> tuple[Context, bytes]:
    if type(record) is not bytes or not HEADER.size <= len(record) <= HEADER.size + MAX_PAYLOAD:
        raise ValueError("invalid record size")
    magic, present, resolution, cell, minute, uncertainty = HEADER.unpack_from(record)
    if magic != _MAGIC or present not in (0, 1):
        raise ValueError("invalid record header")
    context = Context(format(cell, "x"), minute, uncertainty) if present else Context()
    if context.fields() != (present, resolution, cell, minute, uncertainty):
        raise ValueError("noncanonical record")
    return context, record[HEADER.size :]
