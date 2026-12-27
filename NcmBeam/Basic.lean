namespace NoncrossingMatching

def IsMinimum {M : Type}
  (cost : M → Nat) (m : M) : Prop :=
  ∀ t, cost m ≤ cost t

end NoncrossingMatching
