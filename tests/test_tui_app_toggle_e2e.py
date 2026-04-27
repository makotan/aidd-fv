"""TASK-005: 右ペイントグル E2E 連結シナリオ.

🔵 Pilot ベースで TuiApp を起動し、ユーザーシナリオ全体を一連の操作で
検証する。既存テスト (003/004) ではカバーしきれない連結ケースを補強する。
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from textual.widgets import Button, Input, RichLog

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.splitter import Splitter

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


def _write_config(xdg_root: Path, payload: dict) -> Path:
    """🔵 XDG_CONFIG_HOME 配下に aidd-fv/config.yaml を書く."""
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg_path


def _w_value(width_obj: object) -> int:
    """🔵 styles.width は Scalar 型. .value で int に正規化."""
    if hasattr(width_obj, "value"):
        return int(width_obj.value)
    return int(width_obj)  # type: ignore[arg-type]


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path に隔離する fixture."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


# ---------------------------------------------------------------------------
# シナリオ1: クリックで非表示 → view 拡張 + ボタンラベル ◀
# ---------------------------------------------------------------------------


async def test_scenario1_click_toggle_hides_right_and_expands_view(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 起動 → 右ペイン表示 → #toggle-right クリック →
    #right.display==False, view 拡張, ラベル '◀'.
    """
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        view = pilot.app.query_one("#view")
        assert right.display is True
        view_w_before = view.size.width
        await pilot.click("#toggle-right")
        await pilot.pause()
        assert right.display is False
        # 🔵 #right が非表示になり、view が拡張される (>=before)
        view_w_after = view.size.width
        assert view_w_after > view_w_before
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "◀"


# ---------------------------------------------------------------------------
# シナリオ3: splitter ドラッグで右ペインを 30 桁 → 閉じる → 開く → 30 桁復元
# ---------------------------------------------------------------------------


async def test_scenario3_splitter_drag_then_toggle_restores_width(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 splitter ドラッグで right_width=30 → 閉じる → 開く → 30 桁復元.

    実際の drag は Pilot で再現が難しいため、Splitter.Resized メッセージ
    送出と styles.width 直接更新の組合せで等価操作を行う。
    """
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {"tree_width": 30, "right_width": 20, "right_visible": True},
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        # 🔵 splitter ドラッグ相当: right_width を 30 に変更
        right.styles.width = 30
        await pilot.pause()
        # 🔵 Splitter.Resized を post して保存パイプラインを起動
        pilot.app.post_message(Splitter.Resized("right", 30))
        await pilot.pause(0.6)
        assert right.size.width == 30
        # 🔵 閉じる
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is False
        # 🔵 再表示
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is True
        # 🔵 30 桁が復元されている
        assert _w_value(right.styles.width) == 30


# ---------------------------------------------------------------------------
# シナリオ4 補強: 閉じた状態で flush → 別 TuiApp インスタンス再ロードで非表示
# ---------------------------------------------------------------------------


async def test_scenario4_close_save_flush_then_reload_new_instance_hidden(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 閉じる → unmount で flush → 別 TuiApp インスタンスで再ロード →
    起動時 #right が非表示.
    """
    app1 = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app1.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("ctrl+b")
        await pilot.pause(0.6)
    # 🔵 YAML が flush されたことを確認
    cfg_path = isolated_xdg / "aidd-fv" / "config.yaml"
    assert cfg_path.exists()
    payload = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert payload["panes"]["right_visible"] is False
    # 🔵 別の TuiApp インスタンスで再ロード
    app2 = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app2.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        splitter = pilot.app.query_one("#splitter-right")
        assert right.display is False
        assert splitter.display is False
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "◀"


# ---------------------------------------------------------------------------
# シナリオ5: AIChatPanel Input フォーカス → Ctrl+B → クラッシュなし + フォーカス退避
# ---------------------------------------------------------------------------


async def test_scenario5_ctrl_b_with_input_focus_blurs_focus(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 AIChatPanel Input フォーカス中に Ctrl+B → クラッシュなし、トグル発動、
    フォーカスが #right 配下から外れていること.
    """
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        chat = pilot.app.query_one(AIChatPanel)
        right_pane = pilot.app.query_one("#right")
        inputs = chat.query(Input)
        assert inputs, "AIChatPanel should contain at least one Input widget"
        input_widget = inputs.first()
        # 🔵 Input をフォーカス。直後の app.focused 検証は実装依存で
        # 揺れるため、ここでは focus 呼び出しが例外なく完了することと
        # Ctrl+B 後にフォーカスが #right 配下から退避することを確認する。
        input_widget.focus()
        await pilot.pause()
        await pilot.press("ctrl+b")
        await pilot.pause()
        # 🔵 クラッシュなしでトグル発動
        assert right_pane.display is False
        # 🔵 フォーカスが #right 配下から退避していることを確認
        focused = pilot.app.focused
        assert focused is None or right_pane not in focused.ancestors_with_self


# ---------------------------------------------------------------------------
# シナリオ6: right_visible キー無し既存 config → 警告なし、右ペイン表示
# ---------------------------------------------------------------------------


async def test_scenario6_legacy_config_without_right_visible_no_warning(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 既存 config.yaml (right_visible キー無し) で起動 → 警告なし、右ペイン表示."""
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {"tree_width": 30, "right_width": 20},
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        # 🔵 デフォルトで表示
        assert right.display is True
        btn = pilot.app.query_one("#toggle-right", Button)
        assert str(btn.label) == "▶"
        # 🔵 警告メッセージが AIChatPanel の log に出ていないことを確認
        chat = pilot.app.query_one(AIChatPanel)
        log = chat.query_one("#ai-log", RichLog)
        rendered = "\n".join(str(line) for line in log.lines)
        # 🔵 config.yaml 関連の警告 / right_visible 関連メッセージが無いこと
        assert "config.yaml" not in rendered
        assert "right_visible" not in rendered
