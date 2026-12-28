# NcmBeam

[![Lean Action CI](https://github.com/rikitoro/NcmBeam/actions/workflows/lean_action_ci.yml/badge.svg)](https://github.com/rikitoro/NcmBeam/actions/workflows/lean_action_ci.yml)

[Lean Beam](https://github.com/leanprover/lean-beam) で証明状態を読み取り、Python からタクティクを一手ずつ試す学習用リポジトリです。OpenAI API に次の一手を提案させ、完成した証明を `Solution.lean` に保存して、Lean Comparator で出題と照合します。

[Solution.lean](Solution.lean) には証明済みの解答が入っています。API キーなしで、この解答の検査と証明の再現を試せます。

## 題材

[NoncrossingMatching](https://github.com/rikitoro/NoncrossingMatching) で使った議論を、次の命題に抽象化しました。

> 交差のあるマッチングを必ずコストの小さいものに置き換えられるなら、コストが最小のマッチングには交差がない。

```lean
theorem no_crossing_of_minimal {M : Type}
  (cost : M → Nat)
  (crosses : M → Prop) (m : M)
  (hmin : IsMinimum cost m)
  (improve : crosses m → ∃ t, cost t < cost m) :
  ¬ crosses m := by
  sorry
```

`m` に交差があると仮定すると、`improve` から `cost t < cost m` となる `t` が得られます。一方、最小性 `hmin t` から `cost m ≤ cost t` が従い、矛盾します。交差を解消してコストを下げられるという幾何学的な議論は `improve` にまとめています。Mathlib は使いません。

## 保存済みの解答を検査する

Ubuntu 24.04、Lean 4.37.1 で動作を確認しました。Git と [Elan](https://lean-lang.org/install/) を用意し、Comparator は一般ユーザーで実行します。Beam の起動は不要です。

```bash
sudo apt install bubblewrap jq
git clone https://github.com/rikitoro/NcmBeam.git
cd NcmBeam
bash beam_scripts/ncm_judge.sh
```

`judgement = accepted` が合格です。今回の解答では `sandboxed = true` で、Lean default、Lean paranoid、lean4lean、nanoda、con-leche、con-ron の6件すべてが `success` になりました。

[検査スクリプト](beam_scripts/ncm_judge.sh) は、出題・共有定義・設定の7ファイルと手元の解答を毎回新しいディレクトリにコピーします。解答以外の7ファイルが [4306097](https://github.com/rikitoro/NcmBeam/tree/43060976682ddc91e89b832388b5e5b1acd94210) と一致することを SHA-256 で確認し、既存の `.lake` がない状態で `lake comparator --paranoid --json` を実行します。詳細は表示された保存先の `report.json` に残ります。

### ビルドに通る誤答も試す

次の2つは検査用コピーの解答だけを変更します。どちらも終了コード `1` が期待されます。

```bash
bash beam_scripts/ncm_judge.sh sorry
bash beam_scripts/ncm_judge.sh mismatch
```

| 解答 | `compare_statements` | `check_axioms` | `judgement` |
| --- | --- | --- | --- |
| 保存済みの証明 | success | success | accepted |
| 証明に `sorry` を残す | success | failure | failure |
| 同じ定理名で `True` を証明する | failure | skipped | failure |

3件ともビルドは成功します。解答に `sorry` があると、命題は一致しても、許可されていない公理 `sorryAx` が検出されます。命題を `True` に変えると、出題との比較で検査が終了します。出題側の `Challenge.lean` には `sorry` を残しておきます。

## 証明を一手ずつ生成する

### 1. 端末 A で実験用コピーを作り、Beam を起動する

Python スクリプトは、解答に単独行の `sorry` が1つある状態から開始します。元の解答を残すため、リポジトリのルートで次を実行し、隣に新しい実験用ディレクトリを作ります。

```bash
demo=$(mktemp -d ../NcmBeam-demo.XXXXXXXX) &&
  cp -R NcmBeam NcmBeam.lean Challenge.lean beam_scripts comparator.json \
    lakefile.lean lake-manifest.json lean-toolchain "$demo/" &&
  cp Challenge.lean "$demo/Solution.lean" &&
  cd "$demo" &&
  printf 'cd %q\n' "$PWD" &&
  lake build NcmBeam Challenge Solution &&
  "$(lean --print-prefix)/bin/lean-beam" serve
```

### 2. 端末 B で証明状態を観察する

端末 A は起動したままにします。端末 B で、手順1の最初に表示された `cd` コマンドを実行してから、次を試します。ここでは Python 3 の標準ライブラリだけを使い、解答は変更しません。

```bash
python3 -B beam_scripts/beam_core.py
python3 -B beam_scripts/beam_state.py
python3 -B beam_scripts/beam_openai.py
```

| スクリプト | 観察できること |
| --- | --- |
| [beam_core.py](beam_scripts/beam_core.py) | 用意した候補が失敗しても、同じ証明状態から次の手を試せる。2回の `NG` は意図したもの |
| [beam_state.py](beam_scripts/beam_state.py) | ゴールと仮定をもとに次の手を選ぶ。ゴールが `False` のままでも、仮定に `t` と `ht` が加わる |
| [beam_openai.py](beam_scripts/beam_openai.py) | 引数なしでは、初回のリクエスト内容を送信前に確認できる |

### 3. 端末 B で証明を保存する

次のどちらかを実行します。`--write` を外すと、候補の表示までで終了します。

#### 保存済みの3手を再現する（API 不使用）

```bash
python3 -B beam_scripts/beam_openai.py --replay --write <<'LEAN'
intro hx
obtain ⟨t, ht⟩ := improve hx
exact (Nat.lt_irrefl _ (Nat.lt_of_le_of_lt (hmin t) ht))
LEAN
```

#### OpenAI API に次の一手を提案させる（従量課金）

既存の仮想環境を使う場合は、先頭の2行を省略できます。Ubuntu で `venv` が使えない場合は、先に `sudo apt install python3-venv` を実行してください。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U openai
python3 -B beam_scripts/beam_openai.py --live --write
```

`OPENAI_API_KEY` が未設定なら、実行時にキーを非表示で入力します。既定は `--model gpt-5.4-mini --max-calls 6` です。現在のゴールや仮定、採用済みの手を送信します。候補が失敗した場合は、同じ証明状態から失敗理由を添えて再度問い合わせます。失敗した候補も回数に含みます。

### 4. 保存した証明をビルドし、検査する

`goals = []` になると、採用した手をつなげて最初から再試行します。`--write` 指定時は元の解答を `.lake/beam-backups/` に退避し、`sorry` を証明に置き換えて、Beam でエラーと未解決項目がないことを確認します。

端末 B で「保存完了」を確認したら、Beam を停止して検査します。

```bash
"$(lean --print-prefix)/bin/lean-beam" --root "$PWD" stop
lake build Solution
bash beam_scripts/ncm_judge.sh
```

別の方法で再生成するときは、元のリポジトリで手順1から始めます。

## ファイル構成

| ファイル | 役割 |
| --- | --- |
| [NcmBeam/Basic.lean](NcmBeam/Basic.lean) / [NcmBeam.lean](NcmBeam.lean) | 最小性 `IsMinimum cost m := ∀ t, cost m ≤ cost t` の定義と読み込み |
| [Challenge.lean](Challenge.lean) / [Solution.lean](Solution.lean) | 比較の基準となる出題と、証明を保存する解答 |
| [beam_scripts/](beam_scripts/) | 証明状態の取得、候補の試行、証明の生成・保存と検査 |
| [comparator.json](comparator.json) | 比較する定理と許可する公理（`propext`、`Quot.sound`、`Classical.choice`） |
| [lakefile.lean](lakefile.lean) / [lean-toolchain](lean-toolchain) | ビルド対象と Lean のバージョン |
