"""TASK-005: TuiApp の Splitter 配置と起動時 config 読み込み統合テスト.

🔵 Pilot ベースで TuiApp を起動し、`#tree` / `#right` の inline width が
config / compute_initial_widths から正しく初期化されることを検証する。
副作用分離のため `XDG_CONFIG_HOME` を tmp_path に向ける。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from textual.widgets import RichLog

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.splitter import Splitter
from aidd_fv.services.config import (
    CURRENT_VERSION,
    MIN_RIGHT_WIDTH,
    MIN_TREE_WIDTH,
    MIN_VIEW_WIDTH,
    AppConfig,
    compute_initial_widths,
)

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


def _write_config(xdg_root: Path, payload: dict) -> Path:
    """🔵 XDG_CONFIG_HOME 配下に aidd-fv/config.yaml を書く."""
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg_path


def _write_raw_config(xdg_root: Path, raw: str) -> Path:
    """🔵 不正 YAML を直書きするヘルパ."""
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text(raw, encoding="utf-8")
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


async def test_on_mount_uses_initial_widths_when_no_config(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 config 不在 → compute_initial_widths の比率配分が適用される."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        terminal_w = pilot.app.size.width
        expected_tree, _expected_view, expected_right = compute_initial_widths(
            terminal_w
        )
        tree = pilot.app.query_one("#tree")
        right = pilot.app.query_one("#right")
        assert _w_value(tree.styles.width) == expected_tree
        assert _w_value(right.styles.width) == expected_right


async def test_on_mount_applies_valid_config(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 有効 config → tree_width / right_width が反映される."""
    _write_config(
        isolated_xdg,
        {"version": 1, "panes": {"tree_width": 50, "right_width": 20}},
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree")
        right = pilot.app.query_one("#right")
        assert _w_value(tree.styles.width) == 50
        assert _w_value(right.styles.width) == 20


async def test_on_mount_warns_on_corrupt_config(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 破損 config → AIChatPanel の RichLog に警告が出る."""
    _write_raw_config(isolated_xdg, "::: not yaml :::\n  - [unbalanced")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        chat = pilot.app.query_one(AIChatPanel)
        log = chat.query_one("#ai-log", RichLog)
        # RichLog.lines が空でないことだけだと AI disabled メッセージしか
        # 出ていない可能性があるので、文字列に "config.yaml" が含まれることを確認。
        rendered = "\n".join(str(line) for line in log.lines)
        assert "config.yaml" in rendered


async def test_compose_includes_two_splitters(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 #splitter-left / #splitter-right が DOM に存在する."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        left = pilot.app.query_one("#splitter-left", Splitter)
        right = pilot.app.query_one("#splitter-right", Splitter)
        assert left is not None
        assert right is not None


async def test_max_tree_w_uses_terminal_minus_view_min_minus_right(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 _max_tree_w = terminal_w - MIN_VIEW_WIDTH - right.size.width."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        right_w = pilot.app.query_one("#right").size.width
        expected = pilot.app.size.width - MIN_VIEW_WIDTH - right_w
        assert app._max_tree_w() == expected


async def test_max_right_w_uses_terminal_minus_view_min_minus_tree(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 _max_right_w = terminal_w - MIN_VIEW_WIDTH - tree.size.width."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree_w = pilot.app.query_one("#tree").size.width
        expected = pilot.app.size.width - MIN_VIEW_WIDTH - tree_w
        assert app._max_right_w() == expected


async def test_min_widths_constants_are_respected_in_tree(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 config 値が下限割れの場合は MIN_*_WIDTH まで切り上げ."""
    _write_config(
        isolated_xdg,
        {"version": 1, "panes": {"tree_width": 1, "right_width": 1}},
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree")
        right = pilot.app.query_one("#right")
        assert _w_value(tree.styles.width) >= MIN_TREE_WIDTH
        assert _w_value(right.styles.width) >= MIN_RIGHT_WIDTH


# ---------------------------------------------------------------------------
# TASK-006: Splitter.Resized debounce save tests
# ---------------------------------------------------------------------------


async def test_resized_sets_pending_and_starts_timer(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 Resized を 1 回 post すると _pending_config / _save_timer が非 None."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as _mock:
        async with app.run_test() as pilot:
            await pilot.pause()
            pilot.app.post_message(Splitter.Resized("tree", 50))
            await pilot.pause()
            assert pilot.app._pending_config is not None
            assert pilot.app._save_timer is not None


async def test_resized_debounces_to_single_save(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 500ms 内に複数 Resized を post → save_config は 1 回だけ."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test() as pilot:
            await pilot.pause()
            for w in (30, 40, 50):
                pilot.app.post_message(Splitter.Resized("tree", w))
                await pilot.pause()
            await pilot.pause(0.6)
            assert mock_save.call_count == 1


async def test_resized_save_called_with_current_widths(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 500ms 経過後 save_config が現在実幅で呼ばれる."""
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
            assert isinstance(cfg, AppConfig)
            assert cfg.version == CURRENT_VERSION
            assert cfg.tree_width == tree_w
            assert cfg.right_width == right_w


async def test_on_unmount_flushes_pending(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 Resized post → 100ms 後 終了 → save_config が 1 回呼ばれる."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test() as pilot:
            await pilot.pause()
            pilot.app.post_message(Splitter.Resized("tree", 50))
            await pilot.pause(0.1)
            # exit run_test ブロックで unmount → _flush_save が走る
        assert mock_save.call_count == 1


async def test_on_unmount_no_pending_does_not_save(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 pending 無しで終了 → save_config は呼ばれない."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch("aidd_fv.commands.tui_pane_state.save_config") as mock_save:
        async with app.run_test() as pilot:
            await pilot.pause()
        assert mock_save.call_count == 0


async def test_save_oserror_routes_to_notify_error(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 save_config が OSError → _notify_error 経由で AIChatPanel に表示."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    with patch(
        "aidd_fv.commands.tui_pane_state.save_config",
        side_effect=OSError("disk full"),
    ):
        async with app.run_test() as pilot:
            await pilot.pause()
            pilot.app.post_message(Splitter.Resized("tree", 50))
            await pilot.pause(0.6)
            chat = pilot.app.query_one(AIChatPanel)
            log = chat.query_one("#ai-log", RichLog)
            rendered = "\n".join(str(line) for line in log.lines)
            assert "config.yaml 保存失敗" in rendered


async def test_roundtrip_save_writes_config_yaml(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 E2E: Resized post → 終了 → config.yaml に現在実幅が記録される."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # tree/right の実幅を強制的に置き換えて反映を待つ
        pilot.app.query_one("#tree").styles.width = 50
        pilot.app.query_one("#right").styles.width = 15
        await pilot.pause()
        # PRD §5.5: 保存値は msg.new_width ではなく query_one(...).size.width を採用
        actual_tree_w = pilot.app.query_one("#tree").size.width
        actual_right_w = pilot.app.query_one("#right").size.width
        pilot.app.post_message(Splitter.Resized("tree", 50))
        await pilot.pause(0.1)
    cfg_path = isolated_xdg / "aidd-fv" / "config.yaml"
    assert cfg_path.exists()
    payload = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert payload["version"] == CURRENT_VERSION
    assert payload["panes"]["tree_width"] == actual_tree_w
    assert payload["panes"]["right_width"] == actual_right_w
    # 🔵 そして変更が反映されていることを最低限確認 (デフォ 24 ではなく 50 近辺)
    assert payload["panes"]["tree_width"] >= 40
