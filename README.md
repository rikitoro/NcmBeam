# NcmBeam

[![Lean Action CI](https://github.com/rikitoro/NcmBeam/actions/workflows/lean_action_ci.yml/badge.svg)](https://github.com/rikitoro/NcmBeam/actions/workflows/lean_action_ci.yml)

[Lean Beam](https://github.com/leanprover/lean-beam) を使って、Python から Lean 4 の証明状態を取得し、タクティクを一手ずつ試すための学習用リポジトリです。

現在は、あらかじめ用意した候補を順に試し、失敗したら同じ証明状態から別の候補を試します。今後は、ゴールや仮定をもとに LLM が次の候補を生成する実験に進む予定です。

## 題材

[NoncrossingMatching](https://github.com/rikitoro/NoncrossingMatching) で使った「最小性と交差の解消」の議論を、次の命題に抽象化しました。

> 交差のあるマッチングを必ずコストの小さいものに置き換えられるなら、コストが最小のマッチングには交差がない。

`M` を候補の型、`cost` を自然数値のコスト関数、`crosses` を交差の有無を表す述語とします。幾何学的な議論は仮定 `improve` にまとめているので、Mathlib は使いません。

```lean
theorem no_crossing_of_minimal {M : Type}
  (cost : M → Nat)
  (crosses : M → Prop) (m : M)
  (hmin : IsMinimum cost m)
  (improve : crosses m → ∃ t, cost t < cost m) :
  ¬ crosses m := by
  sorry
```

`improve` が保証するのは、より小さいコストの候補 `t` が存在することです。`t` に別の交差が残っていても、`m` の最小性と矛盾するには十分です。

## ファイル構成

| ファイル | 内容 |
| --- | --- |
| [NcmBeam/Basic.lean](NcmBeam/Basic.lean) | 最小性 `IsMinimum cost m` を `∀ t, cost m ≤ cost t` と定義 |
| [NcmBeam.lean](NcmBeam.lean) | 共有する定義を読み込むライブラリの入口 |
| [Challenge.lean](Challenge.lean) | 出題側の定理。比較の基準として固定する |
| [Solution.lean](Solution.lean) | 解答側の定理。初期状態では証明が `sorry` |
| [beam_scripts/beam_core.py](beam_scripts/beam_core.py) | タクティク候補の試行とハンドルの管理 |
| [comparator.json](comparator.json) | 比較する定理と使用を許可する公理 |
| [lakefile.lean](lakefile.lean) / [lean-toolchain](lean-toolchain) | ビルド対象と Lean のバージョン |

## 実行方法

Ubuntu 上で Git、[Elan](https://lean-lang.org/install/) と Python 3 を使用します。Lean は 4.37.1 です。Python の追加パッケージや API キーは不要です。

### ターミナル A で Beam を起動する

```bash
git clone https://github.com/rikitoro/NcmBeam.git
cd NcmBeam
lake build NcmBeam Challenge Solution
BEAM="$(lean --print-prefix)/bin/lean-beam"
"$BEAM" serve
```

初回ビルドでは `Challenge.lean` と `Solution.lean` の `sorry` に対して警告が出ます。ターミナル A は起動したままにします。

### ターミナル B で候補を試す

クローン先の `NcmBeam` ディレクトリで実行します。

```bash
python3 beam_scripts/beam_core.py
```

出力例（エラーの詳細は省略）

```text
H1  intro hcross  →  goals = ['False']
NG  exact hmin
H2  obtain ⟨t, ht⟩ := improve hcross  →  goals = ['False']
NG  exact ht
H3  exact Nat.not_lt_of_ge (hmin t) ht  →  goals = []
release  3/3
```

`NG` の2手は意図的に入れた失敗例です。`run-at-handle` で1手目を実行すると、その証明状態を参照するハンドルが返ります。`run-with` で続きを試し、失敗したときは同じハンドルから次の候補を試します。

H1 と H2 では、どちらもゴールは `False` です。変わったのは仮定です。H2 で得た `ht : cost t < cost m` と、最小性から得られる `hmin t : cost m ≤ cost t` が矛盾するので、H3 でゴールが閉じます。

スクリプトは最後にハンドルを解放し、証明候補を表示します。`Solution.lean` は書き換えないので、何度でも試せます。実験を終えるときはターミナル B から Beam を停止します。

```bash
"$(lean --print-prefix)/bin/lean-beam" --root "$PWD" stop
```

## 証明候補を Comparator で検査する

`goals = []` は Beam 上でゴールが閉じたことを表します。保存した証明が出題と同じ命題を証明し、許可された公理だけに依存することは、別途 `lake comparator` で確認します。

<details>
<summary>元の課題を残したまま検査する手順</summary>

Linux で `bubblewrap` が使える一般ユーザーを想定します。リポジトリのルートから、ビルド済みの `.lake` を含まない検査用ディレクトリを作ります。

```bash
check_dir=$(mktemp -d)
git archive HEAD -- lean-toolchain lakefile.lean lake-manifest.json \
  NcmBeam NcmBeam.lean Challenge.lean Solution.lean comparator.json \
  | tar -x -C "$check_dir"
printf '%s\n' "$check_dir/Solution.lean"
```

表示されたファイルの `sorry` だけを、スクリプトが出力した3行の証明に置き換えて保存します。`Challenge.lean` はそのままにします。同じターミナルで、事前にビルドせずに次を実行します。

```bash
(cd "$check_dir" && lake comparator --paranoid)
```

解答側に `sorry` が残っていると、許可されていない公理 `sorryAx` に依存するため検査に通りません。再検査するときは、新しい検査用ディレクトリを作ります。

</details>
