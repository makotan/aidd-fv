---
id: "005"
title: "pilot 統合テスト (E2E ナビゲーションシナリオ)"
status: done
priority: 3
dependencies: ["003", "004"]
estimated_complexity: medium
---

# Task: pilot 統合テスト (E2E ナビゲーションシナリオ)

## Goal

`textual.pilot` を用いて、ユーザ操作起点での「戻る／進む」フローを E2E で検証する。キーバインド・ボタンクリックの両系統で同等動作になること、mode 上書きとカーソル復元、worktree 切替後のクリアまで含めた振る舞いを保証する。PRD §10 の「統合テスト本数 ≥ 6」を満たす。

## Interfaces

```python
# tests/test_tui_history_navigation.py (新規)
import pytest
from textual.pilot import Pilot

# fixtures: tmp_path に複数のテキストファイルを用意した root を返す
# (既存 conftest.py の TUI 起動 helper を再利用)
```

## Test Strategy

以下 6 ケース以上を pilot ベースで実装する:

- [ ] **TC-1 直前ファイルへの復帰 (キー)**: A 選択 → B 選択 → `Ctrl+[` で current_path == A、view モードで開く
- [ ] **TC-2 進む (キー)**: TC-1 の状態から `Ctrl+]` で current_path == B
- [ ] **TC-3 3 段ナビ**: A → B → C → `Ctrl+[`×2 で current_path == A、`Ctrl+]` で current_path == B
- [ ] **TC-4 mode 上書き**: A の view → A の Diff タブ切替 → B 選択 → `Ctrl+[` で A の `#tabs.active == "diff-tab"` で復元される
- [ ] **TC-5 ボタンクリック**: pilot.click("#history-back") で TC-1 と同等動作 / `#history-forward` で進む
- [ ] **TC-6 履歴端 disabled**: 起動直後に `#history-back.disabled == True`、A → B 後に `#history-back.disabled == False` / `#history-forward.disabled == True`、A → B → back 後に両方 enabled、A → B → back → forward で戻る側 enabled / 進む側 disabled
- [ ] **TC-7 forward 破棄**: A → B → back → 新規 C で forward 空になり `#history-forward.disabled == True`
- [ ] **TC-8 worktree 切替後クリア**: ファイル選択数件後に worktree 切替 → ◀ ▶ ボタン両方 disabled、`Ctrl+[` ノーオペ
- [ ] **TC-9 カーソル復元**: A の 10 行目にカーソル移動 → B 選択 → back で A の cursor_location[0] == 9 (0-origin)
- [ ] **TC-10 (任意) 削除済みファイルへの back**: ファイル A 削除後に back → notification 表示 or 無操作 (実装方針に合わせて検証)

実行コマンド: `uv run pytest tests/test_tui_history_navigation.py -v`

## Implementation Notes

- pilot 起動の boilerplate は既存 `tests/test_tui_history_navigation_unit.py` (タスク 003 で作成) や `tests/test_search_result_panel_jump.py` を参考にする。
- ファイル切替は `app.current_path = path` 直接代入で十分 (実環境では `_ExplorerTree` 経由だが、本テストでは current_path reactive 起点の動作確認に集中する)。
- `Ctrl+[` のキー入力は `await pilot.press("ctrl+left_square_bracket")` で送れるか要確認。送れない場合は `app.action_history_back()` 直接呼び出しに置換 (キーバインドの存在は別途 BINDINGS リストで確認)。
- `Button.Pressed` は `await pilot.click("#history-back")` でトリガー。
- mode 復元の検証は `app.query_one(FileViewPane).query_one("#tabs", TabbedContent).active` の値で判定する。
- `_navigating` フラグの正しい挙動 (二重 push なし) は単体テスト側で網羅済みなので E2E では assert を増やしすぎない。

## Files

- 新規テスト: `tests/test_tui_history_navigation.py`
- 既存テスト破壊ゼロを `uv run pytest` 全件で確認する
