"""AICommandPalette: Modal screen presenting 3 AI presets (TASK-011).

🔵 Intent: `Ctrl+A` で開く ModalScreen。ユーザーが「ファイル要約」「diff 説明」
「修正提案」のいずれかを選択すると、選んだ Preset を `dismiss(preset)` で返す。
TuiApp 側のコールバックで AIChatPanel.submit_with_context にディスパッチする。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

# 🔵 FR-109: 3 種のプリセット種別。
PresetKind = Literal["summary", "diff", "fix"]


@dataclass(frozen=True)
class Preset:
    """🔵 1 つのプリセットを表す不変値オブジェクト。"""

    kind: PresetKind
    label: str


# 🔵 FR-109: 表示順 = 配列順。
PRESETS: tuple[Preset, ...] = (
    Preset("summary", "ファイル要約"),
    Preset("diff", "diff を説明"),
    Preset("fix", "修正提案 (diff 形式)"),
)


class AICommandPalette(ModalScreen[Preset]):
    """🔵 Modal palette presenting AI presets. dismiss() returns Preset or None."""

    BINDINGS = [
        ("escape", "dismiss", "Cancel"),
    ]

    def compose(self) -> ComposeResult:
        # 🔵 Intent: 中央寄せの縦並びレイアウト。Title + Button*3。
        with Vertical(id="palette-box"):
            yield Static("AI Command Palette", id="palette-title")
            for p in PRESETS:
                yield Button(p.label, id=f"preset-{p.kind}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        # 🔵 Intent: 押されたボタンの id から Preset を逆引きして dismiss。
        for p in PRESETS:
            if event.button.id == f"preset-{p.kind}":
                self.dismiss(p)
                return
