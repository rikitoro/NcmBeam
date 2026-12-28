"""STEP 7.2  NcmBeam の no_crossing_of_minimal を証明状態から解く。

beam_core.py と同じディレクトリに置き、プロジェクト直下で実行する。
    python3 beam_scripts/beam_state.py

Lean Beam は別端末で起動しておく。Solution.lean は変更しない。
"""

import re
import subprocess
import sys

from beam_core import SOURCE, call, find_beam


def normalize(text):
    """Lean の表示で、改行と連続する空白を1つの空白にそろえる。"""
    return " ".join(text.split())


def hypotheses(goal):
    return {name: normalize(h["type"])
            for h in goal["hyps"] for name in h["names"]}


def choose_tactic(goal):
    """この課題専用の3規則。手数や過去のタクティクは引数に取らない。"""
    target = normalize(goal["target"])
    hyps = hypotheses(goal)
    by_type = {ty: name for name, ty in hyps.items()}

    def fresh(base):
        while base in hyps:
            base += "'"
        return base

    # 規則1  否定を示すには、まず否定する命題を仮定する。
    if target in ("¬crosses m", "¬ crosses m"):
        return f"intro {fresh('hcross')}"

    if target == "False":
        # 規則2  小さい候補が既にある場合は、最小性と矛盾させる。
        # improve の型にも「<」が含まれるので、仮定の型全体を照合する。
        hmin = (by_type.get("IsMinimum cost m")
                or by_type.get("NoncrossingMatching.IsMinimum cost m"))
        for ht, ty in hyps.items():
            match = re.fullmatch(r"cost ([\w']+) < cost m", ty)
            if hmin and match:
                t = match.group(1)
                return f"exact Nat.not_lt_of_ge ({hmin} {t}) {ht}"

        # 規則3  交差の仮定から、より小さい候補と不等式を取り出す。
        hcross = by_type.get("crosses m")
        improve = by_type.get("crosses m → ∃ t, cost t < cost m")
        if hcross and improve and hmin:
            return f"obtain ⟨{fresh('t')}, {fresh('ht')}⟩ := {improve} {hcross}"

    raise RuntimeError(f"適用できる規則がありません。target={target}, hyps={hyps}")


def read_goals(reply):
    result = reply["result"]
    if result.get("success") is not True:
        raise RuntimeError(f"タクティク失敗  {result.get('messages', result)}")
    goals = result["proof_state"]["goals"]
    if not isinstance(goals, list) or len(goals) > 1:
        raise RuntimeError(f"単一ゴールの課題を想定しています。goals={goals}")
    return goals


def solve(beam, position, handles):
    # skip で初期状態を観察する。ここではハンドルを作らない。
    goals = read_goals(call(beam, "run-at", *position, "skip"))
    if not goals:
        raise RuntimeError("初期ゴールがありません")
    previous = {}
    parent = None
    proof = []
    for step in range(6):  # 無限ループ防止用。候補選択には使わない。
        goal = goals[0]
        current = hypotheses(goal)
        print(f"H{step}  ⊢ {goal['target']}")
        for name, ty in current.items():
            if previous.get(name) != ty:
                print(f"  + {name} : {ty}")

        tactic = choose_tactic(goal)
        print(f"  → {tactic}")
        if parent is None:
            reply = call(beam, "run-at-handle", *position, tactic)
        else:
            reply = call(beam, "run-with", "-", tactic, parent=parent)
        if reply["result"].get("next_handle") is not None:
            handles.append(reply)

        goals = read_goals(reply)
        proof.append(tactic)
        if not goals:
            print(f"H{step + 1}  goals = []")
            return proof
        if not reply["result"].get("next_handle"):
            raise RuntimeError("未解決のゴールがありますが、ハンドルがありません")
        previous, parent = current, reply
    raise RuntimeError("手数の上限に達しました")


def main():
    original = SOURCE.read_bytes()
    lines = original.decode("utf-8").splitlines()
    holes = [(str(i), str(row.index("sorry"))) for i, row in enumerate(lines)
             if row.strip() == "sorry"]
    if len(holes) != 1 or not any("theorem no_crossing_of_minimal " in s for s in lines):
        raise RuntimeError("この課題では Solution.lean に単独行の sorry が1つ必要です")
    beam = find_beam()
    version = str(call(beam, "sync")["result"]["version"])
    handles = []
    released = 0
    try:
        proof = solve(beam, (version, *holes[0]), handles)
    finally:
        for reply in reversed(handles):
            try:
                call(beam, "release", "-", parent=reply)
                released += 1
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                print(f"ハンドル解放失敗  {exc}", file=sys.stderr)
        print(f"release  {released}/{len(handles)}")
    if SOURCE.read_bytes() != original:
        raise RuntimeError("試行中に Solution.lean が変わりました")
    print("\n証明候補（Solution.lean は変更なし）")
    for tactic in proof:
        print("  " + tactic)
    return int(released != len(handles))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        sys.exit(f"中止  {exc}")
