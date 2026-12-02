import Std

/-- Two-phase mass balance on an atom-mole basis, over exact rational inputs. -/
theorem lever (a x b : Rat) (lo : a < x) (hi : x < b) :
    let f := (b - a) / (x - a)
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

-- Exact rationals obtained from the saved solver decimals.
theorem candidate :
    ((147017113711843 : Rat) / 1000000000000000) < ((377167087 : Rat) / 2000000000) ∧ ((377167087 : Rat) / 2000000000) < ((5753748902767529 : Rat) / 25000000000000000) ∧ ((2 : Rat) / 5) ≤ ((2500000516566479 : Rat) / 5000000000000000) ∧ ((2500000516566479 : Rat) / 5000000000000000) ≤ ((3 : Rat) / 5) ∧
    -((1 : Rat) / 10000000) ≤ (((377167087 : Rat) / 2000000000)-((147017113711843 : Rat) / 1000000000000000))/(((5753748902767529 : Rat) / 25000000000000000)-((147017113711843 : Rat) / 1000000000000000))-((2500000516566479 : Rat) / 5000000000000000) ∧ (((377167087 : Rat) / 2000000000)-((147017113711843 : Rat) / 1000000000000000))/(((5753748902767529 : Rat) / 25000000000000000)-((147017113711843 : Rat) / 1000000000000000))-((2500000516566479 : Rat) / 5000000000000000) ≤ ((1 : Rat) / 10000000) := by decide +kernel
#print axioms candidate
