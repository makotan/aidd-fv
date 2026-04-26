"""Textual App skeleton for the AI-assisted TUI file explorer.

旧 ``tui_app.py`` に集中していた DirectoryTree 拡張・既定 FileIO/GitInfo・AI
コンテキスト構築は split-tui-app タスクで以下の専用モジュールへ移動済み:
- ``commands.widgets.explorer_tree`` … ``_ExplorerTree`` と git status 定数
- ``commands.tui_default_services`` … ``_DefaultFileIO`` / ``_DefaultGitInfo``
- ``commands.tui_ai_context`` … ``build_file_context`` / ``build_diff_context``
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.reactive import reactive
from textual.timer import Timer
from textual.widgets import DirectoryTree

from agent_tsumiki.commands.tui_ai_context import (
    DIFF_PRESET_PROMPT,
    build_diff_context,
    build_file_context,
    file_preset_prompt,
)
from agent_tsumiki.commands.tui_default_services import (
    _DefaultFileIO,
    _DefaultGitInfo,
)
from agent_tsumiki.commands.tui_layout import build_main_layout, notify_error
from agent_tsumiki.commands.widgets.ai_chat_panel import AIChatPanel
from agent_tsumiki.commands.widgets.ai_command_palette import (
    AICommandPalette,
    Preset,
)
from agent_tsumiki.commands.widgets.explorer_tree import (
    _GIT_DIR_DIRTY_CLASS as _GIT_DIR_DIRTY_CLASS,  # 🔵 互換 re-export
    _GIT_STATUS_CLASS as _GIT_STATUS_CLASS,  # 🔵 互換 re-export
    _ExplorerTree as _ExplorerTree,  # 🔵 互換 re-export
)
from agent_tsumiki.commands.widgets.file_view_pane import FileViewPane
from agent_tsumiki.commands.widgets.git_info_panel import GitInfoPanel
from agent_tsumiki.commands.widgets.splitter import Splitter
from agent_tsumiki.services.ai_agent import AIAgent, FileContext
from agent_tsumiki.services.config import (
    CURRENT_VERSION,
    MIN_VIEW_WIDTH,
    AppConfig,
    clamp_widths,
    compute_initial_widths,
    load_config,
    save_config,
)
from agent_tsumiki.services.file_io import EditorLaunchError, FileIOService
from agent_tsumiki.services.git_info import GitInfoService


class TuiApp(App[None]):
    """🔵 Header/Footer/3 ペイン構造を持つ TUI のメイン App クラス."""

    CSS_PATH = "tui_app.tcss"
    DIFF_EXCERPT_MAX_LINES: int = 2000  # 🟡 AI トークン爆発を抑える上限。
    _SAVE_DEBOUNCE_SEC: float = 0.5  # 🔵 PRD FR-004: 500ms debounce。

    BINDINGS = [
        Binding("ctrl+s", "save", "Save"),
        Binding("ctrl+r", "reload", "Reload"),
        Binding("ctrl+g", "refresh_git", "Git refresh"),
        Binding("e", "external_editor", "Editor"),
        Binding("ctrl+a", "ai_palette", "AI palette"),
        Binding("ctrl+q", "quit", "Quit"),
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
        terminal_w = self.size.width
        if cfg.tree_width is None or cfg.right_width is None:
            tree_w, _view_w, right_w = compute_initial_widths(terminal_w)
        else:
            tree_w, right_w = clamp_widths(cfg.tree_width, cfg.right_width, terminal_w)
        self.query_one("#tree").styles.width = tree_w
        self.query_one("#right").styles.width = right_w
        if warnings:
            self._notify_error("; ".join(warnings))
        self._refresh_tree_git_status()

    def on_splitter_resized(self, event: Splitter.Resized) -> None:
        tree_w = self.query_one("#tree").size.width
        right_w = self.query_one("#right").size.width
        self._pending_config = AppConfig(
            version=CURRENT_VERSION, tree_width=tree_w, right_width=right_w
        )
        if self._save_timer is not None:
            self._save_timer.stop()
        self._save_timer = self.set_timer(self._SAVE_DEBOUNCE_SEC, self._flush_save)

    def _flush_save(self) -> None:
        if self._pending_config is None:
            return
        try:
            save_config(self._pending_config)
        except OSError as exc:
            self._notify_error(f"config.yaml 保存失敗: {exc}")
        finally:
            self._pending_config = None
            self._save_timer = None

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
        if new is None:
            return
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.load_file(new)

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

    def _refresh_tree_git_status(self) -> None:
        if (tree := self._try_query(_ExplorerTree)) is not None:
            tree.refresh_git_status()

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
