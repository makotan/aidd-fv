---
id: "006"
title: "TuiApp 骨格と共通レイアウト"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: medium
---

# Task: TuiApp 骨格と共通レイアウト

## Goal

`commands/tui_app.py` に `TuiApp(App)` の骨格を実装する。Header / Footer / 3 ペインの空レイアウトをマウントし、`Ctrl+Q` で終了する。中身（DirectoryTree・FileViewPane・GitInfoPanel・AIChatPanel）は後続タスクで差し込むためプレースホルダ Static で構わない。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_app.py
from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Footer, Header, Static

from agent_tsumiki.services.ai_agent import AIAgent


class TuiApp(App[None]):                                     # 🔵
    """AI付きTUIファイルエクスプローラ。"""

    CSS_PATH = "tui_app.tcss"                                # 🟡 空ファイル可

    BINDINGS = [                                             # 🔵 FR-110
        Binding("ctrl+s", "save", "Save"),
        Binding("ctrl+r", "reload", "Reload"),
        Binding("ctrl+g", "refresh_git", "Git refresh"),
        Binding("e", "external_editor", "Editor"),
        Binding("ctrl+a", "ai_palette", "AI palette"),
        Binding("ctrl+q", "quit", "Quit"),
    ]

    current_path: reactive[Path | None] = reactive(None)     # 🔵
    dirty: reactive[bool] = reactive(False)                  # 🔵
    ai_enabled: reactive[bool] = reactive(False)             # 🔵

    def __init__(
        self,
        root_path: Path,
        agent: AIAgent | None,
        show_hidden: bool,
    ) -> None:
        super().__init__()
        self.root_path = root_path
        self._agent = agent
        self._show_hidden = show_hidden
        self.ai_enabled = agent is not None

    def compose(self) -> ComposeResult:                      # 🔵 FR-007
        yield Header()
        with Horizontal():
            yield Static("(tree)", id="tree-placeholder")
            yield Static("(view)", id="view-placeholder")
            with Vertical(id="right"):
                yield Static("(git)", id="git-placeholder")
                yield Static("(ai)", id="ai-placeholder")
        yield Footer()

    # アクション（後続タスクで実装、ここでは pass で良い）
    def action_save(self) -> None: pass                      # 🟡 TASK-008 で実装
    def action_reload(self) -> None: pass                    # 🟡 TASK-008 で実装
    def action_refresh_git(self) -> None: pass               # 🟡 TASK-009 で実装
    def action_external_editor(self) -> None: pass           # 🟡 TASK-012 で実装
    def action_ai_palette(self) -> None: pass                # 🟡 TASK-011 で実装
```

`tui_app.tcss` は最小（空ファイル or 簡単な layout 指定）。

## Test Strategy

- [ ] `async with TuiApp(tmp_path, agent=None, show_hidden=False).run_test() as pilot:` でアプリが正常起動
- [ ] `app.query_one(Header)` と `app.query_one(Footer)` が存在
- [ ] Footer のレンダリングテキストに `Ctrl+S`, `Ctrl+Q`, `e` のいずれかが含まれる（キーバインド可視化）
- [ ] `pilot.press("ctrl+q")` でアプリが終了する
- [ ] `agent=None` のとき `app.ai_enabled is False`
- [ ] fake `AIAgent` を渡したとき `app.ai_enabled is True`
- [ ] レイアウトに 3 ペイン分のプレースホルダが存在する（id ベースで検証）

## Implementation Notes

- Textual のテストは `App.run_test()` を `async with` で使う。pytest 側は `pytest-asyncio` または Textual 公式の `@pytest.mark.asyncio` を使う（既存設定にない場合は `pyproject.toml` に asyncio_mode 追加）。
- `CSS_PATH` を相対指定する場合は `commands/tui_app.tcss` を同ディレクトリに置く。空ファイルでもエラーにならないことを確認。
- 後続タスクが widget を差し込めるように `compose` 内のプレースホルダ id を `tree-placeholder` 等で命名し、TASK-007 以降で `Static(...)` を実 widget へ差し替える前提にする。
- `BINDINGS` のラベルは Footer に表示される文字列のため、PRD のキーバインド表に合わせる。

## Files

- 新規: `src/agent_tsumiki/commands/tui_app.py`
- 新規: `src/agent_tsumiki/commands/tui_app.tcss`（空または最小）
- 新規: `tests/test_tui_app_layout.py`

## 関連要件

- FR-007, FR-110
- NFR-301, NFR-302
- AC-009, AC-015
