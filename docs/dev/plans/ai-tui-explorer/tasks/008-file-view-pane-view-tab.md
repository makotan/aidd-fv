---
id: "008"
title: "FileViewPane（View タブ：load/reload/dirty/save）"
status: done
priority: 2
dependencies: ["003", "007"]
estimated_complexity: high
---

# Task: FileViewPane（View タブ：load/reload/dirty/save）

## Goal

中央ペインに `TabbedContent("View" / "Diff")` を持つ `FileViewPane` を新設し、View タブで `TextArea` を使ったファイル表示・編集・dirty 表示・`Ctrl+S` 保存を実現する。Diff タブ本実装は TASK-009 で行うため、本タスクではプレースホルダで構わない。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/file_view_pane.py
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from textual.app import ComposeResult
from textual.containers import Container
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static, TabbedContent, TabPane, TextArea

from agent_tsumiki.services.file_io import (
    BinaryFileError,
    FileContent,
    FileIOService,
    FileTooLargeError,
    detect_language_hint,
)


class FileViewPane(Widget):                                  # 🔵
    """Central pane with View/Diff tabs."""

    dirty: reactive[bool] = reactive(False)                  # 🔵 FR-112

    class DirtyChanged(Message):                             # 🔵
        def __init__(self, dirty: bool) -> None:
            super().__init__()
            self.dirty = dirty

    class Saved(Message):                                    # 🔵 FR-113
        pass

    def __init__(
        self,
        *,
        fio: FileIOService,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._fio = fio
        self._loaded: FileContent | None = None
        self._current_path: Path | None = None

    def compose(self) -> ComposeResult:                      # 🔵 FR-004
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield TextArea("", id="text-area", read_only=False)
            with TabPane("Diff", id="diff-tab"):
                yield Static("(diff placeholder)", id="diff-static")

    def load_file(self, path: Path) -> None:                 # 🔵 FR-101 / FR-406
        ...

    def reload(self) -> None:                                # 🔵 FR-103
        if self._current_path is not None:
            self.load_file(self._current_path)

    def save(self) -> None:                                  # 🔵 FR-102 / FR-111
        ...

    def watch_dirty(self, dirty: bool) -> None:              # 🔵 FR-112
        # タブ名 "View" / "View *" を切り替え + DirtyChanged を送信
        ...

    # TextArea.Changed → dirty=True
    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self._loaded is None:
            return
        self.dirty = True
```

`tui_app.py` 側の差分（要点）:

```python
from agent_tsumiki.commands.widgets.file_view_pane import FileViewPane
from agent_tsumiki.services.file_io import (  # noqa: E501 例外型もまとめて import
    read_text, write_text,
)


class _DefaultFileIO:                                        # 🟡 services の関数を Protocol に合わせる
    def read_text(self, path): return read_text(path)
    def write_text(self, path, content, newline): write_text(path, content, newline)
    def launch_editor(self, path): return launch_editor(path)


class TuiApp(App[None]):
    def compose(self) -> ComposeResult:
        ...
        yield FileViewPane(fio=self._fio, id="view")
        ...

    def watch_current_path(self, old, new: Path | None) -> None:
        if new is not None:
            view = self.query_one(FileViewPane)
            view.load_file(new)

    def action_save(self) -> None:                           # 🔵 FR-102
        self.query_one(FileViewPane).save()

    def action_reload(self) -> None:                         # 🔵 FR-103
        self.query_one(FileViewPane).reload()
```

## Test Strategy

- [ ] Pilot で `FileViewPane.load_file(path)` 実行後、`TextArea` の content が読込結果と一致
- [ ] テキスト編集後 `app.query_one(FileViewPane).dirty is True`、TabPane のラベルが `View *` に変わる
- [ ] `Ctrl+S` で `fio.write_text` が `(path, content, newline)` の引数で呼ばれる（fake fio で argv 検証）
- [ ] 保存成功後 `dirty is False`、ラベルが `View` に戻る、`Saved` メッセージが発火
- [ ] CRLF ファイルを load → 編集 → save でラウンドトリップ後もバイト比較で newline が `\r\n` のまま
- [ ] `FileTooLargeError` を raise する fake fio で `load_file` を呼ぶと、TextArea には警告（"File too large" 等）が表示され、`dirty` は False のまま
- [ ] `BinaryFileError` で同様に警告表示・dirty False
- [ ] `write_text` 例外時 `dirty is True` のまま、`Saved` は発火しない（エラー表示は AIChatPanel または専用 Static、🟡）
- [ ] `_current_path is None` のとき `save()` / `reload()` が no-op で例外を投げない
- [ ] `pilot.press("ctrl+r")` で `reload()` が呼ばれる

## Implementation Notes

- `TextArea` の言語設定は `text_area.language = language_hint` で行う（Textual 0.80 系の API）。`language_hint` が None なら未設定で良い。
- TabPane のラベル変更は `TabbedContent.get_pane(...)` を取得して `tab_pane.label = "View *"` のように更新する（または `Tabs` を直接書き換える）。
- `Saved` / `DirtyChanged` メッセージは `TuiApp` で `on_file_view_pane_saved` / `on_file_view_pane_dirty_changed` として受け取り、TASK-009 で `GitInfoPanel.refresh_status()` を呼ぶフックポイントになる。
- 大ファイル / バイナリの警告は Static を View タブ内に切り替え表示するのが簡単。`TabPane` の中身を差し替える or 専用 Container を予め置いておく。
- 例外メッセージのテキストは AC-025 の「不可ファイルの旨」を満たす形で（"File too large (>2MB)" / "Binary or non-UTF-8 file"）。

## Files

- 新規: `src/agent_tsumiki/commands/widgets/file_view_pane.py`
- 新規: `tests/test_file_view_pane.py`
- 変更: `src/agent_tsumiki/commands/tui_app.py`（widget 統合 + action_save/reload + watch_current_path）

## 関連要件

- FR-004, FR-009, FR-010, FR-101, FR-102, FR-103, FR-111, FR-112, FR-406
- NFR-001, NFR-203
- AC-004, AC-005, AC-006, AC-010, AC-025
