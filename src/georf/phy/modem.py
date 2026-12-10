# SPDX-License-Identifier: Apache-2.0
"""Wire profiles and the encode/decode entry points.

A profile is a preamble, a 256-word byte codebook and a frame format. Profiles
are selected explicitly by name; nothing is negotiated or downgraded. v1 to v4
are frozen as transmitted. v5 adds a frame-level outer code, a protected header
and a preamble with low autocorrelation sidelobes. v6 replaces the outer code
with one that is decoded iteratively from soft decisions.
"""

from functools import cache

import numpy as np
from scipy.signal import upfirdn

from ..coding import labeling, selection, veronese
from ..coding.decoders import FactorizedDecoder
from ..coding.glued import prefix_labels
from ..coding.modulation import psk
from .framing import MAX_PAYLOAD, ConcatenatedFraming, CrcFraming, LdpcFraming
from .pulse import SPS, rrc
from .receiver import acquire, demodulator

PROFILE_NAMES = ("v1", "v2", "v3", "v4", "v5", "v6")
DEFAULT_PROFILE = "v6"

# 127-chip maximal-length sequence (x^7 + x^3 + x^2 + x + 1), sent as BPSK. The
# phase is the one with the lowest aperiodic autocorrelation sidelobe: 8/127, -24 dB.
_PN127 = 0x7F76F4597C40CD8E75C260AB494F2350


class Profile:
    def __init__(self, name: str, preamble, labels, alphabet, framing):
        self.name = name
        self.preamble = np.asarray(preamble, dtype=complex)
        self.labels = np.asarray(labels)
        self.alphabet = np.asarray(alphabet, dtype=complex)
        self.framing = framing
        self.book = self.alphabet[self.labels]
        self.width = self.labels.shape[1]
        for array in (self.preamble, self.book):
            array.flags.writeable = False

    @property
    def max_samples(self) -> int:
        """Largest capture the decoder accepts for this profile."""
        return (self.framing.max_frame_bytes * self.width + len(self.preamble)) * SPS + 4096


def _random_psk3(seed: int) -> np.ndarray:
    return psk(3)[np.random.default_rng(seed).integers(0, 3, 96)]


def _pn127() -> np.ndarray:
    return np.array([1.0 - 2.0 * ((_PN127 >> (126 - i)) & 1) for i in range(127)])


@cache
def profile(name: str) -> Profile:
    if name == "v1":
        return Profile(name, _random_psk3(39), veronese.byte_labels(), psk(3), CrcFraming(b""))
    if name == "v2":
        return Profile(name, _random_psk3(94), prefix_labels(), psk(5), CrcFraming(b"GR2\x01"))
    if name == "v3":
        return Profile(name, _random_psk3(94), selection.labels(), psk(5), CrcFraming(b"GR3\x01"))
    if name == "v4":
        return Profile(name, _random_psk3(94), labeling.labels(), psk(5), CrcFraming(b"GR4\x01"))
    if name == "v5":
        return Profile(name, _pn127(), labeling.labels(), psk(5), ConcatenatedFraming(b"GR5\x01"))
    if name == "v6":
        return Profile(name, _pn127(), labeling.labels(), psk(5), LdpcFraming(b"GR6\x01"))
    raise ValueError("unknown IQ profile")


def encode(data: bytes, profile_name: str = DEFAULT_PROFILE) -> np.ndarray:
    """Return the complex baseband waveform of one frame at SPS samples per symbol."""
    p = profile(profile_name)
    if not isinstance(data, bytes) or len(data) > MAX_PAYLOAD:
        raise ValueError("invalid payload")
    ids = np.frombuffer(p.framing.build(data), dtype=np.uint8)
    return upfirdn(rrc(), np.r_[p.preamble, p.book[ids].ravel()], up=SPS)


def decode(iq, profile_name: str = DEFAULT_PROFILE, *, factorized: bool = False) -> bytes:
    """Recover the payload of the one frame in a capture, or raise ValueError.

    `factorized` selects the per-symbol factorized metric instead of the dense
    one for the hard decisions. Both are exact maximum likelihood per inner
    codeword.
    """
    p = profile(profile_name)
    iq = np.asarray(iq, dtype=complex)
    if iq.ndim != 1 or not len(iq) or len(iq) > p.max_samples or not np.isfinite(iq).all():
        raise ValueError("invalid IQ")
    matched = np.convolve(iq, rrc())
    decide = None
    if factorized:
        decoder = FactorizedDecoder(p.labels, p.alphabet)

        def decide(received, gain):
            return decoder.decode(received, gain)[0]

    tracker = demodulator(matched, acquire(matched, p.preamble), len(p.preamble), p.book, decide=decide)
    return p.framing.parse(tracker.read, tracker.read_soft)
