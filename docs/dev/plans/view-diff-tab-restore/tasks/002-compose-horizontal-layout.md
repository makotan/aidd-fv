---
id: "002"
title: "FileViewPane.compose を Horizontal 兄弟構成に変更"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: FileViewPane.compose を Horizontal 兄弟構成に変更

## Goal

`FileViewPane.compose` で `#file-view-header` を `Container` から `Horizontal` に変更し、TabbedContent と `#history-buttons` を兄弟として横並びに配置する。layers / dock を使った overlay 構造を撤去してタブと履歴ボタンが物理的に重ならないようにする。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py
from textual.containers import Container, Horizontal, VerticalScroll  # 🔵 Horizontal を追加 import

class FileViewPane(Widget):
    def compose(self) -> ComposeResult:
        with Horizontal(id="file-view-header"):                        # 🔵 Container → Horizontal
            with TabbedContent(initial="view-tab", id="tabs"):         # 🔵 既存通り
                with TabPane("View", id="view-tab"):
                    yield AnnotatedTextArea(
                        "", id="text-area", read_only=False, show_line_numbers=True
                    )
                with TabPane("Diff", id="diff-tab"):
                    with VerticalScroll(id="diff-scroll"):
                        yield DiffView(git=self._git, cwd=self._cwd, id="diff-view")
            with Container(id="history-buttons"):                      # 🔵 Container のまま
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)

    def set_history_buttons_enabled(self, *, back: bool, forward: bool) -> None: ...
        # 🔵 シグネチャ・id・実装 すべて変更なし
```

## Test Strategy

- [ ] `FileViewPane` マウント後に `query_one("#file-view-header")` が `Horizontal` インスタンスを返す
- [ ] `#tabs` (TabbedContent) と `#history-buttons` (Container) が `#file-view-header` の直接の子として並んでいる
- [ ] `#history-back` / `#history-forward` が `Button` として `#history-buttons` 配下にマウントされている
- [ ] `set_history_buttons_enabled(back=False, forward=True)` 呼び出しで `#history-back.disabled == True` / `#history-forward.disabled == False`
- [ ] 既存の `test_file_view_pane_*.py` 群がすべて pass を維持 (id 互換性)
- [ ] エッジケース: TabbedContent 内部の `view-tab` `diff-tab` ラベル変更 (`View *` ⇄ `View`) が dirty reactive で従来通り発火する

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:80-110` (現状の compose)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:111-130` (`set_history_buttons_enabled` — 変更なし)
- 実装のヒント:
  - `from textual.containers import Container, Horizontal, VerticalScroll` の import 追加のみ。構造化的には `Container(...)` を `Horizontal(...)` に書き換えるだけ。
  - インデント変更も最小限で済むように既存ブロックを保つ。
- 注意事項:
  - **CSS 側の更新 (Task 003) と組で実装すること**。`compose` だけ変えると `layer: base` を指定したルールが孤立し、レイアウトが崩れる中間状態が発生する。
  - Task 003 と同 commit / 同 dev-impl サイクルで完結させる。

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: 既存の `tests/test_file_view_pane_history_buttons.py`、`tests/test_file_view_pane_layout.py`、Task 001 の `tests/test_file_view_pane_tabs_visible.py` を緑化することで担保
