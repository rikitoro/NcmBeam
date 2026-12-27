import json
import os
from pathlib import Path
import subprocess
import sys

SOURCE = Path("Solution.lean")

# 1行が1手分。候補を左から試し、成功した手だけを次の入力に使う。
# 2手目と3手目の先頭には、型が合わない候補を意図的に入れた。
CANDIDATES = [
    ["intro hcross"],
    ["exact hmin", "obtain ⟨t, ht⟩ := improve hcross"],
    ["exact ht", "exact Nat.not_lt_of_ge (hmin t) ht"],
]


def find_beam():
    if os.environ.get("BEAM"):
        return os.environ["BEAM"]
    prefix = subprocess.check_output(["lean", "--print-prefix"], text=True).strip()
    return str(Path(prefix) / "bin" / "lean-beam")


def call(beam, command, *args, parent=None):
    """run-with と release には、保存した応答全体を標準入力から渡す。"""
    proc = subprocess.run(
        [beam, command, str(SOURCE), *args],
        input=json.dumps(parent, ensure_ascii=False) if parent is not None else "",
        capture_output=True, text=True, timeout=120,
    )
    try:
        reply = json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError(f"{command}: {proc.stderr or proc.stdout or 'JSON 応答なし'}") from exc

    if reply.get("ok") is not True:
        raise RuntimeError(f"{command}: {reply.get('error', reply)}")
    # タクティクの不成立だけは次の候補に進める。通信障害などは中止する。
    rejected = (command in ("run-at-handle", "run-with")
                and reply["result"].get("success") is False)
    if command == "release" and isinstance(reply.get("result"), dict):
        if reply["result"].get("released") is False or reply["result"].get("success") is False:
            raise RuntimeError(f"release: {reply}")
    if proc.returncode != 0 and not rejected:
        raise RuntimeError(f"{command}: {proc.returncode} {proc.stderr} {reply}")
    return reply


def solve(beam, version, line, col, handles):
    parent = None
    proof = []
    for step, choices in enumerate(CANDIDATES, 1):
        for tactic in choices:
            if parent is None:
                reply = call(beam, "run-at-handle", version, line, col, tactic)
            else:
                reply = call(beam, "run-with", "-", tactic, parent=parent)

            result = reply["result"]
            if result.get("next_handle") is not None:
                handles.append(reply)
            if result["success"] is False:
                print(f"  NG  {tactic}")
                for msg in result.get("messages", []):
                    print("     ", msg.get("text", msg) if isinstance(msg, dict) else msg)
                continue  # parent は更新しない
            if result["success"] is not True:
                raise RuntimeError(f"不明な応答 {reply}")
            goals = result["proof_state"]["goals"]
            if not isinstance(goals, list):
                raise RuntimeError(f"ゴール一覧を取得できません {reply}")
            print(f"  H{step}  {tactic}  →  goals = {[g['target'] for g in goals]}")
            proof.append(tactic)
            if not goals:
                return proof
            if result.get("next_handle") is None:
                raise RuntimeError("ゴールが残っていますが、次のハンドルがありません")
            parent = reply
            break
        else:
            raise RuntimeError(f"{step} 手目の候補がすべて失敗しました")
    raise RuntimeError("候補を使い切ってもゴールが残っています")


def main():
    original = SOURCE.read_bytes()
    lines = original.decode("utf-8").splitlines()
    holes = [(i, row.index("sorry")) for i, row in enumerate(lines)
             if row.strip() == "sorry"]
    if len(holes) != 1 or not any("theorem no_crossing_of_minimal " in s for s in lines):
        raise RuntimeError("core 課題の初期版（単独行の sorry が1つ）を想定しています")
    line, col = map(str, holes[0])
    beam = find_beam()
    sync = call(beam, "sync")
    version = str(sync["result"]["version"])
    print(f"{SOURCE}  version={version}  line={line}  character={col}")
    handles = []
    failed = 0
    try:
        proof = solve(beam, version, line, col, handles)
    finally:
        for reply in reversed(handles):
            try:
                call(beam, "release", "-", parent=reply)
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                failed += 1
                print(f"ハンドル解放に失敗  {exc}", file=sys.stderr)
        print(f"release  {len(handles) - failed}/{len(handles)}")
    if SOURCE.read_bytes() != original:
        raise RuntimeError("試行中に Solution.lean が変更されました。再確認してください")
    print("\n証明候補（Solution.lean は変更なし）")
    for tactic in proof:
        print("  " + tactic)
    return int(failed != 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, subprocess.SubprocessError, KeyError, TypeError) as error:
        sys.exit(f"中止  {error}")
