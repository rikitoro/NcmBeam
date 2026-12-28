import NcmBeam

namespace NoncrossingMatching

theorem no_crossing_of_minimal {M : Type}
  (cost : M → Nat)
  (crosses : M → Prop) (m : M)
  (hmin : IsMinimum cost m)
  (improve : crosses m → ∃ t, cost t < cost m) :
  ¬ crosses m := by
  intro hx
  obtain ⟨t, ht⟩ := improve hx
  exact (Nat.lt_irrefl _ (Nat.lt_of_le_of_lt (hmin t) ht))


end NoncrossingMatching
