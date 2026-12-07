-- Candidate formalization. Requires Lean 4 + Mathlib. NOT compiled in this release.
import Mathlib

theorem fiber_parity : ∀ a b : ZMod 3, a + (a+b) + (a+2*b) = 0 := by
  decide

theorem recover_third : ∀ a b c : ZMod 3, a+b+c=0 → c = -(a+b) := by
  decide
