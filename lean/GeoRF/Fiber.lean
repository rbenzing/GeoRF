/-
SPDX-License-Identifier: Apache-2.0

Fiber identities behind single-erasure recovery. Core Lean 4 only: no Mathlib,
no imports. These are arithmetic facts about one fiber. They are NOT a proof of
any code's dimension, injectivity or minimum distance; see
docs/assurance/STATUS.md for the theorem that would close the formal gate.

CI builds this project and rejects `sorryAx` and native evaluation. The build
record is in docs/assurance/STATUS.md.
-/

namespace GeoRF

/-- Ternary fibers: the three values a, a + b, a + 2b sum to zero modulo 3. -/
theorem fiber3_parity (a b : Nat) : (a + (a + b) + (a + 2 * b)) % 3 = 0 := by
  omega

/-- Quinary fibers at t = 0, 1, 2: c0 + c2 = 2 c1 modulo 5. -/
theorem fiber5_relation (a b : Nat) :
    (a + (a + 2 * b) % 5) % 5 = (2 * ((a + b) % 5)) % 5 := by
  omega

/-- Recover c2 from c0 and c1: c2 = 2 c1 - c0 modulo 5. -/
theorem fiber5_recovery (a b : Nat) (ha : a < 5) :
    (2 * ((a + b) % 5) + 5 - a) % 5 = (a + 2 * b) % 5 := by
  omega

end GeoRF

#print axioms GeoRF.fiber3_parity
#print axioms GeoRF.fiber5_relation
#print axioms GeoRF.fiber5_recovery
