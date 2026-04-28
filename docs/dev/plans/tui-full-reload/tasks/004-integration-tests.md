---
id: "004"
title: "Pilot 統合テストを追加"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: medium
---

# Task: Pilot 統合テストを追加

## Goal

Textual Pilot を使い、`Ctrl+R` で全体リロードが期待どおり動作することを E2E でガードする。
PRD §7.2 の各シナリオを自動テストとして固定する。

## Interfaces

```python
# 🔵 tests/test_tui_full_reload_e2e.py (新規)
# Textual Pilot ベース。既存の tests/test_tui_app_*.py パターンを踏襲する。

# シナリオ別テスト関数 (例):
async def test_ctrl_r_reflects_added_file(tmp_path) -> None: ...
async def test_ctrl_r_reflects_removed_file(tmp_path) -> None: ...
async def test_ctrl_r_clears_search_results(tmp_path) -> None: ...
async def test_ctrl_r_preserves_expansion_best_effort(tmp_path) -> None: ...
async def test_ctrl_r_preserves_current_path_selection(tmp_path) -> None: ...
async def test_ctrl_r_does_not_crash_on_externally_deleted_path(tmp_path) -> None: ...
```

> 信号機: 🔵 PRD §7.2 で各シナリオが具体化済み。🟡 best-effort 維持の判定基準 (「主要な展開が維持される」) は完全一致を要求しないこと。

## Test Strategy

PRD §7.2 のシナリオを 1:1 でカバー:

- [ ] **追加反映**: tmp ディレクトリで `aidd-fv tui` 相当を起動 → 外部で新規ファイルを `tmp_path / "new.txt"` に作成 → `await pilot.press("ctrl+r")` → ツリーに `new.txt` が出現することを assert
- [ ] **削除反映**: 既存ファイルを起動後に削除 → `Ctrl+R` → ツリーから消えることを assert
- [ ] **検索結果クリア**:
  - 起動後、`SearchResultPanel.update(SearchResult)` を直接呼んでヒットを表示 (rg 実行はモック化)
  - `Ctrl+R` 後、`#files` / `#matches` の OptionList が空になっていることを assert
- [ ] **展開保持 (best-effort)**:
  - サブディレクトリを 1〜2 階層展開した状態で `Ctrl+R`
  - reload 完了後 (worker 完了待ち) に「少なくとも先頭の 1 階層は再展開されている」ことを assert (完全一致は要求しない)
- [ ] **current_path 維持**: ファイルを開いた状態で `Ctrl+R` → reload 後も `app.current_path` が同一 `Path` で、`#file-view-path` 表示が変わらないことを assert
- [ ] **削除パスでクラッシュしない**:
  - サブディレクトリを展開した状態で当該ディレクトリを `shutil.rmtree` で削除 → `Ctrl+R` → アプリが落ちず、ツリーから当該パスが消えていることを assert
- [ ] **既存 Ctrl+R テストの回帰確認**: 既存 `tests/test_tui_app_*.py` が落ちないこと (ファイル再読込シナリオが残存している場合)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_pane_size.py` — Pilot ベースの起動パターン
  - `tests/test_tui_app_toggle_e2e.py` — `await pilot.press(...)` + 状態 assert のパターン
  - `tests/conftest.py` — フィクスチャ (tmp_path / cli ヘルパ)
- 実装のヒント:
  - worker 完了の待機: `await pilot.pause()` を複数回 or `await app.workers.wait_for_complete()` (Textual API) を活用
  - search panel テストは rg 起動を回避するため `SearchResultPanel.update()` をテスト内で直接呼んで状態を作る
  - 展開保持テストは Textual の DirectoryTree のノード巡回で `is_expanded` を assert する (`_collect_expanded_paths` を再利用しても良い)
- 注意事項:
  - tmp_path を `cwd` ベースで使うため、`set_cwd` 周りの既存ヘルパに合わせる
  - flaky を避けるため、ファイル追加・削除後は `await asyncio.sleep(0.05)` 等の小休止を入れず、`pilot.pause()` で Textual のイベントループに任せる

## Files

- 新規: `tests/test_tui_full_reload_e2e.py`
- 変更: 既存 `tests/test_tui_app_*.py` のうち `Ctrl+R` 期待値が「ファイルのみ」前提のもの (もしあれば期待値を新仕様に更新)
- テスト: 同上
