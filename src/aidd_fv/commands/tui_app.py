"""Textual App skeleton for the AI-assisted TUI file explorer.

旧 ``tui_app.py`` に集中していた責務は以下の専用モジュールへ分離済み:
- ``commands.widgets.explorer_tree`` … ``_ExplorerTree`` と git status 定数
- ``commands.tui_default_services`` … ``_DefaultFileIO`` / ``_DefaultGitInfo``
- ``commands.tui_ai_context`` … ``build_file_context`` / ``build_diff_context``
- ``commands.tui_worktree_switch`` … worktree 切替の適用 / 確認 / ロールバック
- ``commands.tui_pane_state`` … 右ペイントグル / 幅退避 / debounce save
"""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.reactive import reactive
from textual.timer import Timer
from textual.widgets import Button, DirectoryTree, TabbedContent

from aidd_fv.commands import tui_history_nav as _hn
from aidd_fv.commands import tui_jump_navigation as _jn
from aidd_fv.commands import tui_pane_state as _ps
from aidd_fv.commands import tui_worktree_switch as _wts
from aidd_fv.commands.tui_ai_context import (
    DIFF_PRESET_PROMPT,
    build_diff_context,
    build_file_context,
    file_preset_prompt,
)
from aidd_fv.commands.tui_default_services import _DefaultFileIO, _DefaultGitInfo
from aidd_fv.commands.tui_file_history import FileHistory
from aidd_fv.commands.tui_layout import build_main_layout, notify_error
from aidd_fv.commands.tui_search_state import SearchController
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.annotated_text_area import (
    SelectionCleared,
    TextSelected,
)
from aidd_fv.commands.widgets.ai_command_palette import AICommandPalette, Preset
from aidd_fv.commands.widgets.explorer_tree import (
    _GIT_DIR_DIRTY_CLASS as _GIT_DIR_DIRTY_CLASS,  # 🔵 互換 re-export
    _GIT_STATUS_CLASS as _GIT_STATUS_CLASS,  # 🔵 互換 re-export
    _ExplorerTree as _ExplorerTree,  # 🔵 互換 re-export
)
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.help_screen import (
    HELP_KEY,
    HelpScreen,
    _resolve_current_pane,
)
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from aidd_fv.commands.widgets.splitter import Splitter
from aidd_fv.services.ai_agent import AIAgent, FileContext, create_ai_agent
from aidd_fv.services.config import (
    MIN_VIEW_WIDTH,
    AIConfig,
    AppConfig,
    clamp_widths,
    compute_initial_widths,
    load_config,
)
from aidd_fv.services.file_io import EditorLaunchError, FileIOService
from aidd_fv.services.git_info import GitInfoService
from aidd_fv.services.search_service import SearchService


class TuiApp(App[None]):
    """🔵 Header/Footer/3 ペイン構造を持つ TUI のメイン App クラス."""

    CSS_PATH = "tui_app.tcss"
    TITLE = "aidd-fv"
    DIFF_EXCERPT_MAX_LINES: int = 2000  # 🟡 AI トークン爆発を抑える上限。
    _SAVE_DEBOUNCE_SEC: float = 0.5  # 🔵 PRD FR-004: 500ms debounce。

    BINDINGS = [
        Binding("ctrl+s", "save", "Save"),
        Binding("ctrl+r", "reload", "Reload"),
        Binding("ctrl+g", "refresh_git", "Git refresh"),
        Binding("e", "external_editor", "Editor"),
        Binding("ctrl+a", "ai_palette", "AI palette"),
        Binding("ctrl+q", "quit", "Quit"),
        Binding("ctrl+b", "toggle_right_pane", "Right pane"),
        Binding("H", "toggle_hidden", "Toggle hidden"),
        Binding(HELP_KEY, "show_help", "Help"),
        # 🔵 view-diff-history-nav TASK-003: 履歴ナビ (ブラウザ風 Ctrl+[/Ctrl+])。
        Binding("ctrl+left_square_bracket", "history_back", "戻る", show=False),
        Binding("ctrl+right_square_bracket", "history_forward", "進む", show=False),
    ]

    current_path: reactive[Path | None] = reactive(None)
    dirty: reactive[bool] = reactive(False)
    ai_enabled: reactive[bool] = reactive(False)

    def __init__(
        self,
        root_path: Path,
        agent: AIAgent | None,
        show_hidden: bool,
        *,
        fio: FileIOService | None = None,
        git: GitInfoService | None = None,
        # 🔵 Intent: タスク008 — HelpScreen の AI タブで Provider/Model/Base URL/
        # Config パスを表示するため、TuiApp 経由で受け取る。デフォルト None で
        # 既存呼び出し (テスト群) を破壊しない。
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
    ) -> None:
        super().__init__()
        self.root_path = root_path
        self._agent = agent
        self._show_hidden = show_hidden
        self.ai_enabled = agent is not None
        self._fio: FileIOService = fio if fio is not None else _DefaultFileIO()
        self._git: GitInfoService = git if git is not None else _DefaultGitInfo()
        self._save_timer: Timer | None = None
        self._pending_config: AppConfig | None = None
        # 🔵 Intent: タスク008 — HelpScreen への伝搬用に保持する。
        self._ai_config = ai_config
        self._config_path = config_path
        # 🔵 タスク003: 右ペイントグル状態管理。
        self._last_right_width: int | None = None
        self._right_visible: bool = True
        self._initial_right_width: int | None = None
        # 🔵 タスク004: on_mount でロードした AppConfig を保持し、
        # 非表示中の right_width 退避ソースとして用いる。
        self._loaded_cfg: AppConfig | None = None
        # 🟡 タスク008: dirty 時 "save" 選択 → Saved Message 受信で
        # _apply_worktree_switch を連鎖させるための pending パス。
        self._pending_switch_path: Path | None = None
        # 🔵 Intent: PRD F1/F8 — auto-search-on-select の検索基盤 (TASK-011)。
        self._search_service = SearchService(root=self.root_path)
        self._search_controller = SearchController(
            app=self,
            service=self._search_service,
            root=self.root_path,
            git_panel_factory=self._make_git_panel,
        )
        # 🔵 view-diff-history-nav TASK-003: 履歴 + watch/TabActivated 二重抑止。
        self._file_history: FileHistory = FileHistory()
        self._navigating: bool = False

    def compose(self) -> ComposeResult:
        yield from build_main_layout(
            root_path=self.root_path,
            show_hidden=self._show_hidden,
            fio=self._fio,
            git=self._git,
            agent=self._agent,
            max_tree_w_fn=self._max_tree_w,
            max_right_w_fn=self._max_right_w,
        )

    def on_mount(self) -> None:
        cfg, warnings = load_config()
        # 🔵 タスク004: 後段 (resize ガード / トグル保存) で参照するため保持。
        # クランプ後の実値で持ち直すことで、非表示中も整合する right_width を持つ。
        self._loaded_cfg = cfg
        terminal_w = self.size.width
        if cfg.tree_width is None or cfg.right_width is None:
            tree_w, _view_w, right_w = compute_initial_widths(terminal_w)
        else:
            tree_w, right_w = clamp_widths(cfg.tree_width, cfg.right_width, terminal_w)
        self.query_one("#tree").styles.width = tree_w
        self.query_one("#right").styles.width = right_w
        # 🔵 タスク004: 以降の AppConfig 構築用に、適用後の幅を loaded_cfg にも反映。
        self._loaded_cfg = dataclasses.replace(
            cfg, tree_width=tree_w, right_width=right_w
        )
        # 🔵 タスク003: 復元用の初期幅を保持。
        self._initial_right_width = right_w
        # 🔵 タスク003: cfg.right_visible に基づき起動時の表示状態を反映。
        self._right_visible = cfg.right_visible
        if not cfg.right_visible:
            self.query_one("#right").display = False
            self.query_one("#splitter-right").display = False
            # 🟡 非表示起動時も再表示時の復元値として right_w を保持しておく。
            self._last_right_width = right_w
        self._update_header_button_label()
        # 🔵 タスク004: cfg.theme が保存されていれば Textual reactive に反映する。
        # Textual が知らないテーマ名で InvalidThemeError 等が飛ぶ可能性があるため
        # try/except で防御し、失敗時は警告のみ出して TUI 起動は継続する。
        # 🟡 _loaded_cfg.theme は cfg.theme のまま維持し、ユーザが有効なテーマを
        # 選び直すまで yaml 内の不正値を勝手に上書きしないようにする。
        if cfg.theme is not None:
            try:
                self.theme = cfg.theme  # 🔵 Textual reactive
            except Exception as exc:  # 🔵 不正テーマ名を防御
                self._notify_error(f"theme 復元失敗: {exc}")
        if warnings:
            self._notify_error("; ".join(warnings))
        self._refresh_tree_git_status()

    def on_splitter_resized(self, event: Splitter.Resized) -> None:
        _ps.handle_splitter_resized(self, event)

    def _make_pending_config(
        self,
        *,
        tree_width: int | None,
        right_width: int | None,
        right_visible: bool,
    ) -> AppConfig:
        return _ps.make_pending_config(
            self,
            tree_width=tree_width,
            right_width=right_width,
            right_visible=right_visible,
        )

    def watch_theme(self, old: str, new: str) -> None:
        _ps.handle_theme_changed(self, old, new)

    def _resolved_right_width(self) -> int:
        return _ps.resolved_right_width(self)

    def _restart_save_timer(self) -> None:
        _ps.restart_save_timer(self)

    def _flush_save(self) -> None:
        _ps.flush_save(self)

    def on_unmount(self) -> None:
        if self._save_timer is not None:
            self._save_timer.stop()
            self._save_timer = None
        self._flush_save()

    def _max_tree_w(self) -> int:
        right_w = self.query_one("#right").size.width
        return self.size.width - MIN_VIEW_WIDTH - right_w

    def _max_right_w(self) -> int:
        tree_w = self.query_one("#tree").size.width
        return self.size.width - MIN_VIEW_WIDTH - tree_w

    def on_directory_tree_file_selected(
        self, event: DirectoryTree.FileSelected
    ) -> None:
        self.current_path = event.path

    def _try_query(self, type_):  # type: ignore[no-untyped-def]
        # 🟡 query_one は compose 完了前/widget 未存在で例外を投げる。
        # 全 action 共通の防御パターンをヘルパに集約する。
        try:
            return self.query_one(type_)
        except Exception:
            return None

    def watch_current_path(self, old: Path | None, new: Path | None) -> None:
        # 🔵 view-diff-history-nav TASK-003: 旧 path を履歴に push (詳細は委譲先)。
        _hn.push_old_path_to_history(self, old)
        if new is None:
            return
        # 🔵 Bug fix: porcelain は untracked dir / submodule をディレクトリ
        # パスとして報告するため、ChangedFile 経路や外部呼び出しでディレクトリ
        # が current_path に入ることがある。FileViewPane.load_file は
        # `open(path, "rb")` で IsADirectoryError を起こすため、ここで
        # 防御的に弾く (UI には何も表示せず bell も鳴らさない)。
        if new.is_dir():
            return
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.load_file(new)
        _hn.refresh_history_buttons(self)

    def on_tabbed_content_tab_activated(
        self, event: TabbedContent.TabActivated
    ) -> None:
        # 🔵 view-diff-history-nav TASK-003: 履歴 back 末尾の mode 上書き。
        _hn.update_current_mode(self, event)

    def action_history_back(self) -> None:
        _hn.history_back(self)

    def action_history_forward(self) -> None:
        _hn.history_forward(self)

    def action_save(self) -> None:
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.save()

    def action_reload(self) -> None:
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.reload()

    def action_refresh_git(self) -> None:
        if (panel := self._try_query(GitInfoPanel)) is not None:
            panel.refresh_status()
            self._refresh_tree_git_status()

    def on_file_view_pane_saved(self, event: FileViewPane.Saved) -> None:
        if (panel := self._try_query(GitInfoPanel)) is not None:
            panel.refresh_status()
            self._refresh_tree_git_status()
        # 🟡 タスク008: "save" 経由の worktree 切替連鎖。
        if (target := self._pending_switch_path) is not None:
            self._pending_switch_path = None
            self._apply_worktree_switch(target)

    def on_search_result_panel_jump(self, event: SearchResultPanel.Jump) -> None:
        # 🔵 Intent: PRD F7 - ジャンプ連携。詳細は委譲先参照。
        _jn.handle_jump(self, event)

    def on_git_info_panel_file_chosen(self, event: GitInfoPanel.FileChosen) -> None:
        # 🔵 FR-07 / PRD §5.3.5: GitInfoPanel の OptionList で選択されたファイルを
        # (1) current_path に反映 → reactive 経由で FileViewPane が load_file,
        # (2) _ExplorerTree.reveal_path で左 Tree を当該パスへ同期する。
        self.current_path = event.path
        if (tree := self._try_query(_ExplorerTree)) is not None:
            tree.reveal_path(event.path)

    def _refresh_tree_git_status(self) -> None:
        if (tree := self._try_query(_ExplorerTree)) is not None:
            tree.refresh_git_status()

    def _apply_worktree_switch(self, new_path: Path) -> None:
        """🔵 PRD FR-05: 新 root で TUI 全体をリロード (実体は委譲先参照)。"""
        _wts.apply_worktree_switch(self, new_path)

    def on_git_info_panel_worktree_changed(
        self, event: GitInfoPanel.WorktreeChanged
    ) -> None:
        """🔵 PRD FR-04: worktree 切替要求の受け口 (詳細は委譲先参照)。"""
        _wts.handle_worktree_changed(self, event)

    def _rollback_select(self, old_path: Path) -> None:
        """🔵 PRD §8.1: Select.value を二重 Changed なしで old_path に戻す。"""
        _wts.rollback_select(self, old_path)

    def reset_history(self) -> None:
        """🔵 PRD US-4: worktree 切替時に履歴を空にしボタンを disabled に戻す。"""
        self._file_history.clear()
        _hn.refresh_history_buttons(self)

    def action_external_editor(self) -> None:
        # 🔵 FR-105/106: `e` で $EDITOR を suspend 起動し、終了後 reload する。
        if self.current_path is None:
            self.bell()
            return
        with self.suspend():
            try:
                self._fio.launch_editor(self.current_path)
            except EditorLaunchError as exc:
                self._notify_error(f"editor failed: {exc}")
                return
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.reload()

    def _notify_error(self, msg: str) -> None:
        notify_error(self, msg)

    def action_toggle_hidden(self) -> None:
        # 🔵 Intent: 実行中に dotfile 表示を切り替える。Tree が無い compose 直後等は
        # bell を鳴らさず静かに return する（Help などの ModalScreen 上から押された
        # 場合の保険）。
        tree = self._try_query(_ExplorerTree)
        if tree is None:
            return
        self._show_hidden = not self._show_hidden
        tree.set_show_hidden(self._show_hidden)
        self.notify(
            f"隠しファイル: {'表示' if self._show_hidden else '非表示'}",
            timeout=2,
        )

    def action_show_help(self) -> None:
        # 🔵 PRD F-01: `?` で HelpScreen を push。
        # Modal push でフォーカスが奪われるため current pane を先に解決して渡す。
        current = _resolve_current_pane(self)
        # 🔵 Intent: タスク008 — AI タブ描画用に agent / ai_config / config_path
        # を HelpScreen に伝搬する。すべて None でも HelpScreen 側で安全に動作。
        # 🔵 Intent: タスク003 (ai-settings-edit-ui) — Save 経路で
        # dataclasses.replace(app_config, ai=...) のベースに使うため、
        # 現在ロード済みの AppConfig (_loaded_cfg) も伝搬する。
        self.push_screen(
            HelpScreen(
                current_pane=current,
                agent=self._agent,
                ai_config=self._ai_config,
                config_path=self._config_path,
                app_config=self._loaded_cfg,
            )
        )

    def replace_ai_agent(self) -> None:
        """🔵 ai-settings-edit-ui task 003 / PRD F4 / F5 / §5.3.

        Save 後の動的 agent 差し替え経路。`self._ai_config` から
        `create_ai_agent(enabled=True)` で再生成し、`self._agent` と
        `AIChatPanel._agent` を差し替える。CLI override は適用しない
        (PRD F5: CLI override は初期 agent 生成にのみ適用)。

        - 再生成結果が None (cloud 経路で env キー無し等) の場合は
          AIChatPanel.set_agent(None) を呼んで disabled モードに遷移する。
        - AIChatPanel が未マウント (`_try_query` が None) の場合は
          self._agent のみ差し替えてスキップする。
        - メインスレッドから呼ぶこと (set_agent の前提)。
        """
        new_agent = create_ai_agent(self._ai_config, enabled=True)
        self._agent = new_agent
        if (chat := self._try_query(AIChatPanel)) is not None:
            chat.set_agent(new_agent)

    def action_ai_palette(self) -> None:
        # 🔵 FR-109: Ctrl+A で AICommandPalette。AI 無効なら bell。
        chat = self._try_query(AIChatPanel)
        if chat is None or chat._agent is None:
            self.bell()
            return
        self.push_screen(AICommandPalette(), self._on_preset_selected)

    def _on_preset_selected(self, preset: Preset | None) -> None:
        # 🔵 Palette dismiss コールバック: preset.kind に応じてプロンプト生成。
        if preset is None or (chat := self._try_query(AIChatPanel)) is None:
            return
        if preset.kind == "diff":
            chat.submit_with_context(
                DIFF_PRESET_PROMPT, diff_context=self._build_diff_context()
            )
            return
        file_ctx = self._build_file_context()
        if file_ctx is None:
            chat._append_error("No file selected.")
            return
        chat.submit_with_context(
            file_preset_prompt(preset.kind, file_ctx.path), file_context=file_ctx
        )

    def _build_file_context(self) -> FileContext | None:
        return build_file_context(self.current_path, self._fio)

    def _build_diff_context(self) -> str | None:
        return build_diff_context(
            self.current_path,
            self.root_path,
            self._git,
            self.DIFF_EXCERPT_MAX_LINES,
        )

    def action_toggle_right_pane(self) -> None:
        """🔵 Ctrl+B / Header ボタンから呼ばれる右ペイントグル (詳細は委譲先参照)。"""
        _ps.toggle_right_pane(self)

    def _safely_blur_right_pane(self) -> None:
        _ps.safely_blur_right_pane(self)

    def _update_header_button_label(self) -> None:
        _ps.update_header_button_label(self)

    def _try_query_id(self, selector: str, type_):  # type: ignore[no-untyped-def]
        # 🟡 query_one(selector, type) の防御版。compose 直後の不在で例外を吐かない。
        try:
            return self.query_one(selector, type_)
        except Exception:
            return None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """🔵 Intent: AppHeader の #toggle-right と FileViewPane 履歴ボタン
        (#history-back / #history-forward) を action へ橋渡し。"""
        if event.button.id == "toggle-right":
            self.action_toggle_right_pane()
        elif event.button.id == "history-back":
            self.action_history_back()
        elif event.button.id == "history-forward":
            self.action_history_forward()

    def _schedule_save_pane_state(self) -> None:
        _ps.schedule_save_pane_state(self)

    # 🔵 Intent: PRD F1/F8/F9 — auto-search-on-select 統合 (TASK-011).
    def _make_git_panel(self) -> GitInfoPanel:
        # 🔵 SearchController.exit_search_mode の #git 復元 factory。
        return GitInfoPanel(git=self._git, cwd=self.root_path, id="git")

    def on_text_selected(self, event: TextSelected) -> None:
        # 🔵 PRD F1/F8 — 選択確定を SearchController に dispatch (flag off で no-op)。
        # 🟡 textual.events.TextSelected (Screen 由来) と handler 名が衝突するため
        # AnnotatedTextArea.TextSelected (= keyword 属性持ち) のみを処理する。
        if not isinstance(event, TextSelected):
            return
        if not self._auto_search_enabled():
            return
        self._search_controller.on_text_selected(event.keyword)

    def on_selection_cleared(self, event: SelectionCleared) -> None:
        # 🔵 PRD F1 — 選択解除を dispatch (flag off で no-op)。
        if not isinstance(event, SelectionCleared):
            return
        if not self._auto_search_enabled():
            return
        self._search_controller.on_selection_cleared()

    @staticmethod
    def _auto_search_enabled() -> bool:
        # 🟡 PRD Open Q: フェーズ2安定化後に削除予定。"0" のみ無効、既定有効。
        return os.environ.get("AIDD_FV_AUTO_SEARCH", "1") != "0"
