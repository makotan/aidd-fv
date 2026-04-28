"""E2E tests for TASK-011: TuiApp 統合 + フィーチャフラグ + auto-search.

🔵 PRD F1/F8/F9: AnnotatedTextArea からの TextSelected / SelectionCleared を
TuiApp が SearchController に dispatch し、`#search-result` の mount/remove と
`#git` の復帰までを E2E で検証する。

Pilot 経由で実 TuiApp を起動し、以下を担保する:
    - 選択 → 250ms debounce → SearchResultPanel が mount される
    - 選択解除 → SearchResultPanel が remove され GitInfoPanel が復帰
    - 連続選択は最終キーワードのみ反映 (中間結果は出ない)
    - 1 文字 / 空白を含む選択では発火しない
    - AIDD_FV_AUTO_SEARCH=0 で機能停止
    - 既定 (環境変数なし) で機能有効
    - 検索モード前後で AIChatPanel の状態 (#ai) が保持される

ripgrep が見つからない環境でも SearchResultPanel は error メッセージを伴って
mount される (PRD §5.4) ため、本テストは rg 有無に左右されない。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.annotated_text_area import (
    SelectionCleared,
    TextSelected,
)
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from tests.conftest import make_git_repo

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


# ---------------------------------------------------------------------------
# Helpers


async def _wait_for(
    pilot: Any, predicate: Any, timeout: float = 5.0, interval: float = 0.05
) -> bool:
    """🔵 Pilot.pause を回しながら predicate が真になるのを待つ。

    並列実行下では debounce 250ms + run_worker 起動 + SearchService.search 完了 +
    `call_after_refresh` での描画反映までに合計数百 ms かかる。timeout を 5s に
    引き上げて pause を細かく回し、predicate が真になり次第抜ける。
    `app.workers.wait_for_complete()` は GitInfoPanel など長寿命 worker と
    デッドロックするため使わない。
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        await pilot.pause(interval)
    return predicate()


def _has_search_panel(app: TuiApp) -> bool:
    return len(app.query("#search-result")) > 0


def _has_git_panel(app: TuiApp) -> bool:
    return len(app.query("#git")) > 0


def _make_repo(tmp_path: Path) -> Path:
    """🔵 検索結果が出るよう "auth" を含むファイルを複数置く."""
    return make_git_repo(
        tmp_path,
        {
            "auth.py": "def authenticate():\n    return 'auth ok'\n",
            "auth_test.py": "def test_authenticate():\n    pass\n",
            "other.py": "def helper():\n    pass\n",
            "README.md": "Use authenticate() to login\n",
        },
    )


# ---------------------------------------------------------------------------
# 1) Selection -> debounce -> SearchResultPanel mount


async def test_text_selected_mounts_search_result_panel_after_debounce(
    tmp_path: Path,
) -> None:
    """🔵 PRD F1/F8: 選択 → 250ms debounce → #search-result が mount."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert _has_git_panel(app)
        assert not _has_search_panel(app)

        app.post_message(TextSelected(keyword="auth"))
        # debounce 250ms + 検索完了 + 旧 #git の remove 完了まで揃うのを待つ。
        # 並列実行下では mount → remove の間に評価が走り、両者共存の瞬間を
        # 拾ってしまうことがあるため、両条件 AND で待機する。
        ok = await _wait_for(
            pilot,
            lambda: _has_search_panel(app) and not _has_git_panel(app),
        )
        assert ok, "#search-result was not mounted / #git not removed after selection"

        # SearchResultPanel が SearchResult を持つ (Files/Matches セクションの header
        # が空文字でない or panel が存在することで OK)
        panel = app.query_one("#search-result", SearchResultPanel)
        assert panel is not None


# ---------------------------------------------------------------------------
# 2) SelectionCleared -> GitInfoPanel restore


async def test_selection_cleared_restores_git_info_panel(tmp_path: Path) -> None:
    """🔵 PRD F1: 選択解除で #search-result が消えて #git が復帰する."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        app.post_message(TextSelected(keyword="auth"))
        ok = await _wait_for(pilot, lambda: _has_search_panel(app))
        assert ok

        app.post_message(SelectionCleared())
        ok2 = await _wait_for(pilot, lambda: not _has_search_panel(app))
        assert ok2, "#search-result was not removed after clear"
        # GitInfoPanel が復帰している
        ok3 = await _wait_for(pilot, lambda: _has_git_panel(app))
        assert ok3, "#git was not restored after clear"


# ---------------------------------------------------------------------------
# 3) Rapid successive selections -> only last keyword fires


async def test_rapid_selections_only_last_keyword_searches(tmp_path: Path) -> None:
    """🔵 PRD F8: 連続選択で最終キーワードのみ反映 (debounce reset)."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        # 250ms 未満の間隔で連続 post → 最終 "auth" のみ debounce 発火するはず
        app.post_message(TextSelected(keyword="ab"))
        await pilot.pause(0.05)
        app.post_message(TextSelected(keyword="abc"))
        await pilot.pause(0.05)
        app.post_message(TextSelected(keyword="auth"))

        ok = await _wait_for(pilot, lambda: _has_search_panel(app))
        assert ok
        # キーワードヘッダが最終キーワード "auth" を含むことで最終キーワードのみ
        # 反映されたと判定する。pending_result の適用は call_after_refresh 経由
        # のため、pause を入れて確実に反映を待つ。
        from textual.widgets import Static

        def _header_has_auth() -> bool:
            try:
                panel = app.query_one("#search-result", SearchResultPanel)
                header = panel.query_one("#keyword-header", Static)
            except Exception:
                return False
            rendered = getattr(header, "_Static__content", None)
            if rendered is None:
                return False
            text = rendered.plain if hasattr(rendered, "plain") else str(rendered)
            return "auth" in text

        ok2 = await _wait_for(pilot, _header_has_auth, timeout=2.0)
        assert ok2, "keyword-header did not reflect final keyword 'auth'"


# ---------------------------------------------------------------------------
# 4) Single-character selection: no search


async def test_single_char_selection_does_not_trigger_search(tmp_path: Path) -> None:
    """🔵 PRD F2: MIN_KEYWORD_LEN=2 未満では検索発火しない."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        app.post_message(TextSelected(keyword="x"))
        # debounce + 余裕分待っても #search-result が出ないことを確認
        await pilot.pause(0.4)
        assert not _has_search_panel(app)
        assert _has_git_panel(app)


# ---------------------------------------------------------------------------
# 5) Whitespace-containing selection: no search


async def test_whitespace_selection_does_not_trigger_search(tmp_path: Path) -> None:
    """🔵 PRD F2: 空白を含むキーワードは正規化で弾かれ発火しない."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        app.post_message(TextSelected(keyword="hello world"))
        await pilot.pause(0.4)
        assert not _has_search_panel(app)
        assert _has_git_panel(app)


# ---------------------------------------------------------------------------
# 6) Feature flag: AIDD_FV_AUTO_SEARCH=0 disables auto-search


async def test_feature_flag_disabled_blocks_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 Open Q: AIDD_FV_AUTO_SEARCH=0 で機能停止."""
    monkeypatch.setenv("AIDD_FV_AUTO_SEARCH", "0")
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        app.post_message(TextSelected(keyword="auth"))
        await pilot.pause(0.5)
        assert not _has_search_panel(app)
        assert _has_git_panel(app)


# ---------------------------------------------------------------------------
# 7) Feature flag default: enabled


async def test_feature_flag_default_is_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 Open Q: 環境変数なし (delenv) で auto-search が有効."""
    monkeypatch.delenv("AIDD_FV_AUTO_SEARCH", raising=False)
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        app.post_message(TextSelected(keyword="auth"))
        ok = await _wait_for(pilot, lambda: _has_search_panel(app))
        assert ok


# ---------------------------------------------------------------------------
# 8) AIChatPanel state is preserved across search mode swap


async def test_ai_chat_panel_persists_across_search_mode(tmp_path: Path) -> None:
    """🔵 PRD §5.1: 検索モード swap で #ai は触らない (state 維持)."""
    repo = _make_repo(tmp_path)
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()

        ai_before = app.query_one("#ai", AIChatPanel)
        ai_id_before = id(ai_before)

        app.post_message(TextSelected(keyword="auth"))
        ok = await _wait_for(pilot, lambda: _has_search_panel(app))
        assert ok
        # 検索モード中も #ai は同一インスタンスのまま
        ai_during = app.query_one("#ai", AIChatPanel)
        assert id(ai_during) == ai_id_before

        app.post_message(SelectionCleared())
        ok2 = await _wait_for(pilot, lambda: _has_git_panel(app))
        assert ok2
        # 復帰後も #ai は同一インスタンス
        ai_after = app.query_one("#ai", AIChatPanel)
        assert id(ai_after) == ai_id_before


# ---------------------------------------------------------------------------
# 9) _auto_search_enabled static helper


def test_auto_search_enabled_static_helper(monkeypatch: pytest.MonkeyPatch) -> None:
    """🔵 _auto_search_enabled は環境変数 "0" のみ無効、それ以外は有効."""
    monkeypatch.delenv("AIDD_FV_AUTO_SEARCH", raising=False)
    assert TuiApp._auto_search_enabled() is True
    monkeypatch.setenv("AIDD_FV_AUTO_SEARCH", "0")
    assert TuiApp._auto_search_enabled() is False
    monkeypatch.setenv("AIDD_FV_AUTO_SEARCH", "1")
    assert TuiApp._auto_search_enabled() is True
    monkeypatch.setenv("AIDD_FV_AUTO_SEARCH", "true")
    assert TuiApp._auto_search_enabled() is True
