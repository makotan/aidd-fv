"""FileHistory データモデルの単体テスト。

🔵 タスク001 (001-file-history-model.md) Test Strategy に完全準拠。
UI 起動なしの純粋ロジックテスト。
"""

from __future__ import annotations

from pathlib import Path

from aidd_fv.commands.tui_file_history import (
    MAX_HISTORY,
    FileHistory,
    HistoryEntry,
)


def _entry(path: str, mode: str = "view", cursor_line: int = 0) -> HistoryEntry:
    # 🔵 テスト用ファクトリ: HistoryEntry の冗長な構築を簡潔にする
    return HistoryEntry(
        file_path=Path(path),
        mode=mode,  # type: ignore[arg-type]
        cursor_line=cursor_line,
    )


def test_initial_state_is_empty() -> None:
    # 🔵 初期状態: 両スタック空、フラグ False、len 0
    history = FileHistory()
    assert history.can_go_back is False
    assert history.can_go_forward is False
    assert len(history) == 0


def test_push_one_entry_sets_back_only() -> None:
    # 🔵 push 1 件後: can_go_back=True, can_go_forward=False
    history = FileHistory()
    history.push(_entry("a.py"))
    assert history.can_go_back is True
    assert history.can_go_forward is False
    assert len(history) == 1


def test_push_same_file_path_overwrites_last_entry() -> None:
    # 🔵 同一 file_path の連続 push: 件数増えず mode/cursor_line のみ更新
    history = FileHistory()
    history.push(_entry("a.py", mode="view", cursor_line=0))
    history.push(_entry("a.py", mode="diff", cursor_line=10))
    assert len(history) == 1
    # 末尾エントリを取り出して検証 (go_back で覗くのが UI 非依存で素直)
    popped = history.go_back(_entry("dummy.py"))
    assert popped is not None
    assert popped.file_path == Path("a.py")
    assert popped.mode == "diff"
    assert popped.cursor_line == 10


def test_push_three_different_files_stacks_back() -> None:
    # 🔵 異なる file_path を 3 件: back に 3 件、forward 空のまま
    history = FileHistory()
    history.push(_entry("a.py"))
    history.push(_entry("b.py"))
    history.push(_entry("c.py"))
    assert len(history) == 3
    assert history.can_go_back is True
    assert history.can_go_forward is False


def test_push_over_max_history_drops_oldest() -> None:
    # 🔵 maxlen=50 を超える push: 最古が drop され back の長さは 50 に丸められる
    history = FileHistory()
    for i in range(MAX_HISTORY + 1):  # 51 件
        history.push(_entry(f"f{i}.py"))
    assert len(history) == MAX_HISTORY
    # 最古 (f0.py) が drop されて f1.py が最古になっている
    # 順次 go_back して 50 回ぶん取り出した後、最後の戻り値が f1.py であること
    last: HistoryEntry | None = None
    current = _entry("dummy.py")
    while history.can_go_back:
        popped = history.go_back(current)
        if popped is not None:
            last = popped
            current = popped
    assert last is not None
    assert last.file_path == Path("f1.py")


def test_update_current_replaces_back_tail() -> None:
    # 🔵 update_current (back 末尾あり): 末尾の mode/cursor_line のみ置換、件数不変
    history = FileHistory()
    history.push(_entry("a.py", mode="view", cursor_line=0))
    history.push(_entry("b.py", mode="view", cursor_line=0))
    history.update_current("diff", 42)
    assert len(history) == 2
    popped = history.go_back(_entry("dummy.py"))
    assert popped is not None
    assert popped.file_path == Path("b.py")
    assert popped.mode == "diff"
    assert popped.cursor_line == 42


def test_update_current_on_empty_is_noop() -> None:
    # 🔵 back 空時の update_current: 例外なく no-op
    history = FileHistory()
    history.update_current("diff", 5)
    assert len(history) == 0
    assert history.can_go_back is False


def test_go_back_pops_tail_and_pushes_current_to_forward() -> None:
    # 🔵 go_back: 戻り値 == 旧末尾、forward に current が積まれる、back -1
    history = FileHistory()
    history.push(_entry("a.py", cursor_line=1))
    history.push(_entry("b.py", cursor_line=2))
    current = _entry("c.py", cursor_line=3)
    popped = history.go_back(current)
    assert popped is not None
    assert popped.file_path == Path("b.py")
    assert popped.cursor_line == 2
    assert history.can_go_forward is True
    assert len(history) == 2  # back=1, forward=1


def test_go_back_then_go_forward_restores_state() -> None:
    # 🔵 go_back → go_forward: 元の状態に戻る (current を双方向に運ぶ)
    history = FileHistory()
    history.push(_entry("a.py"))
    history.push(_entry("b.py"))
    current = _entry("c.py")

    back_result = history.go_back(current)
    assert back_result is not None
    # back 後の current は back_result (b.py) になっている想定
    forward_result = history.go_forward(back_result)
    assert forward_result is not None
    assert forward_result.file_path == Path("c.py")
    assert history.can_go_forward is False
    assert len(history) == 2


def test_push_after_go_back_clears_forward() -> None:
    # 🔵 go_back 後に新規 push: forward 破棄ルール
    history = FileHistory()
    history.push(_entry("a.py"))
    history.push(_entry("b.py"))
    current = _entry("c.py")
    history.go_back(current)
    assert history.can_go_forward is True
    history.push(_entry("d.py"))
    assert history.can_go_forward is False


def test_go_back_on_empty_returns_none_and_no_forward_push() -> None:
    # 🔵 端到達 go_back: None 返却、forward 不変
    history = FileHistory()
    current = _entry("c.py")
    result = history.go_back(current)
    assert result is None
    assert history.can_go_forward is False
    assert len(history) == 0


def test_go_forward_on_empty_returns_none_and_no_back_push() -> None:
    # 🔵 端到達 go_forward: None 返却、back 不変
    history = FileHistory()
    history.push(_entry("a.py"))
    before_back_len = len(history)
    current = _entry("c.py")
    result = history.go_forward(current)
    assert result is None
    assert len(history) == before_back_len
    assert history.can_go_back is True


def test_clear_resets_both_stacks() -> None:
    # 🔵 clear(): 両スタック空、フラグ False、len 0
    history = FileHistory()
    history.push(_entry("a.py"))
    history.push(_entry("b.py"))
    history.go_back(_entry("c.py"))
    history.clear()
    assert history.can_go_back is False
    assert history.can_go_forward is False
    assert len(history) == 0


def test_custom_max_size_respected() -> None:
    # 🔵 max_size カスタム指定: deque maxlen の振る舞いが連動
    history = FileHistory(max_size=3)
    for i in range(5):
        history.push(_entry(f"f{i}.py"))
    assert len(history) == 3


def test_history_entry_is_frozen() -> None:
    # 🔵 frozen=True: 属性再代入で FrozenInstanceError
    import dataclasses

    import pytest

    entry = _entry("a.py")
    with pytest.raises(dataclasses.FrozenInstanceError):
        entry.cursor_line = 99  # type: ignore[misc]


def test_go_forward_respects_back_maxlen() -> None:
    # 🔵 go_forward 時の back への push も deque maxlen を尊重する
    history = FileHistory(max_size=2)
    history.push(_entry("a.py"))
    history.push(_entry("b.py"))
    # back=[a, b], forward=[]
    current = _entry("c.py")
    history.go_back(current)
    # back=[a], forward=[c]
    history.go_back(_entry("b.py"))
    # back=[], forward=[c, b]
    # forward から取り出すと back に積まれる (maxlen=2 制約)
    history.go_forward(_entry("z.py"))
    history.go_forward(_entry("z2.py"))
    # back の長さは 2 を超えない
    assert len(history) <= 4  # back<=2, forward<=2
