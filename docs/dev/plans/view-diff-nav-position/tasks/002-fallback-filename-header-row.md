---
id: "002"
title: "(条件付き) ファイル名ヘッダ行 + 右端ボタンへ構造変更"
status: pending
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: (条件付き) ファイル名ヘッダ行 + 右端ボタンへ構造変更

## Goal

タスク 001 (CSS のみ) の見栄えが許容できない場合のフォールバック。
`FileViewPane` の compose 構造を縦 2 段に変更し、上段に
**現ファイル名 + 右端の履歴ボタン**、下段に既存の `TabbedContent` を配置する。
タスク 001 の CSS 変更はロールバックする。

> このタスクはタスク 001 の視覚確認結果が NG の場合のみ実行する。OK なら skip。

## Interfaces

`src/aidd_fv/commands/widgets/file_view_pane.py` の compose 変更:

```python
def compose(self) -> ComposeResult:
    # 🔵 view-diff-nav-position TASK-002 — 上段: ファイル名 + 履歴ボタン,
    # 下段: TabbedContent。
    with Vertical(id="file-view-header"):
        with Horizontal(id="file-view-titlebar"):
            yield Static("", id="current-file-name")               # 🔵
            with Container(id="history-buttons"):
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield AnnotatedTextArea(
                    "", id="text-area", read_only=False, show_line_numbers=True
                )
            with TabPane("Diff", id="diff-tab"):
                with VerticalScroll(id="diff-scroll"):
                    yield DiffView(
                        git=self._git,
                        cwd=self._cwd,
                        id="diff-view",
                    )
```

ファイル名更新フック (新規 private method):

```python
def _update_titlebar(self, path: Path | None) -> None:    # 🔵
    """🔵 #current-file-name に cwd 相対パスを表示する。
    path=None の場合は空文字。"""
    try:
        label = self.query_one("#current-file-name", Static)
    except Exception:
        return
    if path is None:
        label.update("")
        return
    try:
        rel = path.relative_to(self._cwd)
    except ValueError:
        rel = path
    label.update(str(rel))
```

呼び出し箇所:
- `load_file(path)` の冒頭 (リード前) で `self._update_titlebar(path)` 🔵
- `clear()` 内で `self._update_titlebar(None)` 🔵
- `set_cwd(new_path)` で `self._update_titlebar(self._current_path)` 🟡 (cwd 切替で相対パスが変わる)

CSS (`src/aidd_fv/commands/tui_app.tcss`):

```css
/* 🔵 view-diff-nav-position TASK-002 (Vertical 構造) */
#file-view-header {
    height: 1fr;
    width: 100%;
    layout: vertical;
}

#file-view-titlebar {
    height: 1;
    width: 100%;
    layout: horizontal;
    padding: 0 1;
}

#file-view-titlebar > #current-file-name {
    width: 1fr;
    height: 1;
    color: $text-muted;
}

#history-buttons {
    width: auto;
    height: 1;
    layout: horizontal;
    align: right middle;
}

#history-buttons > Button {
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}

#file-view-header > TabbedContent {
    width: 100%;
    height: 1fr;
}
```

> 信号機:
> - `Vertical#file-view-header` への構造変更: 🔵
> - cwd 相対パス表示: 🟡 (絶対パス vs 相対パス はベストプラクティス推定)
> - `_update_titlebar` の呼び出しタイミング: 🔵 (load/clear/set_cwd の 3 箇所)

## Test Strategy

- [ ] `Pilot` 起動直後、`#current-file-name` のテキストが空文字。
- [ ] `load_file(path)` 呼び出し後、`#current-file-name` のテキストが
      `path.relative_to(cwd)` の文字列になる。
- [ ] `clear()` 後、`#current-file-name` のテキストが空文字に戻る。
- [ ] `set_cwd(new_cwd)` 後、ロード済ファイルがあれば `#current-file-name` が
      新しい cwd 基準の相対パスになる。
- [ ] `#history-back` の Y 座標が `#tabs` の Y 座標より **小さい**
      (= 上の行にある) こと。
- [ ] `#history-back` の右端 ≒ `#file-view-titlebar` の右端 (許容差 ≤ 2)。
- [ ] エッジケース: cwd 外のパスをロードした場合、絶対パスがそのまま表示される
      (`relative_to` 失敗時のフォールバック)。
- [ ] 既存テスト群 (`tests/test_file_view_pane_history_buttons.py`,
      `tests/test_tui_history_navigation_*.py`) が引き続き通る。

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:80-108` (現 compose)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:138-155` (clear)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:159-197` (load_file)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:127-133` (set_cwd)
- 実装のヒント:
  - 既存 `Horizontal(id="file-view-header")` を `Vertical` に置換するだけで構造的
    インパクトは限定的。子の ID (`#tabs`, `#history-buttons`, `#history-back`,
    `#history-forward`) は変えない。
  - `Static#current-file-name` の `update(text)` で表示更新する。`reactive` は
    導入しない (シンプル維持)。
  - cwd 相対パスは `Path.relative_to` で取得し、`ValueError` 時は絶対パスに
    フォールバックする (cwd 外のファイルを開く可能性に備える)。
- 注意事項:
  - タスク 001 の CSS (`dock: top` 削除, `align: right top` など) は **元に戻す**
    こと。両案の CSS が混在しないようにする。
  - 既存テスト `test_file_view_pane_history_buttons.py` の compose アサーション
    (`pane.query_one("#history-back", Button)`) はそのまま動く想定。落ちる場合は
    マウント順序を調査する。
  - `uv run aidd-fv tui` で目視確認すること。

## Files

- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- テスト (新規): `tests/test_file_view_pane_titlebar.py`
- テスト (既存通過確認): `tests/test_file_view_pane_history_buttons.py`,
                        `tests/test_tui_history_navigation_unit.py`
