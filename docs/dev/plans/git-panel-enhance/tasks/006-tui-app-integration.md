---
id: "006"
title: "TuiApp に on_git_info_panel_file_chosen ハンドラを追加し統合テストを通す"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: medium
---

# Task: TuiApp に on_git_info_panel_file_chosen ハンドラを追加し統合テストを通す

## Goal

`TuiApp` に `GitInfoPanel.FileChosen` 受信ハンドラを追加し、(1) 中央 `FileViewPane` を当該パスへ更新、(2) `_ExplorerTree.reveal_path()` で左 Tree を同期させる（FR-07）。実 git リポジトリでの統合テストでクリック連動を検証する。

## Interfaces

```python
# 🔵 PRD §5.3.5
def on_git_info_panel_file_chosen(
    self, event: GitInfoPanel.FileChosen
) -> None:
    self.current_path = event.path
    if (tree := self._try_query(_ExplorerTree)) is not None:
        tree.reveal_path(event.path)
```

> 信号機: 🔵（PRD §5.3.5 にコードまで明記・既存 `_try_query` ヘルパに準拠）

## Test Strategy

`tests/test_tui_app_git_panel.py` を新規作成する。`tmp_path` に実 git リポジトリを構築する。

- [ ] **セットアップ用フィクスチャ**: `tmp_path` で `git init` → `commit` → 1 ファイル modify + 1 ファイル untracked 追加。`subprocess.run` を直接実行（既存テストで `_run_git` をテスト対象にしないパターンと同様）
- [ ] **クリック連動シナリオ**:
  - `TuiApp(initial_path=tmp_path)` を `Pilot` で起動
  - `GitInfoPanel` 内 OptionList の特定行を `pilot.press("down")` + `pilot.press("enter")` で選択
  - 検証 1: `app.current_path` が選択ファイルの絶対パスに更新される
  - 検証 2: `_ExplorerTree.cursor_node.data.path` が同パスを指す
  - 検証 3: `FileViewPane` が当該ファイル内容を表示している（`pane.query_one(TextArea).text` を確認）
- [ ] **linked worktree シナリオ**:
  - `tmp_path` に `git worktree add ../linked` でリンクを作成
  - その worktree cwd で `TuiApp` を起動
  - `GitInfoPanel` のヘッダが `🌴 <branch>` 表記を含むことを確認
- [ ] **非 git ディレクトリシナリオ**:
  - `tmp_path` で git init せずに `TuiApp` 起動 → ヘッダ `(not a git repo)` のみ・OptionList が表示されない（or display=False）
  - クリック試行不能でも例外なし
- [ ] **既存 Ctrl+G 動作の regression**:
  - `pilot.press("ctrl+g")` でヘッダ + OptionList + Tree が再構築されることをスナップショット比較

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:247-259`（`action_refresh_git` / `on_file_view_pane_saved` / `_refresh_tree_git_status`）
  - `src/aidd_fv/commands/tui_app.py:43`（`GitInfoPanel` import）
  - `src/aidd_fv/commands/tui_app.py:40`（`_ExplorerTree` re-export — そのまま使える）
- 実装のヒント:
  - ハンドラは `on_file_view_pane_saved` の隣（既存 git 関連ハンドラのまとまり）に追加すると一貫する。
  - `self._try_query(_ExplorerTree)` のパターンは既に `_refresh_tree_git_status` で使われているので踏襲。
  - `current_path` の setter は既存（reactive または property）— `on_file_view_pane_saved` での更新先を確認してから流用する。
  - **行数増加**: ハンドラ 4-5 行のみ追加。tui_app.py が 398 行 → 403 行程度になる。本 plan では 250 行制限を撤廃しているので問題なし。
- 注意事項:
  - 既存の `Ctrl+G` / `FileViewPane.Saved` 経路は変更しない（NFR-06 / FR-09）。
  - `event.path` は GitInfoPanel 側で `Path` に変換済の絶対パス（004 の `OptionList` option id 経由）— 追加の resolve 不要。
  - 統合テストは Textual `Pilot` の `app.message_log` をチェックする方法と、各 widget の状態を直接 query する方法を併用すると安定する。

## Files

- 新規: `tests/test_tui_app_git_panel.py`
- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_git_panel.py`
