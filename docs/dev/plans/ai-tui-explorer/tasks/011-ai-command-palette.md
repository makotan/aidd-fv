---
id: "011"
title: "AICommandPalette（Ctrl+A プリセット 3 種）"
status: done
priority: 3
dependencies: ["010"]
estimated_complexity: medium
---

# Task: AICommandPalette（Ctrl+A プリセット 3 種）

## Goal

`Ctrl+A` で開く `ModalScreen` を実装し、「ファイル要約」「diff 説明」「修正提案」の 3 プリセットを選択できるようにする。選択時はそれぞれ適切な `file_context` / `diff_context` を組んで `AIChatPanel.submit_with_context` を呼ぶ。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/ai_command_palette.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


PresetKind = Literal["summary", "diff", "fix"]               # 🔵 FR-109


@dataclass(frozen=True)
class Preset:
    kind: PresetKind
    label: str


PRESETS: tuple[Preset, ...] = (                              # 🔵
    Preset("summary", "ファイル要約"),
    Preset("diff", "diff を説明"),
    Preset("fix", "修正提案 (diff 形式)"),
)


class AICommandPalette(ModalScreen[Preset]):                 # 🔵
    """Modal palette presenting AI presets. Returns selected Preset or None."""

    BINDINGS = [
        ("escape", "dismiss", "Cancel"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="palette-box"):
            yield Static("AI Command Palette", id="palette-title")
            for p in PRESETS:
                yield Button(p.label, id=f"preset-{p.kind}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        for p in PRESETS:
            if event.button.id == f"preset-{p.kind}":
                self.dismiss(p)
                return


# tui_app.py 差分
class TuiApp(App[None]):

    DIFF_EXCERPT_MAX_LINES: int = 2000                       # 🟡 切り詰め閾値

    def action_ai_palette(self) -> None:                     # 🔵 FR-109
        chat = self.query_one(AIChatPanel)
        if chat._agent is None:                              # AI 無効時はパレット開かない
            self.bell()
            return
        self.push_screen(AICommandPalette(), self._on_preset_selected)

    def _on_preset_selected(self, preset: Preset | None) -> None:
        if preset is None:
            return
        chat = self.query_one(AIChatPanel)
        match preset.kind:
            case "summary":
                file_ctx = self._build_file_context()
                if file_ctx is None:
                    chat._append_error("No file selected.")
                    return
                chat.submit_with_context(
                    f"以下のファイルを要約してください: {file_ctx.path}",
                    file_context=file_ctx,
                )
            case "diff":
                diff_ctx = self._build_diff_context()
                chat.submit_with_context(
                    "次の diff の意図を説明してください。",
                    diff_context=diff_ctx,
                )
            case "fix":
                file_ctx = self._build_file_context()
                if file_ctx is None:
                    chat._append_error("No file selected.")
                    return
                chat.submit_with_context(
                    "このファイルに対する改善提案を diff 形式で 1〜3 件挙げてください。",
                    file_context=file_ctx,
                )

    def _build_file_context(self) -> FileContext | None: ...    # 🟡 current_path から
    def _build_diff_context(self) -> str | None: ...            # 🟡 git.get_diff から
```

## Test Strategy

- [ ] `pilot.press("ctrl+a")` で `AICommandPalette` が `push_screen` される（screen stack を検証）
- [ ] パレットに 3 つの Button が表示され、それぞれの id が `preset-summary` / `preset-diff` / `preset-fix`
- [ ] 「ファイル要約」を選択 → fake agent が `chat(prompt, file_context=FileContext(path=..., content_excerpt=...))` で呼ばれる
- [ ] 「diff 説明」を選択 → fake agent が `chat(prompt, diff_context="<diff text>")` で呼ばれる
- [ ] 「修正提案」を選択 → プロンプトに「diff 形式」の指示が含まれる
- [ ] AI 無効（`agent=None`）状態で `Ctrl+A` を押してもパレットは開かない（screen stack に増えない）。bell が鳴る or 警告メッセージのみ
- [ ] 「ファイル要約」選択時に `current_path is None` だと RichLog に "No file selected." エラー
- [ ] `Escape` キーでパレットが閉じる（dismiss）

## Implementation Notes

- `ModalScreen[Preset]` の型引数で dismiss 時の戻り値型を明示。`self.dismiss(preset)` が `_on_preset_selected` のコールバックに渡る。
- `_build_file_context` は `current_path` のファイルを `fio.read_text` で読み、先頭 N 行（例: 200 行）を `content_excerpt` に詰める。`FileTooLargeError` / `BinaryFileError` の場合は `None` を返してパレット側で扱う（🟡）。
- `_build_diff_context` は `git.get_diff(cwd, current_path)` の出力を、`DIFF_EXCERPT_MAX_LINES` 行で切り詰める（🟡）。`current_path is None` のときは workspace 全体 diff（`git diff`）を取る選択もある（実装は薄くて良い）。
- AI 無効時の挙動は AC-014 で「AI 機能のみ無効化」となっており、パレット自体を表示しない方が自然。テストでは screen stack の depth を検証。
- AICommandPalette の CSS は `tui_app.tcss` に簡単な `Vertical#palette-box { ... }` を追加して中央寄せにする程度で良い。

## Files

- 新規: `src/agent_tsumiki/commands/widgets/ai_command_palette.py`
- 新規: `tests/test_ai_command_palette.py`
- 変更: `src/agent_tsumiki/commands/tui_app.py`（action_ai_palette + コンテキスト構築）
- 変更: `src/agent_tsumiki/commands/tui_app.tcss`（パレット用スタイル、最小）

## 関連要件

- FR-008, FR-109
- NFR-201
- AC-014
