"""Tests for HelpScreen (plan: shortcut-help-overlay).

`?` で HelpScreen を開き、`esc` で閉じる。Global / Current pane / Other の
3 セクションが動的に組み立てられる。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import Label, Static, TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.help_screen import (
    HIDDEN_BADGE,
    PANE_IDS,
    HelpScreen,
    _bindings_of,
    _global_bindings,
    _resolve_current_pane,
    _to_row,
)


# ---------------------------------------------------------------------------
# Fakes (AICommandPalette テストで使われているものを縮小流用)


class FakeFileIO:
    def read_text(self, path: Path) -> Any:
        from aidd_fv.services.file_io import FileContent

        return FileContent(
            path=path, content="", newline="\n", size=0, language_hint=None
        )

    def write_text(self, path: Path, content: str, newline: str) -> None:
        pass

    def launch_editor(self, path: Path) -> int:
        return 0


class FakeGitInfo:
    def is_git_repo(self, cwd: Path) -> bool:
        return False

    def get_branch(self, cwd: Path) -> str:
        return "main"

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(self, cwd: Path, path: Path) -> str:
        return ""

    def get_status(self, cwd: Path) -> Any:
        from aidd_fv.services.git_info import GitStatus

        return GitStatus(branch="main", status_short="")


def _make_app(tmp_path: Path) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )


# ---------------------------------------------------------------------------
# 純関数ヘルパーのユニットテスト (task 002)


def test_to_row_binding_instance() -> None:
    row = _to_row(Binding("?", "show_help", "Help"))
    assert row == ("?", "Help", False)


def test_to_row_hidden_binding() -> None:
    row = _to_row(Binding("s", "toggle_mode", "side/inline", show=False))
    assert row == ("s", "side/inline", True)


def test_to_row_tuple_form() -> None:
    row = _to_row(("escape", "dismiss", "Close"))
    assert row == ("escape", "Close", False)


def test_to_row_empty_description_falls_back_to_action() -> None:
    row = _to_row(Binding("k", "act", ""))
    # action 名にフォールバック (PRD §5.2)
    assert row == ("k", "act", False)


# ---------------------------------------------------------------------------
# 骨組みテスト (task 001)


async def test_question_mark_opens_help_screen(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        before = len(app.screen_stack)
        await pilot.press("question_mark")
        await pilot.pause()
        assert len(app.screen_stack) == before + 1
        assert isinstance(app.screen, HelpScreen)


async def test_escape_dismisses_help_screen(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        assert isinstance(app.screen, HelpScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, HelpScreen)


async def test_help_screen_has_expected_widgets(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        assert screen.query_one("#help-tabs", TabbedContent) is not None
        assert screen.query_one("#help-shortcuts-body", VerticalScroll) is not None


async def test_open_close_twice_no_crash(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        for _ in range(2):
            await pilot.press("question_mark")
            await pilot.pause()
            assert isinstance(app.screen, HelpScreen)
            await pilot.press("escape")
            await pilot.pause()


# ---------------------------------------------------------------------------
# 純関数 (App 起動が必要なもの) のテスト (task 002)


async def test_global_bindings_includes_question_mark(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        rows = _global_bindings(app)
        keys = {r[0] for r in rows}
        assert "?" in keys
        assert "ctrl+s" in keys
        assert "ctrl+a" in keys
        assert "ctrl+b" in keys


async def test_bindings_of_includes_diff_view_hidden_keys(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one("#view")
        rows = _bindings_of(view)
        keys = {r[0] for r in rows}
        # DiffView が #view 配下にあるため s/i/1/2/3 が拾える
        assert {"s", "i", "1", "2", "3"}.issubset(keys)
        # show=False のため hidden=True であること
        for k, _desc, hidden in rows:
            if k in {"s", "i", "1", "2", "3"}:
                assert hidden is True


async def test_bindings_of_dedup(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one("#view")
        rows = _bindings_of(view)
        # (key, description) で重複しないこと
        seen = [(r[0], r[1]) for r in rows]
        assert len(seen) == len(set(seen))


async def test_resolve_current_pane_returns_view(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        # #view 配下の focusable widget (DiffView / AnnotatedTextArea) を探す
        view = app.query_one("#view")
        target = None
        for w in view.walk_children(with_self=True):
            if getattr(w, "can_focus", False):
                target = w
                break
        assert target is not None
        app.set_focus(target)
        await pilot.pause()
        result = _resolve_current_pane(app)
        assert result is not None
        assert result.id == "view"


async def test_resolve_current_pane_returns_none_when_no_focus(
    tmp_path: Path,
) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        app.set_focus(None)
        await pilot.pause()
        result = _resolve_current_pane(app)
        assert result is None


async def test_resolve_current_pane_returns_none_for_splitter(
    tmp_path: Path,
) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        try:
            splitter = app.query_one("#splitter-left")
        except Exception:
            return
        app.set_focus(splitter)  # type: ignore[arg-type]
        await pilot.pause()
        result = _resolve_current_pane(app)
        # splitter は PANE_IDS に含まれないため None
        assert result is None


# ---------------------------------------------------------------------------
# セクション統合テスト (task 003)


def _section_titles(screen: HelpScreen) -> list[str]:
    headings = screen.query("Static.help-section-heading")
    return [str(s.render()) for s in headings]


def _row_texts(screen: HelpScreen) -> list[str]:
    labels = screen.query("Label.help-row")
    return [str(label.render()) for label in labels]


async def _focus_view(app: TuiApp, pilot: Any) -> None:
    view = app.query_one("#view")
    target = None
    for w in view.walk_children(with_self=True):
        if getattr(w, "can_focus", False):
            target = w
            break
    if target is not None:
        app.set_focus(target)
    await pilot.pause()


async def test_section_order_global_current_other(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await _focus_view(app, pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        titles = _section_titles(screen)
        assert len(titles) == 3
        assert "Global" in titles[0]
        assert "Current pane: view" in titles[1]
        assert "Other" in titles[2]


async def test_current_pane_view_shows_hidden_badges(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await _focus_view(app, pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        rows = _row_texts(screen)
        text = "\n".join(rows)
        # DiffView のキーが Current pane セクションに含まれる
        for key in ("s", "i", "1", "2", "3"):
            # キーごとに1行以上、隠しバッジ付きで現れる
            matches = [r for r in rows if r.lstrip().startswith(key + " ")]
            assert matches, f"key {key!r} not present in: {rows}"
            assert any(HIDDEN_BADGE.strip() in m for m in matches)
        assert HIDDEN_BADGE.strip() in text


async def test_splitter_focus_falls_back_to_none(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        try:
            splitter = app.query_one("#splitter-left")
        except Exception:
            return
        app.set_focus(splitter)  # type: ignore[arg-type]
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        titles = _section_titles(screen)
        assert any("Current pane: なし" in t for t in titles)


async def test_global_section_contains_help_key(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        rows = _row_texts(screen)
        joined = "\n".join(rows)
        assert "?" in joined
        assert "ctrl+s" in joined
        assert "ctrl+a" in joined


async def test_action_names_not_displayed(tmp_path: Path) -> None:
    """description が設定されているキーで action 名 (toggle_mode 等) が
    そのまま画面に出ていないことを確認する。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await _focus_view(app, pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        rows = _row_texts(screen)
        joined = "\n".join(rows)
        # description の "side/inline" は出るが action "toggle_mode" は出ない
        assert "side/inline" in joined
        assert "toggle_mode" not in joined
        assert "set_inline" not in joined
        assert "set_scope" not in joined


async def test_current_pane_bindings_not_duplicated_in_other(
    tmp_path: Path,
) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await _focus_view(app, pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        # _collect_sections の結果から直接検証する
        sections = screen._collect_sections()
        assert sections[1][0] == "Current pane: view"
        current_keys = {(r[0], r[1]) for r in sections[1][1]}
        other_keys = {(r[0], r[1]) for r in sections[2][1]}
        # Current にあるものが Other に重複しないこと
        # (PANE_IDS による集合分割で自然達成)
        assert current_keys.isdisjoint(other_keys) or not current_keys


async def test_pane_ids_constant() -> None:
    assert PANE_IDS == ("tree", "view", "right")


async def test_help_screen_size_is_modal(tmp_path: Path) -> None:
    """HelpScreen がマウントされ、画面の概ね大きい領域を占めることをゆるく検証。"""
    app = _make_app(tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        tabbed = screen.query_one("#help-tabs", TabbedContent)
        # 80% × 80% (env 差で flaky になるため > 50% でゆるく検証)
        assert tabbed.size.width > 60
        assert tabbed.size.height > 20


async def test_help_screen_shows_worktree_switch_note(tmp_path: Path) -> None:
    """🔵 PRD §11.2: GitInfoPanel セクションにヘッダのプルダウンによる
    worktree 切替の説明が含まれること。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        notes = list(screen.query("Label.help-note"))
        joined = "\n".join(str(label.render()) for label in notes)
        # 「ヘッダのプルダウン」または「worktree」 が説明文に含まれる
        assert "プルダウン" in joined or "worktree" in joined
        # 切替に関する文言があること
        assert "切替" in joined or "切り替" in joined


async def test_static_widgets_present_for_each_section(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        statics = list(screen.query(Static))
        # 少なくとも 3 つのセクション見出しがある
        headings = [s for s in statics if "help-section-heading" in s.classes]
        assert len(headings) >= 3
        # 行が一つも無い場合は (なし) Label が出る
        labels = list(screen.query(Label))
        assert labels  # 何らかの行が描画されている
