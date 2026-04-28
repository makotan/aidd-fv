---
id: "002"
title: "FileViewPane レイアウト改修 + tcss + 履歴ボタン公開API"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: FileViewPane レイアウト改修 + tcss + 履歴ボタン公開API

## Goal

`FileViewPane.compose` を `Horizontal(TabbedContent + Container(◀, ▶))` 構造に改修し、履歴ナビゲーション用ボタン (◀ `#history-back` / ▶ `#history-forward`) を `TabbedContent` ヘッダ右端に並べる。`set_history_buttons_enabled(*, back, forward)` を公開メソッドとして追加し、TuiApp 側から disabled 状態を制御可能にする。tcss にスタイルを追加し、既存 View/Diff タブ表示を破壊しない。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py
from textual.containers import Container, Horizontal, VerticalScroll
from textual.widgets import Button, TabbedContent, TabPane

class FileViewPane(Widget):
    def compose(self) -> ComposeResult:
        with Horizontal(id="file-view-header"):
            with TabbedContent(initial="view-tab", id="tabs"):
                with TabPane("View", id="view-tab"):
                    yield AnnotatedTextArea(
                        "", id="text-area", read_only=False, show_line_numbers=True
                    )
                with TabPane("Diff", id="diff-tab"):
                    with VerticalScroll(id="diff-scroll"):
                        yield DiffView(git=self._git, cwd=self._cwd, id="diff-view")
            with Container(id="history-buttons"):
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)

    def set_history_buttons_enabled(self, *, back: bool, forward: bool) -> None:
        """🔵 PRD §3.1 F-8: 履歴端でボタンを disabled に切り替える。

        ボタン未マウント時 (compose 直前等) は無視 (defensive)。
        """
```

```css
/* src/aidd_fv/commands/tui_app.tcss に追加 */
#file-view-header {
    height: 3;
    width: 100%;
}

#file-view-header > TabbedContent {
    width: 1fr;
}

#history-buttons {
    width: auto;
    height: 3;
    layout: horizontal;
    align: right middle;
    padding: 0 1;
}

#history-buttons > Button {
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}
```

## Test Strategy

`tests/test_file_view_pane_history_buttons.py` (新規) — `textual.testing` の `App.run_test` (pilot) で TuiApp をマウントし以下を検証:

- [ ] `#history-back` / `#history-forward` ボタンがマウントされている (`query_one` で取得可能)
- [ ] 初期状態で両ボタンとも `disabled == True`
- [ ] `set_history_buttons_enabled(back=True, forward=False)` 呼出後、`#history-back.disabled == False`, `#history-forward.disabled == True`
- [ ] `set_history_buttons_enabled(back=False, forward=True)` で逆になる
- [ ] 既存 View タブのテキストエリアとして `#text-area` が引き続きクエリ可能
- [ ] Diff タブをアクティブにしても DiffView が表示される (既存挙動の non-regression)

加えて既存テスト群が全件 pass することを確認する (PRD §10):
- `tests/test_file_view_pane*.py`
- `tests/test_tui_app*.py`
- `tests/test_diff_view*.py`

## Implementation Notes

- 既存 `compose()` は `with TabbedContent(...)` を直接 yield していたが、Horizontal でラップする変更となる。`#tabs` の id は維持してテスト側の query を破壊しない。
- `Horizontal` を `Widget` 直下に配置すると親 (`FileViewPane`) のレイアウト次第で高さが伸びてしまうため、`#file-view-header` で `height: 3` を固定し、TabPane 本体の表示領域は TabbedContent 内部レイアウトに任せる。
- `Button(disabled=True)` 初期化引数は Textual 0.x で利用可能。`Button.disabled` reactive を直接書くパターンに統一してもよい。
- `set_history_buttons_enabled` は `try/except` で widget 未マウント時を吸収する (compose 直前の呼出を想定)。
- ◀ / ▶ の文字は端末でモノスペース 1 セル占有を期待。表示崩れ時は ASCII 代替 (`<` / `>`) も検討。
- `Button.Pressed` ハンドラは本タスクでは追加しない (TuiApp 側 `@on(Button.Pressed, "#history-back")` で配線する → タスク 003)。

## Files

- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- 新規テスト: `tests/test_file_view_pane_history_buttons.py`
