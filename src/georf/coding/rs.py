# SPDX-License-Identifier: Apache-2.0
"""Systematic Reed-Solomon codes over GF(256) with errors-only decoding.

Field polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11D); generator roots
alpha^0 .. alpha^(parity-1). Shortened codes are handled by length alone.
This is the frame-level outer code of wire profile v5.
"""

_PRIMITIVE = 0x11D
_EXP = [0] * 510
_LOG = [0] * 256
_value = 1
for _i in range(255):
    _EXP[_i] = _value
    _LOG[_value] = _i
    _value <<= 1
    if _value & 0x100:
        _value ^= _PRIMITIVE
for _i in range(255, 510):
    _EXP[_i] = _EXP[_i - 255]

_UNCORRECTABLE = "uncorrectable Reed-Solomon block"


def _mul(a: int, b: int) -> int:
    return _EXP[_LOG[a] + _LOG[b]] if a and b else 0


def _div(a: int, b: int) -> int:
    if not b:
        raise ValueError(_UNCORRECTABLE)
    return _EXP[_LOG[a] - _LOG[b] + 255] if a else 0


def _eval_high_first(poly, x: int) -> int:
    y = 0
    for c in poly:
        y = _mul(y, x) ^ c
    return y


def _eval_low_first(poly, x: int) -> int:
    return _eval_high_first(reversed(poly), x)


def _berlekamp_massey(syndromes) -> list[int]:
    """Shortest error locator (lowest degree first) generating the syndromes."""
    current, previous = [1], [1]
    length, shift, scale = 0, 1, 1
    for n, s in enumerate(syndromes):
        discrepancy = s
        for i in range(1, min(length, len(current) - 1) + 1):
            discrepancy ^= _mul(current[i], syndromes[n - i])
        if not discrepancy:
            shift += 1
            continue
        factor = _div(discrepancy, scale)
        updated = current + [0] * max(0, len(previous) + shift - len(current))
        for i, c in enumerate(previous):
            updated[i + shift] ^= _mul(factor, c)
        if 2 * length <= n:
            previous, scale, length, shift = current, discrepancy, n + 1 - length, 1
        else:
            shift += 1
        current = updated
    return (current + [0] * (length + 1))[: length + 1]


class ReedSolomon:
    """RS(n, n - parity) for any n up to 255; corrects parity // 2 byte errors."""

    def __init__(self, parity: int):
        if type(parity) is not int or not 2 <= parity <= 254 or parity % 2:
            raise ValueError("parity must be an even integer in 2..254")
        self.parity = parity
        generator = [1]
        for i in range(parity):
            nxt = [*generator, 0]
            for j, c in enumerate(generator):
                nxt[j + 1] ^= _mul(c, _EXP[i])
            generator = nxt
        self._generator = generator

    @property
    def max_message(self) -> int:
        return 255 - self.parity

    def encode(self, message: bytes) -> bytes:
        if not 1 <= len(message) <= self.max_message:
            raise ValueError("message length outside 1..255-parity")
        remainder = [0] * self.parity
        for byte in message:
            factor = byte ^ remainder[0]
            remainder = [*remainder[1:], 0]
            if factor:
                for j in range(self.parity):
                    remainder[j] ^= _mul(self._generator[j + 1], factor)
        return bytes(message) + bytes(remainder)

    def _syndromes(self, word) -> list[int]:
        return [_eval_high_first(word, _EXP[i]) for i in range(self.parity)]

    def decode(self, codeword: bytes) -> bytes:
        """Return the message; raise ValueError when the block is uncorrectable."""
        n = len(codeword)
        if not self.parity < n <= 255:
            raise ValueError("codeword length outside parity+1..255")
        word = list(codeword)
        syndromes = self._syndromes(word)
        if not any(syndromes):
            return bytes(word[: -self.parity])
        locator = _berlekamp_massey(syndromes)
        errors = len(locator) - 1
        if not errors or 2 * errors > self.parity:
            raise ValueError(_UNCORRECTABLE)
        # Degree j of the codeword polynomial has locator alpha^j.
        degrees = [j for j in range(n) if not _eval_low_first(locator, _EXP[(255 - j) % 255])]
        if len(degrees) != errors:
            raise ValueError(_UNCORRECTABLE)
        omega = [0] * self.parity
        for i in range(self.parity):
            for j in range(min(i, errors) + 1):
                omega[i] ^= _mul(locator[j], syndromes[i - j])
        derivative = [locator[i] if i % 2 else 0 for i in range(1, errors + 1)]
        for j in degrees:
            inverse = _EXP[(255 - j) % 255]
            ratio = _div(_eval_low_first(omega, inverse), _eval_low_first(derivative, inverse))
            word[n - 1 - j] ^= _mul(_EXP[j], ratio)
        if any(self._syndromes(word)):
            raise ValueError(_UNCORRECTABLE)
        return bytes(word[: -self.parity])
