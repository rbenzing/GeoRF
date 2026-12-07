-- Candidate core Lean proof; compilation remains pending in this environment.
import Std.Tactic

theorem fiber5_recovery (a b : Nat) (ha : a < 5) (hb : b < 5) :
    (2 * ((a+b) % 5) + 5 - a) % 5 = (a+2*b) % 5 := by
  omega

theorem fiber5_relation (a b : Nat) (ha : a < 5) (hb : b < 5) :
    (a + (a+2*b)%5) % 5 = (2*((a+b)%5)) % 5 := by
  omega

#print axioms fiber5_recovery
#print axioms fiber5_relation
