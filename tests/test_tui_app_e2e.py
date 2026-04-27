"""End-to-end smoke tests for TuiApp (TASK-014).

主要 6 ステップを Pilot で順に走らせ、AI 連携を含む全体フローが通ることを
確認する。AI 無しモード（agent=None）で AI 以外の 5 ステップが通ることも
別シナリオで担保する。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
import yaml
from rich.text import Text
from textual.widgets import Button, RichLog, TextArea

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.ai_command_palette import AICommandPalette
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from tests.conftest import FakeAIAgent

pytestmark = pytest.mark.xdist_group("textual_tui_app_a")


async def _wait_for(
    pilot: Any, predicate: Any, timeout: float = 5.0, interval: float = 0.05
) -> bool:
    """🔵 Worker 完了など非同期条件のポーリング待機。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        await pilot.pause(interval)
    return predicate()


def _git_panel_text(panel: GitInfoPanel) -> str:
    """🔵 TASK-003 後: 非 git 時は Static、git 時は Select 選択中ラベルを返す。"""
    from textual.widgets import Select, Static

    static = panel.query_one("#git-header-static", Static)
    if static.display:
        r = getattr(static, "_Static__content", None)
        return r.plain if isinstance(r, Text) else str(r)
    select = panel.query_one("#git-header-select", Select)
    for prompt, value in select._options:
        if isinstance(value, str) and value == select.value:
            return prompt.plain if isinstance(prompt, Text) else str(prompt)
    return ""


def _log_lines(panel: AIChatPanel) -> list[str]:
    log = panel.query_one("#ai-log", RichLog)
    out: list[str] = []
    for line in log.lines:
        text_attr = getattr(line, "text", None)
        if text_attr is not None:
            out.append(text_attr)
        else:
            out.append(str(line))
    return out


async def test_full_flow_with_fake_agent(
    tmp_git_repo: Path, fake_ai_agent: FakeAIAgent
) -> None:
    """🔵 6 ステップ E2E: 起動 → ファイル選択 → 編集 → 保存 → Diff 表示 → AI 質問."""
    target = tmp_git_repo / "hello.py"
    app = TuiApp(
        root_path=tmp_git_repo,
        agent=fake_ai_agent,
        show_hidden=False,
    )
    async with app.run_test() as pilot:
        await pilot.pause()

        # 1. ファイル選択 (current_path セット → watch で load_file)
        app.current_path = target
        await pilot.pause()

        # 2. View タブで内容反映
        pane = app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", TextArea)
        assert "print('hello')" in ta.text

        # 3. 編集 + Ctrl+S 保存
        ta.text = "print('hello')\nprint('world')\nprint('edited')\n"
        # Note: TextArea text= もう一回 _suppress_changed カウンタが効くため
        # dirty=False のままになる可能性があるが、save は loaded があれば動く。
        await pilot.pause()
        app.action_save()
        await pilot.pause()
        # 保存後、ファイルシステム上に書込まれている
        assert "edited" in target.read_text(encoding="utf-8")

        # 4. GitInfoPanel が更新される (Saved メッセージで refresh が走る)
        await pilot.pause()
        git_panel = app.query_one(GitInfoPanel)
        # branch=main のラベルがレンダされている
        assert "main" in _git_panel_text(git_panel)

        # 5. Diff タブ切替で +/- 行表示
        pane.show_diff(target)
        await pilot.pause()
        # show_diff 経路で何らかの Renderable が #diff-static に入る
        # (詳細は git_info_service が返す本物の diff)
        # 6. Ctrl+A → diff プリセット選択 → fake agent.chat 呼出 + RichLog 反映
        await pilot.press("ctrl+a")
        await pilot.pause()
        assert isinstance(app.screen, AICommandPalette)
        button = app.screen.query_one("#preset-diff", Button)
        button.press()
        await pilot.pause()

        ok = await _wait_for(pilot, lambda: len(fake_ai_agent.chat_calls) >= 1)
        assert ok, "AI agent.chat was not invoked"
        call = fake_ai_agent.chat_calls[0]
        # diff プリセットなので diff_context が渡る
        assert call["diff_context"] is not None
        # RichLog にレスポンスが反映される
        chat = app.query_one(AIChatPanel)
        await _wait_for(
            pilot,
            lambda: any(fake_ai_agent.response in line for line in _log_lines(chat)),
        )
        lines = _log_lines(chat)
        assert any(fake_ai_agent.response in line for line in lines)


async def test_full_flow_no_ai(tmp_git_repo: Path) -> None:
    """🔵 agent=None で AI 以外の 5 ステップが通る."""
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        # 1. ファイル選択
        app.current_path = target
        await pilot.pause()

        # 2. View タブ反映
        pane = app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", TextArea)
        assert "print('hello')" in ta.text

        # 3. 編集 + Ctrl+S 保存
        ta.text = "print('hello')\nprint('done')\n"
        await pilot.pause()
        app.action_save()
        await pilot.pause()
        assert "done" in target.read_text(encoding="utf-8")

        # 4. GitInfoPanel 更新
        git_panel = app.query_one(GitInfoPanel)
        assert "main" in _git_panel_text(git_panel)

        # 5. Diff タブ切替
        pane.show_diff(target)
        await pilot.pause()

        # AI 呼び出しは行われない: Ctrl+A は no-op (bell)
        before = len(app.screen_stack)
        await pilot.press("ctrl+a")
        await pilot.pause()
        assert len(app.screen_stack) == before


async def test_diff_preset_with_palette(
    tmp_git_repo: Path, fake_ai_agent: FakeAIAgent
) -> None:
    """🔵 Ctrl+A → diff プリセット選択で fake_ai_agent.chat に diff_context が渡る."""
    target = tmp_git_repo / "hello.py"
    app = TuiApp(
        root_path=tmp_git_repo,
        agent=fake_ai_agent,
        show_hidden=False,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()

        await pilot.press("ctrl+a")
        await pilot.pause()
        assert isinstance(app.screen, AICommandPalette)

        button = app.screen.query_one("#preset-diff", Button)
        button.press()
        await pilot.pause()

        ok = await _wait_for(pilot, lambda: fake_ai_agent.last_call is not None)
        assert ok
        assert fake_ai_agent.last_call is not None
        assert fake_ai_agent.last_call["diff_context"] is not None
        # 実 git diff には "hello.py" が含まれるはず
        assert "hello.py" in fake_ai_agent.last_call["diff_context"]


async def test_directory_tree_responsive_during_slow_ai(tmp_git_repo: Path) -> None:
    """🔵 AI 呼出中 (sleep 0.5s) でも DirectoryTree のキー操作が反応する."""
    agent = FakeAIAgent(response="late", sleep_seconds=0.5)
    target = tmp_git_repo / "hello.py"
    app = TuiApp(
        root_path=tmp_git_repo,
        agent=agent,
        show_hidden=False,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()

        chat = app.query_one(AIChatPanel)
        # AI を遅延付きで起動
        chat.submit_with_context("explain", diff_context="some-diff")
        # AI 呼び出し中に他操作 (Ctrl+R による reload) が処理されることを確認
        start = time.monotonic()
        await pilot.press("ctrl+r")
        await pilot.pause()
        elapsed = time.monotonic() - start
        assert elapsed < 0.4, f"UI was blocked during AI call (elapsed={elapsed:.2f}s)"
        # 最終的に AI も完了
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)


async def test_startup_to_first_chat_under_5s(
    tmp_git_repo: Path, fake_ai_agent: FakeAIAgent
) -> None:
    """🔵 起動から最初の agent.chat 完了まで 5 秒以内 (sanity check)."""
    target = tmp_git_repo / "hello.py"
    start = time.perf_counter()
    app = TuiApp(
        root_path=tmp_git_repo,
        agent=fake_ai_agent,
        show_hidden=False,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        chat = app.query_one(AIChatPanel)
        chat.submit_with_context("hello", diff_context="d")
        await _wait_for(pilot, lambda: len(fake_ai_agent.chat_calls) >= 1)
    elapsed = time.perf_counter() - start
    assert elapsed < 5.0, f"startup-to-chat took {elapsed:.2f}s (>5s)"


# ---------------------------------------------------------------------------
# Task 004: on_mount での theme 復元と不正値防御
# ---------------------------------------------------------------------------


def _write_theme_config(xdg_root: Path, theme: str | None) -> Path:
    """🔵 XDG_CONFIG_HOME 配下に theme 入り config.yaml を書く. None ならキー省略."""
    cfg_dir = xdg_root / "aidd-fv"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    payload: dict[str, Any] = {
        "version": 1,
        "panes": {
            "tree_width": 30,
            "right_width": 25,
            "right_visible": True,
        },
    }
    if theme is not None:
        payload["theme"] = theme
    cfg_path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg_path


@pytest.fixture
def isolated_xdg_e2e(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


async def test_on_mount_restores_saved_theme(
    isolated_xdg_e2e: Path, tmp_path: Path
) -> None:
    """🔵 config.yaml に theme: nord があれば起動後に self.theme = 'nord'."""
    _write_theme_config(isolated_xdg_e2e, "nord")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert pilot.app.theme == "nord"
        # _loaded_cfg にも theme が継承されている
        assert pilot.app._loaded_cfg is not None
        assert pilot.app._loaded_cfg.theme == "nord"


async def test_on_mount_keeps_default_theme_when_none(
    isolated_xdg_e2e: Path, tmp_path: Path
) -> None:
    """🔵 cfg.theme is None のとき self.theme は Textual 既定 (textual-dark)."""
    # config.yaml 自体を書かない (= theme is None)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # Textual 既定テーマが維持される
        assert pilot.app.theme == "textual-dark"
        assert pilot.app._loaded_cfg is not None
        assert pilot.app._loaded_cfg.theme is None


async def test_on_mount_invalid_theme_does_not_crash(
    isolated_xdg_e2e: Path, tmp_path: Path
) -> None:
    """🔵 不正テーマ名でも TUI 起動成功 + _loaded_cfg.theme は不正値のまま保持."""
    bad = "this-theme-does-not-exist"
    _write_theme_config(isolated_xdg_e2e, bad)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # クラッシュせず起動できている (= self.theme は既定値のまま)
        assert pilot.app.theme == "textual-dark"
        # _loaded_cfg.theme は不正値のまま保持 (上書きしない)
        assert pilot.app._loaded_cfg is not None
        assert pilot.app._loaded_cfg.theme == bad
