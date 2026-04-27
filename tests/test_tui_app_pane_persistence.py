"""TASK-004: 永続化連携と splitter リサイズガードのテスト.

🔵 Pilot ベースで TuiApp を起動し、トグル時の debounce 保存と、
非表示中の splitter リサイズイベントが right_width を破壊しないことを検証する。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.splitter import Splitter
from aidd_fv.services.config import CURRENT_VERSION, AppConfig

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


def _write_config(xdg_root: Path, payload: dict) -> Path:
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg_path


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


async def test_toggle_saves_right_visible_false_after_debounce(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 トグル → 500ms 待機 → config.yaml に right_visible: false."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("ctrl+b")
        await pilot.pause(0.6)
    cfg_path = isolated_xdg / "aidd-fv" / "config.yaml"
    assert cfg_path.exists()
    payload = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert payload["panes"]["right_visible"] is False


async def test_double_toggle_during_debounce_saves_only_final_state(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 debounce 中に再トグル → save_config は 1 回、最終状態のみ保存."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+b")
            await pilot.pause(0.05)
            await pilot.press("ctrl+b")
            await pilot.pause(0.6)
        assert mock_save.call_count == 1
        (cfg,) = mock_save.call_args.args
        assert isinstance(cfg, AppConfig)
        # 2 回トグルしたので最終的に表示状態 = True
        assert cfg.right_visible is True


async def test_invisible_state_persists_and_restores(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 非表示状態でアプリ正常終了 → 起動時に非表示復元."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("ctrl+b")
        await pilot.pause(0.6)
    # 再起動
    app2 = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app2.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        splitter = pilot.app.query_one("#splitter-right")
        assert right.display is False
        assert splitter.display is False
        assert pilot.app._right_visible is False


async def test_splitter_drag_keeps_right_visible_true(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 表示状態で splitter drag → right_width 更新 + right_visible True."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            tree_w = pilot.app.query_one("#tree").size.width
            right_w = pilot.app.query_one("#right").size.width
            pilot.app.post_message(Splitter.Resized("tree", tree_w))
            await pilot.pause(0.6)
        assert mock_save.call_count == 1
        (cfg,) = mock_save.call_args.args
        assert cfg.right_visible is True
        assert cfg.tree_width == tree_w
        assert cfg.right_width == right_w


async def test_splitter_resize_during_invisible_does_not_change_right_width(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 非表示中の右 splitter Resized → right_width は変更されない."""
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {
                "tree_width": 30,
                "right_width": 25,
                "right_visible": False,
            },
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            # 非表示状態を確認
            assert pilot.app._right_visible is False
            # 右ペインを target とする Resized を post → 早期 return されるべき
            pilot.app.post_message(Splitter.Resized("right", 0))
            await pilot.pause(0.6)
        # save_config は呼ばれない (pending が立たない)
        assert mock_save.call_count == 0


async def test_invisible_then_visible_restores_last_right_width(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 right_width=40 起動 → 非表示 → 再表示で 40 復元."""
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {
                "tree_width": 30,
                "right_width": 40,
                "right_visible": True,
            },
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        right = pilot.app.query_one("#right")
        before_w = right.size.width
        assert before_w == 40
        # 非表示
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is False
        # 再表示
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert right.display is True
        # _last_right_width に 40 が保持され、復元されている
        from textual.css.scalar import Scalar

        w = right.styles.width
        if isinstance(w, Scalar):
            assert int(w.value) == 40
        else:
            assert int(w) == 40


async def test_left_splitter_resize_during_invisible_uses_loaded_right_width(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 非表示中に左 splitter (target=tree) drag → right_width は loaded を維持."""
    _write_config(
        isolated_xdg,
        {
            "version": 1,
            "panes": {
                "tree_width": 30,
                "right_width": 25,
                "right_visible": False,
            },
        },
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert pilot.app._right_visible is False
            pilot.app.post_message(Splitter.Resized("tree", 30))
            await pilot.pause(0.6)
        assert mock_save.call_count == 1
        (cfg,) = mock_save.call_args.args
        assert cfg.version == CURRENT_VERSION
        assert cfg.right_visible is False
        # 非表示中なので right_width は size.width=0 ではなく loaded 値を採用
        assert cfg.right_width == 25


# ---------------------------------------------------------------------------
# Task 005: watch_theme と _make_pending_config ヘルパ
# ---------------------------------------------------------------------------


async def test_theme_change_persists_after_debounce(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 app.theme = 'dracula' 代入後 500ms 経過すると yaml に theme が書かれる."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.theme = "textual-light"
        await pilot.pause(0.6)
    cfg_path = isolated_xdg / "aidd-fv" / "config.yaml"
    assert cfg_path.exists()
    payload = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert payload.get("theme") == "textual-light"


async def test_theme_rapid_changes_debounce_to_single_save(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 100ms 間隔で 5 回 theme を変えても save_config 呼び出しは 1 回."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    themes = [
        "textual-light",
        "textual-dark",
        "nord",
        "gruvbox",
        "dracula",
    ]
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            initial_calls = mock_save.call_count
            for t in themes:
                pilot.app.theme = t
                await pilot.pause(0.1)
            await pilot.pause(0.6)
        # 連打分は 1 回に集約 (起動直後の同値 reactive 発火等は除外)
        assert mock_save.call_count - initial_calls == 1
        (cfg,) = mock_save.call_args.args
        assert cfg.theme == "dracula"


async def test_splitter_resize_after_theme_change_keeps_theme(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 theme 変更 → splitter drag → flush 時に theme が消えていない."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            pilot.app.theme = "nord"
            await pilot.pause(0.05)
            tree_w = pilot.app.query_one("#tree").size.width
            right_w = pilot.app.query_one("#right").size.width
            pilot.app.post_message(Splitter.Resized("tree", tree_w))
            await pilot.pause(0.6)
        assert mock_save.call_count >= 1
        (cfg,) = mock_save.call_args.args
        assert cfg.theme == "nord"
        assert cfg.tree_width == tree_w
        assert cfg.right_width == right_w
        assert cfg.right_visible is True


async def test_splitter_resize_then_theme_change_flush_includes_all(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 splitter resize → theme 変更 → 500ms flush で widths/theme が含まれる."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            tree_w = pilot.app.query_one("#tree").size.width
            right_w = pilot.app.query_one("#right").size.width
            pilot.app.post_message(Splitter.Resized("tree", tree_w))
            await pilot.pause(0.05)
            pilot.app.theme = "nord"
            await pilot.pause(0.6)
        # debounce 期間内なので最終 1 回のみ
        assert mock_save.call_count == 1
        (cfg,) = mock_save.call_args.args
        assert cfg.tree_width == tree_w
        assert cfg.right_width == right_w
        assert cfg.theme == "nord"


async def test_toggle_after_theme_change_keeps_theme(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 theme 変更 → Ctrl+B トグル → flush で theme が消えていない."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            pilot.app.theme = "nord"
            await pilot.pause(0.05)
            await pilot.press("ctrl+b")
            await pilot.pause(0.6)
        assert mock_save.call_count == 1
        (cfg,) = mock_save.call_args.args
        assert cfg.theme == "nord"
        assert cfg.right_visible is False


async def test_on_unmount_flushes_theme(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 on_unmount の最終 flush で theme が yaml に保存される."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.theme = "nord"
        # debounce 待たずに終了 → on_unmount で flush される想定
    cfg_path = isolated_xdg / "aidd-fv" / "config.yaml"
    assert cfg_path.exists()
    payload = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert payload.get("theme") == "nord"


async def test_make_pending_config_includes_theme() -> None:
    """🔵 _make_pending_config が常に self.theme を含む AppConfig を返す."""
    app = TuiApp(root_path=Path("."), agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.theme = "nord"
        cfg = pilot.app._make_pending_config(
            tree_width=30,
            right_width=25,
            right_visible=True,
        )
        assert isinstance(cfg, AppConfig)
        assert cfg.version == CURRENT_VERSION
        assert cfg.tree_width == 30
        assert cfg.right_width == 25
        assert cfg.right_visible is True
        assert cfg.theme == "nord"


async def test_watch_theme_handles_none_base(tmp_path: Path) -> None:
    """🔵 _pending_config / _loaded_cfg が両方 None でも例外なく pending を構築する."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    # mount 前: _loaded_cfg / _pending_config が None
    assert app._loaded_cfg is None
    assert app._pending_config is None
    # 直接 watch_theme 呼び出しでも pending が構築されること
    app.watch_theme("textual-dark", "nord")
    assert app._pending_config is not None
    assert app._pending_config.theme == "nord"
