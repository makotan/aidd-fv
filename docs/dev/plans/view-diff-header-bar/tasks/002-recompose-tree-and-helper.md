---
id: "002"
title: "FileViewPane.compose を 2 段構成に再構築し helper を配線する"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: FileViewPane.compose を 2 段構成に再構築し helper を配線する

## Goal

`FileViewPane.compose` を Horizontal#file-view-titlebar (Static + history-buttons) と TabbedContent#tabs の 2 段兄弟構成に変更し、`load_file` / `clear` / `set_cwd` から `_update_titlebar_path()` を呼んで Static#file-view-path を更新する。

Task 003 (CSS) と同 dev-impl サイクルで完結させる。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py

# 🔵 新規: module-level pure function
def _format_relative_path(current: Path | None, cwd: Path) -> str: ...

class FileViewPane(Widget):
    def compose(self) -> ComposeResult:
        # 🔵 view-diff-header-bar: 2 段構成
        with Horizontal(id="file-view-titlebar"):
            yield Static("", id="file-view-path")
            with Container(id="history-buttons"):
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield AnnotatedTextArea("", id="text-area", read_only=False, show_line_numbers=True)
            with TabPane("Diff", id="diff-tab"):
                with VerticalScroll(id="diff-scroll"):
                    yield DiffView(git=self._git, cwd=self._cwd, id="diff-view")

    # 🔵 新規 private helper
    def _update_titlebar_path(self) -> None:
        """current_path / cwd から相対パスを計算し Static#file-view-path を update。
        未マウント時 (compose 前) は黙って return。Task 004 で左省略を組み込む。
        """

    # 🔵 既存メソッドに helper 呼出を追記
    def load_file(self, path: Path) -> None:
        # ... 既存処理 ...
        self._update_titlebar_path()  # 全分岐 (FileTooLarge / Binary / 通常) で呼ぶ

    def clear(self) -> None:
        # ... 既存処理 ...
        self._update_titlebar_path()

    def set_cwd(self, new_path: Path) -> None:
        # ... 既存処理 ...
        self._update_titlebar_path()
```

> 信号機: 全要素 🔵 (既存パターン準拠)。

## Test Strategy

Task 001 で書いた以下のテストが Green になる:

- [ ] `query_one("#file-view-titlebar")` が存在
- [ ] `query_one("#file-view-path", Static)` が存在し初期 `""`
- [ ] `query_one("#history-buttons").parent.id == "file-view-titlebar"`
- [ ] `query_one("#tabs", TabbedContent).parent` が FileViewPane (titlebar の兄弟)
- [ ] `load_file(path)` 後に Static のテキストが相対パスに更新される
- [ ] `clear()` 後に Static が `""` に戻る
- [ ] `set_cwd()` で _current_path は変えず titlebar が再計算される
- [ ] FileTooLarge / Binary 分岐でも titlebar は更新される (path 自体は有効なので)

非回帰:

- [ ] 既存 `tests/test_file_view_pane.py` (load_file / save / dirty)
- [ ] 既存 `tests/test_file_view_pane_diff_tab.py` (Diff タブ切替)
- [ ] 既存 `tests/test_file_view_pane_history_buttons.py` の `set_history_buttons_enabled` 系
- [ ] 既存 `tests/test_set_cwd_apis.py` (cwd 切替で DiffView が追従)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:80-110` — 現行 compose
  - `src/aidd_fv/commands/widgets/file_view_pane.py:114-125` — `set_history_buttons_enabled` の query_one + try/except パターン (helper でも同パターン採用)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:129-135` — `set_cwd` の DiffView 追従 (titlebar 追従と同じ場所に追記)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:140-157` — `clear()` の defensive try/except
  - `src/aidd_fv/commands/widgets/file_view_pane.py:161-199` — `load_file()` の 3 分岐
- 実装のヒント:
  - `Horizontal` のインポートは既に `from textual.containers import Container, Horizontal, VerticalScroll` で済んでいる。`Static` は `from textual.widgets import Static` を追加。
  - `_update_titlebar_path` は `_format_relative_path(self._current_path, self._cwd)` をそのまま Static.update する (Task 002 段階では左省略なし)。
  - `_format_relative_path` の cwd 外フォールバック: try `relative_to`, except `ValueError`: return `str(current)`.
- 注意事項:
  - history-buttons の親が変わるため、`set_history_buttons_enabled` の query_one は `#history-back` / `#history-forward` で id 指定なので無修正で動く 🔵。
  - `_USE_TITLEBAR_ROW = True` 分岐 (`tests/test_file_view_pane_layout.py:28`) は Task 005 で活性化させるので、本タスクではまだ False のままで良い。

## Files

- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: Task 001 の `tests/test_file_view_pane_titlebar.py` (純粋関数テストは Task 004 で本実装が入るまで未完)
