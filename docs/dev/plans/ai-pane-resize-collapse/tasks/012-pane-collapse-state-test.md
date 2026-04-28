---
id: "012"
title: "tests/test_pane_collapse_state.py で状態遷移ヘルパの単体テストを追加"
status: done
priority: 3
dependencies: ["008", "010", "011"]
estimated_complexity: medium
---

# Task: tests/test_pane_collapse_state.py で状態遷移ヘルパの単体テストを追加

## Goal

`toggle_pane_collapse` / `collapse_pane` / `expand_pane` / `update_collapse_button_labels` の単体テストを追加する。mutual exclusion / ボタンラベル / ヘルパ単独呼出をカバー。

## Interfaces

```python
# tests/test_pane_collapse_state.py
import pytest
from textual.widgets import Button
from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.tui_pane_state import (
    collapse_pane,
    expand_pane,
    toggle_pane_collapse,
    update_collapse_button_labels,
)


@pytest.mark.asyncio
async def test_collapse_pane_adds_class_and_records_height(): ...

@pytest.mark.asyncio
async def test_expand_pane_removes_class_and_restores_height(): ...

@pytest.mark.asyncio
async def test_toggle_pane_collapse_alternates_state(): ...

@pytest.mark.asyncio
async def test_mutual_exclusion_when_other_already_collapsed(): ...

@pytest.mark.asyncio
async def test_no_simultaneous_collapsed_state(): ...

@pytest.mark.asyncio
async def test_button_labels_sync_with_state(): ...
```

> 信号機: 🔵 (PRD §3.1 FR-004 受入基準準拠)

## Test Strategy

- [ ] `collapse_pane(app, "git")` 後、`#git.has_class("collapsed") == True` かつ `app._last_git_height` に元の高さが退避される
- [ ] `expand_pane(app, "git")` 後、`.collapsed` が外れ `#git.styles.height` が `_last_git_height` の値に戻る
- [ ] `toggle_pane_collapse(app, "git")` を 2 回呼ぶと collapsed → expanded → collapsed の遷移
- [ ] `#ai` collapsed 状態で `toggle_pane_collapse(app, "git")` を呼ぶと、最終状態は `#ai.collapsed=False, #git.collapsed=True`
- [ ] mutual exclusion 中、両方 collapsed の状態が一瞬たりとも観察されない (中間状態 query で確認)
- [ ] `update_collapse_button_labels` 後、`#collapse-git` / `#collapse-ai` の label が状態に対応する文字列 (▼/▲) に切り替わる
- [ ] `toggle_pane_collapse` が `schedule_save_pane_state` を呼ぶ (mock で検証)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_pane_persistence.py` (TuiApp + Pilot のテスト雛形)
  - `tests/test_tui_app_toggle.py` (Ctrl+B トグルテスト)
- 実装のヒント:
  - `async with TuiApp(...).run_test() as pilot: ...` の Pilot パターンで `query_one` / `has_class` を使う
  - mutual exclusion 「中間状態」検証は、`expand_pane` が同期完了する前提のため両方 collapsed が論理的に発生しないことをコードリーディングで補強
- 注意事項: Pilot のヘッドレスモード固有の制約 (Button.press のシミュレーション方法等) に注意

## Files

- 新規: `tests/test_pane_collapse_state.py`
