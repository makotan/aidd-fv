---
id: "007"
title: "DirectoryTree 統合と隠しファイル制御"
status: done
priority: 2
dependencies: ["006"]
estimated_complexity: medium
---

# Task: DirectoryTree 統合と隠しファイル制御

## Goal

左ペインの `Static` プレースホルダを `DirectoryTree` に置き換え、`--show-hidden` フラグで隠しファイルの表示を切り替える。`FileSelected` イベントで `current_path` を更新する。

## Interfaces

```python
# tui_app.py 差分
from textual.widgets import DirectoryTree


class _ExplorerTree(DirectoryTree):                          # 🔵 FR-204
    """DirectoryTree subclass that filters dotfiles unless show_hidden."""

    def __init__(self, path: str, *, show_hidden: bool, id: str | None = None):
        super().__init__(path, id=id)
        self._show_hidden = show_hidden

    def filter_paths(self, paths):
        if self._show_hidden:
            return list(paths)
        return [p for p in paths if not p.name.startswith(".")]


class TuiApp(App[None]):
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield _ExplorerTree(                              # 🔵 FR-003
                str(self.root_path),
                show_hidden=self._show_hidden,
                id="tree",
            )
            yield Static("(view)", id="view-placeholder")
            with Vertical(id="right"):
                yield Static("(git)", id="git-placeholder")
                yield Static("(ai)", id="ai-placeholder")
        yield Footer()

    def on_directory_tree_file_selected(                      # 🔵 FR-101
        self, event: DirectoryTree.FileSelected,
    ) -> None:
        self.current_path = event.path
```

## Test Strategy

- [ ] Pilot 起動で `app.query_one("#tree", DirectoryTree)` が存在
- [ ] `show_hidden=False` のとき、ルートに `.hidden_file` を作っても表示されない
- [ ] `show_hidden=True` のとき `.hidden_file` が表示される
- [ ] ルート直下のファイルを `pilot.click(...)` で選択 → `app.current_path` が選択ファイルに更新される
- [ ] 空ディレクトリをルートにして起動しても例外を投げない（🟡）
- [ ] `.git/` 等の典型的な隠しディレクトリも既定で非表示
- [ ] `current_path` 初期値が `None`、ファイル選択後に `Path` インスタンスになる

## Implementation Notes

- `DirectoryTree.filter_paths` は Textual 0.80 系で `Iterable[Path]` を受け取り `Iterable[Path]` を返すフックメソッド。サブクラスでオーバライドする方法が公式ガイド準拠。
- `_ExplorerTree` は `tui_app.py` 内に private クラスとして置く（小さい widget は同ファイル可）。
- `FileSelected` イベントは Textual が自動で発火。ハンドラ名は `on_<widget>_<event>` 命名規則。
- `current_path` 更新時の副作用（View タブへのファイル読込）は TASK-008 で接続する。本タスクでは reactive 更新までで止める。
- フォルダクリックでの展開・折り畳みは Textual `DirectoryTree` の標準動作（追加実装不要）。

## Files

- 変更: `src/agent_tsumiki/commands/tui_app.py`
- 新規: `tests/test_tui_app_tree.py`

## 関連要件

- FR-003, FR-101, FR-204, FR-301
- AC-003, AC-019
