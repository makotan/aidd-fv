"""TASK-003: TuiApp 右ペイントグルアクション/キーバインド/起動時復元テスト.

🔵 Pilot ベースで TuiApp を起動し、Ctrl+B / Header ボタン / cfg.right_visible
復元を検証する。`XDG_CONFIG_HOME` を tmp_path に向けて副作用を分離する。
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from textual.widgets import Button, Input

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


def _write_config(xdg_root: Path, payload: dict) -> Path:
    """🔵 XDG_CONFIG_HOME 配下に aidd-fv/config.yaml を書く."""
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg_path


def _w_value(width_obj: object) -> int:
    """🔵 styles.width は Scalar 型。.value で int に正規化する."""
    if hasattr(width_obj, "value"):
        return int(width_obj.value)
    return int(width_obj)  # type: ignore[arg-type]


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path に隔離する fixture."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


async def test_startup_right_visible_true(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 cfg.right_visible=True 時 #right.display==True、ラベル ▶."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        assert right.display is True
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "▶"


async def test_startup_right_visible_false(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 cfg.right_visible=False 時 #right / #splitter-right が非表示、ラベル ◀."""
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {
                "tree_width": 30,
                "right_width": 20,
                "right_visible": False,
            },
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        splitter = pilot.app.query_one("#splitter-right")
        assert right.display is False
        assert splitter.display is False
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "◀"


async def test_ctrl_b_toggles_display(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 Ctrl+B で #right.display が反転する."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        before = right.display
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is not before
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is before


async def test_ctrl_b_toggles_button_label(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 Ctrl+B でボタンラベルが ▶ ⇄ ◀ で切り替わる."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "▶"
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert str(btn.label) == "◀"
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert str(btn.label) == "▶"


async def test_width_restored_after_toggle(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 表示→非表示→再表示で #right.styles.width が元値に復元."""
    _write_config(
        isolated_xdg,
        {"version": 1, "panes": {"tree_width": 30, "right_width": 25}},
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        original_w = right.size.width
        assert original_w > 0
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is False
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is True
        # 🔵 復元された width が元値と一致 (clamp 後は同一になる想定)
        restored_w = _w_value(right.styles.width)
        assert restored_w == original_w


async def test_ctrl_b_with_input_focus_does_not_crash(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 AIChatPanel Input にフォーカスがあっても Ctrl+B でクラッシュしない."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        chat = pilot.app.query_one(AIChatPanel)
        inputs = chat.query(Input)
        if inputs:
            input_widget = inputs.first()
            input_widget.focus()
            await pilot.pause()
        await pilot.press("ctrl+b")
        await pilot.pause()
        # 🔵 クラッシュせず、トグルが動作したことを確認
        right = pilot.app.query_one("#right")
        assert right.display is False


async def test_header_button_click_triggers_toggle(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 Header の Button#toggle-right をクリックでトグル発動."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        before = right.display
        await pilot.click("#toggle-right")
        await pilot.pause()
        assert right.display is not before
