import NcmBeam

namespace NoncrossingMatching

theorem no_crossing_of_minimal {M : Type}
  (cost : M → Nat)
  (crosses : M → Prop) (m : M)
  (hmin : IsMinimum cost m)
  (improve : crosses m → ∃ t, cost t < cost m) :
  ¬ crosses m := by
  sorry

end NoncrossingMatching
