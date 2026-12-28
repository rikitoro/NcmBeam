#!/usr/bin/env bash
# NcmBeam / no_crossing_of_minimal 専用。プロジェクトのルートで実行する。
#   bash ncm_judge.sh            手元の Solution.lean を検査
#   bash ncm_judge.sh sorry      未証明の解答が拒否されるか確認
#   bash ncm_judge.sh mismatch   別の命題が拒否されるか確認
# テスト用の解答は検査ディレクトリのみに作る。終了コードは原則として Lake の値。
set -euo pipefail
umask 077
fail() { printf 'ERROR  %s\n' "$*" >&2; exit 2; }
mode=${1:-judge}
case "$mode" in judge|sorry|mismatch) ;; *) fail 'usage: bash ncm_judge.sh [judge|sorry|mismatch]' ;; esac
[[ $# -le 1 ]] || fail '引数は1つまでです'
[[ $EUID != 0 && $(uname -s) == Linux ]] || fail 'Linux の一般ユーザーで実行してください'
for cmd in lake git bwrap sha256sum jq; do
  command -v "$cmd" >/dev/null || fail "$cmd が見つかりません"
done
fixed=(Challenge.lean comparator.json lake-manifest.json lakefile.lean lean-toolchain NcmBeam.lean NcmBeam/Basic.lean)
for f in "${fixed[@]}" Solution.lean; do
  [[ -f "$f" && ! -L "$f" ]] || fail "NcmBeam 直下にある通常ファイルが必要です  $f"
done
out=$(mktemp -d "$(pwd -P).$mode.XXXXXXXX")
job="$out/project"
printf '検査結果の保存先  %s\n' "$out"
mkdir -p "$job/NcmBeam"
for f in "${fixed[@]}"; do cp -- "$f" "$job/$f"; done

# rikitoro/NcmBeam 43060976682ddc91e89b832388b5e5b1acd94210 の出題・共有定義・設定。
# 検査に使うコピー自体を確認し、変更のあった出題に対して合格を出さない。
cat > "$out/baseline.sha256" <<'HASHES'
83bd6bb22e4b65d9d1a49ce3ce318f263569ae4c2332f7bb97f45e300912e5c0  Challenge.lean
a05a15ef5611b9eaa34e1e912e7c3f595d67203d85df5ee7f4b46f7ce9952061  comparator.json
70aaede6b2c5f5f71c638699792eedb983e8069cb7d0500d84754677ca3c4833  lake-manifest.json
134f1744af2e366abc6d77918126ceb79fe280c4dde71e2f806cc42a25ae22fc  lakefile.lean
8fb7c58358b1b6d48fcc33c9b1346e0b3e1e0fca517e1e3c0f8d36860b75c205  lean-toolchain
215acad1ef0e6ef06842d96c6b1164f4c812685150e2fccb94c9b8d54e9e42cc  NcmBeam.lean
411e912e4ac431c7fed1db3869b6c4a49675d01ed6dfb51980053ddaceeaa8cb  NcmBeam/Basic.lean
HASHES
(cd "$job" && sha256sum --check --quiet "$out/baseline.sha256") ||
  fail '出題側が 4306097 の内容と異なります。対象のファイルを確認してください'
case "$mode" in
  judge) cp -- Solution.lean "$job/Solution.lean" ;;
  sorry) cp -- "$job/Challenge.lean" "$job/Solution.lean" ;;
  mismatch)
    printf '%s\n' 'import NcmBeam' '' \
      'theorem NoncrossingMatching.no_crossing_of_minimal : True := by' \
      '  trivial' > "$job/Solution.lean" ;;
esac

cd "$job"
sha256sum Solution.lean | tee "$out/solution.sha256"
[[ ! -e .lake ]] || fail '検査前の .lake が存在します'
# この場所で事前に lake build や lake update を実行しない。
unset COMPARATOR_BWRAP
printf '実行  lake comparator --paranoid --json\n'
rc=0
lake comparator --paranoid --json > "$out/report.json" 2> "$out/stderr.log" || rc=$?
printf '%s\n' "$rc" > "$out/exit-code"
cat "$out/stderr.log" >&2
printf 'lake comparator exit = %s\n' "$rc"
if ! jq -e '.judgement and .report' "$out/report.json" >/dev/null; then
  [[ "$rc" != 0 ]] && exit "$rc"
  fail 'Comparator の JSON レポートがありません'
fi
jq -r '
  "judgement          = \(.judgement)",
  "sandboxed          = \(.sandboxed)",
  "compare_statements = \(.report.compare_statements.judgement)",
  "check_axioms       = \(.report.check_axioms.judgement)",
  (.report.kernel_reports | to_entries[] | "  \(.key) = \(.value.judgement)"),
  ((.report | del(.config,.kernel_reports)) + .report.kernel_reports | to_entries[]
    | select(.value.judgement == "failure")
    | "FAILED  \(.key)\n\(.value.output | .str.string // .proc.stderr // .proc.stdout // .)")
' "$out/report.json"
if [[ "$rc" == 0 ]]; then
  jq -e '.judgement=="accepted" and .sandboxed==true
    and .report.compare_statements.judgement=="success"
    and .report.check_axioms.judgement=="success"
    and (.report.kernel_reports | length==6 and all(.[]; .judgement=="success"))' \
    "$out/report.json" >/dev/null || fail '想定した6種類の検査結果を確認できませんでした'
fi
exit "$rc"
