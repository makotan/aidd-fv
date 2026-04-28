"""Tests for HelpScreen (plan: shortcut-help-overlay).

`?` で HelpScreen を開き、`esc` で閉じる。Global / Current pane / Other の
3 セクションが動的に組み立てられる。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
    Input,
    Label,
    RadioSet,
    Static,
    TabbedContent,
    TabPane,
)

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.help_screen import (
    AI_FORM_HINT,
    AI_FORM_STATUS_INITIAL,
    HIDDEN_BADGE,
    PANE_IDS,
    HelpScreen,
    _bindings_of,
    _global_bindings,
    _resolve_current_pane,
    _to_row,
)
from aidd_fv.services.ai_agent import AIErrorInfo, ChatTurn, FileContext
from aidd_fv.services.config import AIConfig, AICloudConfig, AILocalConfig, AppConfig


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
        # #view 配下の focusable widget (DiffView / AnnotatedTextArea) を探す。
        # Plan: view-diff-header-bar 以降は disabled な history Button が
        # walk_children の先頭付近に出るため、disabled なものはスキップする。
        view = app.query_one("#view")
        target = None
        for w in view.walk_children(with_self=True):
            if getattr(w, "can_focus", False) and not getattr(w, "disabled", False):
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
        # Plan: view-diff-header-bar 以降は disabled な history Button が
        # walk_children の先頭付近に出るため、disabled なものはスキップする。
        if getattr(w, "can_focus", False) and not getattr(w, "disabled", False):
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


async def test_help_screen_shows_auto_search_note(tmp_path: Path) -> None:
    """🔵 task 012: View 選択での自動検索の説明文と環境変数による無効化方法が
    ヘルプ画面に表示されること。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        notes = list(screen.query("Label.help-note"))
        joined = "\n".join(str(label.render()) for label in notes)
        # 自動検索の説明文を含む
        assert "自動検索" in joined or "自動でプロジェクト検索" in joined
        # 無効化のための環境変数名が含まれる
        assert "AIDD_FV_AUTO_SEARCH" in joined


async def test_help_screen_shows_file_history_note(tmp_path: Path) -> None:
    """🔵 view-diff-history-nav task 006: ファイル閲覧履歴ナビゲーションの
    説明文 (Ctrl+[ / Ctrl+]) がヘルプ画面に表示されること。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        # 機能ノート見出しおよび本文を集計
        headings = list(screen.query("Static.help-notes-heading"))
        notes = list(screen.query("Label.help-note"))
        joined = "\n".join(
            [str(s.render()) for s in headings]
            + [str(label.render()) for label in notes]
        )
        # 見出しに「ファイル閲覧履歴」が含まれる
        assert "ファイル閲覧履歴" in joined
        # 本文にキーバインド (Ctrl+[ / Ctrl+]) が含まれる
        assert "Ctrl+[" in joined
        assert "Ctrl+]" in joined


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


# ---------------------------------------------------------------------------
# AI タブ統合テスト (task 006)


class FakeAIAgent:
    """🔵 Intent: AIAgent Protocol を満たす最小限のフェイク。"""

    def __init__(
        self,
        provider: str = "local",
        model: str = "lmstudio-community/Llama-3.2-3B-Instruct",
        base_url: str | None = "http://localhost:1234/v1",
        last_error: AIErrorInfo | None = None,
    ) -> None:
        self._provider = provider
        self._model = model
        self._base_url = base_url
        self._last_error = last_error
        self._history: list[ChatTurn] = []

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str:
        return ""

    @property
    def model(self) -> str:
        return self._model

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

    @property
    def provider(self) -> str:
        return self._provider

    @property
    def base_url(self) -> str | None:
        return self._base_url

    @property
    def last_error(self) -> AIErrorInfo | None:
        return self._last_error


async def _push_help_screen(
    app: TuiApp,
    pilot: Any,
    **kwargs: Any,
) -> HelpScreen:
    """🔵 Intent: 任意の引数で HelpScreen を push してマウント完了まで待つ。"""
    screen = HelpScreen(**kwargs)
    await app.push_screen(screen)
    await pilot.pause()
    return screen


def _ai_body_texts(screen: HelpScreen) -> list[str]:
    """🔵 Intent: AI タブ body 内の Static/Label テキストを順序保持で抽出。"""
    body = screen.query_one("#help-ai-body", VerticalScroll)
    texts: list[str] = []
    for w in body.query(Static):
        # Static は Label の親クラスなので両方拾える
        texts.append(str(w.render()))
    return texts


async def test_help_screen_default_args_compat(tmp_path: Path) -> None:
    """🔵 既存 `HelpScreen()` 呼び出しがキーワード引数追加後も動くこと。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        # 既存 Shortcuts タブと新規 AI タブの両方が存在する
        assert screen.query_one("#help-tab-shortcuts", TabPane) is not None
        assert screen.query_one("#help-tab-ai", TabPane) is not None
        assert screen.query_one("#help-ai-body", VerticalScroll) is not None


async def test_ai_tab_with_no_agent_shows_form_with_config_values(
    tmp_path: Path,
) -> None:
    """🔵 task 005: ai_config の値が各 Input/RadioSet/Checkbox に反映される。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:1234/v1",
            model="my-local-model",
            api_key="",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        # Input 群に値が入る
        base_url = screen.query_one("#ai-form-local-base-url", Input)
        model_in = screen.query_one("#ai-form-local-model", Input)
        api_key_in = screen.query_one("#ai-form-local-api-key", Input)
        assert base_url.value == "http://localhost:1234/v1"
        assert model_in.value == "my-local-model"
        assert api_key_in.value == ""
        # API Key Input は password=True
        assert api_key_in.password is True
        # Checkbox 初期 OFF
        save_cb = screen.query_one("#ai-form-save-api-key", Checkbox)
        assert save_cb.value is False


async def test_ai_tab_local_provider_radio_selected(tmp_path: Path) -> None:
    """🔵 task 005: ai_config.provider='local' のとき RadioSet で local 選択。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(provider="local")
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        radio = screen.query_one("#ai-form-provider", RadioSet)
        pressed = radio.pressed_button
        assert pressed is not None
        assert pressed.id == "ai-form-radio-local"


async def test_ai_tab_cloud_provider_radio_selected(tmp_path: Path) -> None:
    """🔵 task 005: ai_config.provider='cloud' のとき RadioSet で cloud 選択。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(provider="cloud")
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        radio = screen.query_one("#ai-form-provider", RadioSet)
        pressed = radio.pressed_button
        assert pressed is not None
        assert pressed.id == "ai-form-radio-cloud"


async def test_ai_tab_default_ai_config_when_none(tmp_path: Path) -> None:
    """🔵 task 005: ai_config=None でも AIConfig() 既定で描画される。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        radio = screen.query_one("#ai-form-provider", RadioSet)
        pressed = radio.pressed_button
        assert pressed is not None
        assert pressed.id == "ai-form-radio-local"
        base_url = screen.query_one("#ai-form-local-base-url", Input)
        assert base_url.value == "http://localhost:1234/v1"


async def test_ai_tab_cloud_model_is_label_not_input(tmp_path: Path) -> None:
    """🔵 task 005: Cloud Model は Label (Input ではない)。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(
        provider="local",
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        body = screen.query_one("#help-ai-body", VerticalScroll)
        # Cloud Model 文字列を含む Label がある
        labels = list(body.query(Label))
        joined_labels = "\n".join(str(label.render()) for label in labels)
        assert "anthropic/claude-sonnet-4" in joined_labels
        # cloud-model id の Input は存在しない
        cloud_inputs = [i for i in body.query(Input) if i.id and "cloud" in i.id]
        assert cloud_inputs == []


async def test_ai_tab_hint_static_at_top(tmp_path: Path) -> None:
    """🔵 task 005: AI タブ上部に CLI override hint が出る。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        joined = "\n".join(_ai_body_texts(screen))
        assert AI_FORM_HINT in joined
        assert "CLI override" in joined


async def test_ai_tab_save_button_initially_disabled(tmp_path: Path) -> None:
    """🔵 task 005: 初期 #ai-form-save は disabled=True。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is True


async def test_ai_tab_status_initial_text(tmp_path: Path) -> None:
    """🔵 task 005: #ai-form-status の初期文言は AI_FORM_STATUS_INITIAL。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        status = screen.query_one("#ai-form-status", Static)
        assert AI_FORM_STATUS_INITIAL in str(status.render())


async def test_ai_tab_initial_ai_config_snapshot(tmp_path: Path) -> None:
    """🔵 task 005: _initial_ai_config がタブ初期化時のスナップショット。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:5555/v1",
            model="snapshot-model",
            api_key="",
        ),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        assert screen._initial_ai_config == ai_config


async def test_ai_tab_initial_ai_config_default_when_none(tmp_path: Path) -> None:
    """🔵 task 005: ai_config=None でも _initial_ai_config = AIConfig()。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        assert screen._initial_ai_config == AIConfig()


async def test_ai_tab_input_changed_resets_save_disabled(tmp_path: Path) -> None:
    """🔵 task 005: Input.Changed で _test_ok_for_values=None / Save disabled。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        # 事前条件: Save を一旦 enable し、_test_ok_for_values をセット。
        screen._test_ok_for_values = ("dummy",)
        screen._set_save_enabled(True)
        await pilot.pause()
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is False
        # 入力変更を発生させる
        base_url = screen.query_one("#ai-form-local-base-url", Input)
        base_url.value = "http://localhost:9999/v1"
        await pilot.pause()
        assert screen._test_ok_for_values is None
        assert save_btn.disabled is True


async def test_ai_tab_radio_changed_resets_save_disabled(tmp_path: Path) -> None:
    """🔵 task 005: RadioSet.Changed で _test_ok_for_values=None / Save disabled。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        screen._test_ok_for_values = ("dummy",)
        screen._set_save_enabled(True)
        await pilot.pause()
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is False
        # RadioSet で cloud に切替
        radio = screen.query_one("#ai-form-provider", RadioSet)
        # cloud RadioButton にフォーカスを当てて Enter で切り替える代わりに、
        # value 属性を直接書き換える。
        cloud_rb = radio.query_one("#ai-form-radio-cloud")
        cloud_rb.value = True  # type: ignore[attr-defined]
        await pilot.pause()
        assert screen._test_ok_for_values is None
        assert save_btn.disabled is True


async def test_ai_tab_checkbox_changed_resets_save_disabled(tmp_path: Path) -> None:
    """🔵 task 005: Checkbox.Changed で _test_ok_for_values=None / Save disabled。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        screen._test_ok_for_values = ("dummy",)
        screen._set_save_enabled(True)
        await pilot.pause()
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is False
        cb = screen.query_one("#ai-form-save-api-key", Checkbox)
        cb.value = True
        await pilot.pause()
        assert screen._test_ok_for_values is None
        assert save_btn.disabled is True


async def test_ai_tab_current_form_values_returns_widget_state(
    tmp_path: Path,
) -> None:
    """🔵 task 005: _current_form_values() が現 Widget 値で AIFormValues を返す。"""
    app = _make_app(tmp_path)
    ai_config = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:1234/v1",
            model="snapshot-model",
            api_key="",
        ),
        cloud=AICloudConfig(model="cloud-test-model"),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_config)
        screen.query_one("#ai-form-local-base-url", Input).value = "http://x/y"
        screen.query_one("#ai-form-local-model", Input).value = "edited-model"
        screen.query_one("#ai-form-local-api-key", Input).value = "edited-key"
        screen.query_one("#ai-form-save-api-key", Checkbox).value = True
        await pilot.pause()
        values = screen._current_form_values()
        assert values.provider == "local"
        assert values.local_base_url == "http://x/y"
        assert values.local_model == "edited-model"
        assert values.local_api_key == "edited-key"
        assert values.save_api_key is True
        assert values.cloud_model == "cloud-test-model"


async def test_ai_tab_buttons_present(tmp_path: Path) -> None:
    """🔵 task 005: Test/Save/Reset ボタンが存在する。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        assert screen.query_one("#ai-form-test", Button) is not None
        assert screen.query_one("#ai-form-save", Button) is not None
        assert screen.query_one("#ai-form-reset", Button) is not None


async def test_ai_tab_last_error_none_shows_dash(tmp_path: Path) -> None:
    """🔵 agent.last_error is None の場合、エラー欄に (なし) と表示。"""
    app = _make_app(tmp_path)
    agent = FakeAIAgent(last_error=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=agent)
        joined = "\n".join(_ai_body_texts(screen))
        assert "(なし)" in joined


async def test_ai_tab_last_error_displayed_in_red(tmp_path: Path) -> None:
    """🔵 agent.last_error がある場合、message と timestamp が markup [red]
    または class で表示される。"""
    app = _make_app(tmp_path)
    err = AIErrorInfo(
        message="Connection refused: http://localhost:1234/v1",
        timestamp="2026-04-27T13:42:15",
    )
    agent = FakeAIAgent(last_error=err)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=agent)
        joined = "\n".join(_ai_body_texts(screen))
        assert "Connection refused" in joined
        assert "2026-04-27T13:42:15" in joined
        # 赤字スタイルの判定: markup [red] または .help-ai-error クラス
        body = screen.query_one("#help-ai-body", VerticalScroll)
        red_class_widgets = list(body.query(".help-ai-error"))
        has_red_markup = "[red]" in joined or "red" in joined.lower()
        assert red_class_widgets or has_red_markup


async def test_ai_tab_config_path_shown(tmp_path: Path) -> None:
    """🔵 config_path を渡すと末尾に Config: <path> が出る。"""
    app = _make_app(tmp_path)
    cfg_path = tmp_path / "config.yaml"
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, config_path=cfg_path)
        joined = "\n".join(_ai_body_texts(screen))
        assert "Config" in joined
        assert str(cfg_path) in joined


async def test_ai_tab_config_path_omitted_when_none(tmp_path: Path) -> None:
    """🔵 config_path が None なら Config: 行は出ない。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, config_path=None)
        joined = "\n".join(_ai_body_texts(screen))
        # "Config:" prefix で始まる行は無いはず
        assert "Config:" not in joined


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


# ---------------------------------------------------------------------------
# README ドキュメント検証 (task 012 auto-search-on-select)


def test_readme_mentions_ripgrep() -> None:
    """🔵 task 012: README.md に ripgrep が必須システム依存として記載される。"""
    readme = Path(__file__).resolve().parent.parent / "README.md"
    text = readme.read_text(encoding="utf-8")
    assert "ripgrep" in text
    # macOS インストール手順
    assert "brew install ripgrep" in text


# ---------------------------------------------------------------------------
# app_config 引数 (task 002 ai-settings-edit-ui)


def _make_app_config() -> AppConfig:
    """🔵 Intent: app_config 保持テスト用のサンプル AppConfig を組み立てる。"""
    return AppConfig(
        version=1,
        tree_width=20,
        right_width=15,
        right_visible=True,
        theme="textual-dark",
        ai=AIConfig(
            provider="local",
            local=AILocalConfig(
                base_url="http://localhost:1234/v1",
                model="my-local-model",
                api_key="",
            ),
            cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
        ),
    )


def test_help_screen_no_args_construction() -> None:
    """🔵 引数を一切渡さない HelpScreen() が従来通り生成できる。"""
    screen = HelpScreen()
    assert screen._app_config is None


def test_help_screen_app_config_is_held() -> None:
    """🔵 app_config を渡すと _app_config が同一オブジェクトを保持する。"""
    cfg = _make_app_config()
    screen = HelpScreen(app_config=cfg)
    assert screen._app_config is cfg


def test_help_screen_app_config_default_none() -> None:
    """🔵 app_config を渡さない場合 _app_config is None。"""
    screen = HelpScreen(agent=None, ai_config=None, config_path=None)
    assert screen._app_config is None


def test_help_screen_app_config_keyword_only() -> None:
    """🔵 app_config はキーワード専用引数 (位置引数で TypeError)。"""
    cfg = _make_app_config()
    import pytest

    # current_pane 以降は keyword only。位置引数 6 個目に cfg を置くと TypeError。
    with pytest.raises(TypeError):
        HelpScreen(None, None, None, None, cfg)  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Reset ハンドラ単体 (task 007)


async def test_reset_handler_restores_form_to_initial(tmp_path: Path) -> None:
    """🔵 task 007: _on_reset_pressed が _initial_ai_config 値にフォームを戻す。"""
    initial = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:1234/v1",
            model="initial-model",
            api_key="",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=initial)
        # 編集
        screen.query_one("#ai-form-local-base-url", Input).value = "http://x/v1"
        screen.query_one("#ai-form-local-model", Input).value = "edited"
        screen.query_one("#ai-form-save-api-key", Checkbox).value = True
        # Save 有効状態を擬似的に作る
        screen._test_ok_for_values = ("dummy",)
        screen._set_save_enabled(True)
        await pilot.pause()
        # Reset
        screen._on_reset_pressed()
        await pilot.pause()
        # 各フォーム値が initial に戻る
        assert (
            screen.query_one("#ai-form-local-base-url", Input).value
            == "http://localhost:1234/v1"
        )
        assert screen.query_one("#ai-form-local-model", Input).value == "initial-model"
        assert screen.query_one("#ai-form-save-api-key", Checkbox).value is False
        # Save 無効化 / Test 成功フラグクリア / status は中立に
        assert screen.query_one("#ai-form-save", Button).disabled is True
        assert screen._test_ok_for_values is None
        status = screen.query_one("#ai-form-status", Static)
        assert AI_FORM_STATUS_INITIAL in str(status.render())
