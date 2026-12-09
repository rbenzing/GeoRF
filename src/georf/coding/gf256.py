# SPDX-License-Identifier: Apache-2.0
"""The field GF(256) used by the outer codes.

Field polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11D); alpha = 2 is primitive.
Addition is XOR. The tables are part of wire profiles v5 and v6.
"""

import numpy as np

PRIMITIVE = 0x11D

# EXP[i] = alpha^i for i in 0..509 (two periods, so that a sum of two logs needs
# no reduction); LOG[alpha^i] = i. Plain lists: the scalar Reed-Solomon code is
# fastest with them.
EXP = [0] * 510
LOG = [0] * 256
_value = 1
for _i in range(255):
    EXP[_i] = _value
    LOG[_value] = _i
    _value <<= 1
    if _value & 0x100:
        _value ^= PRIMITIVE
for _i in range(255, 510):
    EXP[_i] = EXP[_i - 255]

_nonzero = np.arange(1, 256)
_log = np.array(LOG)[_nonzero]
# MUL[a, b] = a * b and INV[a] = 1 / a, with INV[0] = 0 as a placeholder.
MUL = np.zeros((256, 256), dtype=np.uint8)
MUL[1:, 1:] = np.array(EXP, dtype=np.uint8)[_log[:, None] + _log[None, :]]
INV = np.zeros(256, dtype=np.uint8)
INV[1:] = np.array(EXP, dtype=np.uint8)[255 - _log]
MUL.flags.writeable = False
INV.flags.writeable = False
