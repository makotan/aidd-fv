# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-28 17:09

[← インデックスに戻る](./index.md)

---

## 調査1: 既存の Reload 関連実装

**実施日時**: 2026-04-28 17:09
**目的**: `Ctrl+R` の現状動作と関連 API の有無を把握する

### 調査方法
- `grep` で `reload` / `Ctrl+R` を検索
- `tui_app.py` の Bindings と `action_reload`、`_apply_worktree_switch` を Read
- `explorer_tree.py` を Read

### 調査結果
- **キーバインド**: `tui_app.py:77` `Binding("ctrl+r", "reload", "Reload")`
- **action_reload の実装**: `tui_app.py:274-276`

  ```python
  def action_reload(self) -> None:
      if (pane := self._try_query(FileViewPane)) is not None:
          pane.reload()
  ```
  → `FileViewPane.reload()` のみ呼んでいる。ツリーは触らない。

- **`_ExplorerTree` 既存 API**（`explorer_tree.py`）
  - `reload()`: Textual `DirectoryTree.reload()` を継承（再列挙、展開状態は内部実装依存）
  - `refresh_git_status()`: `get_status_map` + `compute_dirty_dirs` でキャッシュ更新後 `self.refresh()`
  - `set_root(new_path)`: ルート差し替え + reload。worktree 切替で使用
- **worktree 切替の参考実装**（`_apply_worktree_switch`）: tree.set_root + git refresh + 履歴クリア など、TUI 全体リロード相当の処理が既にある（`tui_worktree_switch.py`）
- **`e` キー（外部エディタ）後**: `tui_app.py:337-338` で `pane.reload()` のみ。ツリー再列挙はしていない

### 結論
- `action_reload` を 1〜数行拡張するだけで実装可能性が高い
- `_ExplorerTree.reload()` は既存 API としてあるので、追加で実装すべきは「呼び出すこと」と「git_status の同時更新」
- 展開状態保持は Textual `DirectoryTree.reload()` の標準挙動を確認する必要がある（次イテレーションで動作検証 or ドキュメント確認）

### 関連ファイル
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)
- [src/aidd_fv/commands/widgets/explorer_tree.py](../../src/aidd_fv/commands/widgets/explorer_tree.py)
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)
- [src/aidd_fv/commands/tui_worktree_switch.py](../../src/aidd_fv/commands/tui_worktree_switch.py)

---

## 技術検証サマリー（暫定）

### 実現可能性
- **評価**: 高
- **理由**: 既存 API（`_ExplorerTree.reload`, `refresh_git_status`）の組み合わせで実装可能。worktree 切替に類似先行例あり

### リスク
1. ツリーの展開・選択状態が失われる可能性 - 対策: Textual 標準挙動を検証し、必要なら状態を保存/復元
2. 大きいリポジトリでの再列挙コスト - 対策: DirectoryTree.reload は非同期に行われるため通常許容範囲。問題が出れば対象ディレクトリ限定の再読込を検討

### 推奨アプローチ
- まず最小実装: `action_reload` で `pane.reload()` + `tree.reload()` + `tree.refresh_git_status()` を呼ぶ
- 必要なら `e` キー後の流れにも同じ処理を追加
- 追加で別キー（F5 / Ctrl+Shift+R）が欲しいか要確認

---

*調査結果は時系列順に記録されています。*
