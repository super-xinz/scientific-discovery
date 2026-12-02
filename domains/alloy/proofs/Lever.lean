import Std

/-- Two-phase mass balance on an atom-mole basis, over exact rational inputs. -/
theorem lever (a x b : Rat) (lo : a < x) (hi : x < b) :
    let f := (x - a) / (b - a)
    0 < f ∧ f < 1 ∧ x = (1 - f) * a + f * b := by
  dsimp
  have den : 0 < b - a := by grind
  have cancel := @Rat.div_mul_cancel (x-a) (b-a) (Rat.ne_of_gt den)
  constructor
  · apply (Rat.lt_div_iff den).2
    grind
  constructor
  · apply (Rat.div_lt_iff den).2
    grind
  · grind

#print axioms lever
