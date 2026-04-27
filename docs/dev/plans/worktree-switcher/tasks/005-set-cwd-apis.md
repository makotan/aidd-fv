---
id: "005"
title: "子ウィジェットに set_cwd / set_root / clear API を追加"
status: done
priority: 2
dependencies: []
estimated_complexity: low
---

# Task: 子ウィジェットに set_cwd / set_root / clear API を追加

## Goal

`_ExplorerTree` / `FileViewPane` / `GitInfoPanel` に「外部から cwd を差し替える」公開メソッドを追加し、
TuiApp が private 属性に直接触らずに切替を実行できるようにする（PRD FR-07）。

## Interfaces

```python
# src/aidd_fv/commands/widgets/explorer_tree.py
class _ExplorerTree(DirectoryTree):
    def set_root(self, new_path: Path) -> None:    # 🔵 FR-07
        """tree の root を変更し reload する。
        - self.path = str(new_path)
        - self._root_resolved = new_path.resolve()
        - self._status_map = {}; self._dirty_dirs = set()
        - self.reload()
        """

# src/aidd_fv/commands/widgets/file_view_pane.py
class FileViewPane(Widget):
    def set_cwd(self, new_path: Path) -> None:     # 🔵 FR-07
        """diff の作業ディレクトリを更新し DiffView 配下も追従。"""
    def clear(self) -> None:                       # 🔵 FR-05
        """編集内容と current_path を破棄して空表示にする。
        - text_area.text = ""
        - self._loaded = None
        - self._current_path = None
        - self.dirty = False
        - changed_lines = {}
        - DiffView もクリア
        """

# src/aidd_fv/commands/widgets/git_info_panel.py
class GitInfoPanel(Vertical):
    def set_cwd(self, new_path: Path) -> None:     # 🔵 FR-07
        """self._cwd = new_path（refresh_status は呼ばない＝呼び側責務）"""
```

## Test Strategy

各ウィジェット個別のテストファイルに追加:

- [ ] `_ExplorerTree.set_root(new_path)` 後 `tree.path == str(new_path)`,
      `_root_resolved == new_path.resolve()`, `_status_map` が空辞書になる
- [ ] `_ExplorerTree.set_root` 呼び出しで `reload()` が起動する（pilot で root 配下表示が更新）
- [ ] `FileViewPane.set_cwd(new_path)` 後 `_cwd == new_path`、DiffView の `_cwd` も追従
- [ ] `FileViewPane.clear()` 後 `current_path is None`, `dirty == False`,
      `text_area.text == ""`, `changed_lines == {}`
- [ ] `GitInfoPanel.set_cwd(new_path)` 後 `_cwd == new_path`（refresh_status は呼ばない）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/explorer_tree.py:59-94` — 既存 `__init__` と
    `refresh_git_status` (cwd を `Path(self.path).resolve()` で再計算する慣習)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:58-79` — 既存 `__init__`
  - `src/aidd_fv/commands/widgets/file_view_pane.py:100-137` — `load_file` で `_loaded` /
    `_current_path` / `dirty` の更新パターン
  - `src/aidd_fv/commands/widgets/file_view_pane.py:80-96` — DiffView へ cwd 引き渡し
  - `src/aidd_fv/commands/widgets/git_info_panel.py:176-186` — 既存 `__init__`
- 実装のヒント:
  - `FileViewPane.clear` は `_suppress_changed += 1` を立ててから `text_area.text = ""` する
    （on_text_area_changed が dirty を立てないようにする）
  - DiffView 側にも `set_cwd` が必要かは要確認。`DiffView` の cwd 参照箇所を grep して必要なら
    `set_cwd` を追加する小修正を本タスクに含める
- 注意事項:
  - `refresh_status()` を呼ぶか否かは呼び側 (TuiApp `_apply_worktree_switch`) に委ねる設計とする
    （単体テストの責務分離）

## Files

- 新規:（無し）
- 変更:
  - `src/aidd_fv/commands/widgets/explorer_tree.py`
  - `src/aidd_fv/commands/widgets/file_view_pane.py`
  - `src/aidd_fv/commands/widgets/git_info_panel.py`
  - `src/aidd_fv/commands/widgets/diff_view.py`（必要に応じて `set_cwd` 追加）
- テスト:
  - `tests/test_explorer_tree.py`（既存があれば拡張、無ければ新規）
  - `tests/test_file_view_pane.py`（既存があれば拡張）
  - `tests/test_git_info_panel_select.py`（004 のファイル拡張）
