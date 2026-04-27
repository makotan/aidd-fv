---
id: "009"
title: "TuiApp worktree 切替の E2E 統合テスト"
status: done
priority: 3
dependencies: ["008"]
estimated_complexity: high
---

# Task: TuiApp worktree 切替の E2E 統合テスト

## Goal

`pilot` ベースで TuiApp の worktree 切替フロー（clean / dirty / discard / cancel / save）を
end-to-end 検証する（PRD §7.3）。

## Interfaces

新規 API は無し。既存の `Pilot` / `tmp_path` / `monkeypatch` を使ってシナリオを組み立てる。

```python
# tests/test_tui_app_worktree_switch.py
@pytest.fixture
def fake_worktrees(monkeypatch) -> list[Worktree]:
    """list_worktrees をモックし 2 個の worktree を返す"""

async def test_clean_switch_updates_all_panels(fake_worktrees, tmp_path) -> None: ...
async def test_dirty_switch_shows_confirm_dialog(...) -> None: ...
async def test_dirty_discard_proceeds_with_switch(...) -> None: ...
async def test_dirty_cancel_rolls_back_select(...) -> None: ...
async def test_dirty_save_persists_then_switches(...) -> None: ...
async def test_switch_to_missing_path_shows_error(...) -> None: ...
```

## Test Strategy

- [ ] **clean 切替**: `dirty=False` で Select 変更 → root / Tree / GitInfoPanel が new_path に更新、
      `current_path is None`、ConfirmDialog は表示されない
- [ ] **dirty 切替で Confirm 表示**: `dirty=True` で Select 変更 → `WorktreeSwitchConfirmDialog` が
      `app.screen_stack` のトップに積まれる
- [ ] **discard**: ConfirmDialog で `d` キー → root が new_path に切替、ファイル変更は破棄
- [ ] **cancel**: ConfirmDialog で `Esc` → root は変わらず、`Select.value == old_path`、
      ロールバックによる二重 Changed が起きない（pilot で event 数を観測）
- [ ] **save**: ConfirmDialog で `s` キー → save → ファイルが保存され、root が new_path に切替
- [ ] **存在しないパス**: 切替先 worktree path を消してから切替試行 → notify_error + ロールバック
- [ ] **パフォーマンス**（任意・smoke）: worktree 10 個で `refresh_status` の所要が 100ms 以下

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_toggle_e2e.py` — pilot ベースの E2E パターン
  - `tests/test_tui_app_pane_persistence.py` — tmp_path + AppConfig 永続化テスト
  - `tests/conftest.py` のフィクスチャ（CliRunner / tmp_path 拡張）
- 実装のヒント:
  - `list_worktrees` を monkeypatch で固定値に置換すると subprocess 不要で高速
  - 実 git リポジトリでの動作は最小 1 ケースだけ smoke として残す案もある（任意）
  - dirty 状態は `FileViewPane._loaded` をセット後 `text_area.text = "..."` で発生
  - `Pilot.press("d")` でモーダル内キーバインドが発火。`pilot.pause()` で reactive 反映を待つ
- 注意事項:
  - Modal の dismiss → callback 経路は async なので `await pilot.pause()` を挟む
  - save 経路は `Saved` Message を待つ必要あり（`pilot.pause()` で吸収可能）

## Files

- 新規: `tests/test_tui_app_worktree_switch_e2e.py` (E2E 7 シナリオを集約)
- 変更:（無し）
- テスト: `tests/test_tui_app_worktree_switch.py` (006/008 単体)
  + `tests/test_tui_app_worktree_switch_e2e.py` (009 pilot E2E)

IMPL_SUCCESS
