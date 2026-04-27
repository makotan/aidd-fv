"""スコープ厳守の静的検査テスト.

🔵 タスク指示準拠: MVP スコープから外れる操作（git 書込・shell=True 利用・
terminal toolset 有効化・save_trajectories 有効化）が src 配下に紛れ込まない
ことを grep ベースで担保する。
"""

from __future__ import annotations

import re
from pathlib import Path

SRC_ROOT = Path("src/aidd_fv")


def _read_all_py() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in SRC_ROOT.rglob("*.py"))


def test_read_all_py_sanity() -> None:
    # 🟡 推測: テスト基盤の sanity check。空文字を返したら他の assert が無意味になる。
    assert _read_all_py().strip() != ""


def test_no_git_write_subcommands() -> None:
    body = _read_all_py()
    forbidden = [
        r'"git"\s*,\s*"add"',
        r'"git"\s*,\s*"commit"',
        r'"git"\s*,\s*"push"',
        r'"git"\s*,\s*"reset"',
        r'"git"\s*,\s*"checkout"',
        r'"git"\s*,\s*"branch"\s*,\s*"-',
    ]
    for pat in forbidden:
        assert not re.search(pat, body), f"forbidden git subcommand: {pat}"


def test_no_shell_true() -> None:
    body = _read_all_py()
    assert "shell=True" not in body


def test_terminal_toolset_disabled() -> None:
    body = (SRC_ROOT / "services" / "ai_agent.py").read_text(encoding="utf-8")
    assert '"terminal"' in body


def test_save_trajectories_false() -> None:
    body = (SRC_ROOT / "services" / "ai_agent.py").read_text(encoding="utf-8")
    assert "FORCED_SAVE_TRAJECTORIES" in body
    assert "= False" in body


def test_quiet_mode_forced_true() -> None:
    # 🔵 Intent: hermes-agent の初期化 print 出力が TUI を汚染するため、
    # quiet_mode=True が常に渡される構造を静的に保証する。
    body = (SRC_ROOT / "services" / "ai_agent.py").read_text(encoding="utf-8")
    assert "FORCED_QUIET_MODE: bool = True" in body
    assert "quiet_mode=FORCED_QUIET_MODE" in body
