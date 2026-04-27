"""Textual App skeleton for the AI-assisted TUI file explorer.

旧 ``tui_app.py`` に集中していた DirectoryTree 拡張・既定 FileIO/GitInfo・AI
コンテキスト構築は split-tui-app タスクで以下の専用モジュールへ移動済み:
- ``commands.widgets.explorer_tree`` … ``_ExplorerTree`` と git status 定数
- ``commands.tui_default_services`` … ``_DefaultFileIO`` / ``_DefaultGitInfo``
- ``commands.tui_ai_context`` … ``build_file_context`` / ``build_diff_context``
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.reactive import reactive
from textual.timer import Timer
from textual.widgets import Button, DirectoryTree

from aidd_fv.commands.tui_ai_context import (
    DIFF_PRESET_PROMPT,
    build_diff_context,
    build_file_context,
    file_preset_prompt,
)
from aidd_fv.commands.tui_default_services import (
    _DefaultFileIO,
    _DefaultGitInfo,
)
from aidd_fv.commands.tui_layout import build_main_layout, notify_error
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.ai_command_palette import (
    AICommandPalette,
    Preset,
)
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
from aidd_fv.commands.widgets.splitter import Splitter
from aidd_fv.services.ai_agent import AIAgent, FileContext
from aidd_fv.services.config import (
    CURRENT_VERSION,
    MIN_VIEW_WIDTH,
    AppConfig,
    clamp_widths,
    compute_initial_widths,
    load_config,
    save_config,
)
from aidd_fv.services.file_io import EditorLaunchError, FileIOService
from aidd_fv.services.git_info import GitInfoService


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
        # 🔵 タスク004: 右ペイン非表示中に発火した「右ペインを target とする」
        # Resized は #right.size.width=0 を読み込んでしまい right_width を破壊する。
        # その経路でのみ早期 return する (左 splitter の resize は通常通り処理)。
        if not self._right_visible and event.target_id == "right":
            return
        tree_w = self.query_one("#tree").size.width
        # 🔵 非表示中は実 size.width=0 になるため、loaded_cfg / 退避値を採用する。
        if self._right_visible:
            right_w = self.query_one("#right").size.width
        else:
            right_w = self._resolved_right_width()
        # 🟡 タスク005: ヘルパ経由で theme=self.theme が必ず含まれるようにする。
        self._pending_config = self._make_pending_config(
            tree_width=tree_w,
            right_width=right_w,
            right_visible=self._right_visible,
        )
        self._restart_save_timer()

    def _make_pending_config(
        self,
        *,
        tree_width: int | None,
        right_width: int | None,
        right_visible: bool,
    ) -> AppConfig:
        """🟡 タスク005: 全 save トリガー共通の AppConfig 構築ヘルパ。

        theme は常に self.theme を採用し、splitter / トグル等どの保存トリガーから
        でも yaml の `theme` キーが消えないようにする。
        """
        return AppConfig(
            version=CURRENT_VERSION,
            tree_width=tree_width,
            right_width=right_width,
            right_visible=right_visible,
            theme=self.theme,
        )

    def watch_theme(self, old: str, new: str) -> None:
        """🔵 タスク005: Textual reactive。テーマ変更を debounce save に乗せる。

        - 同値再代入は no-op（on_mount での self.theme = cfg.theme が即時に
          watch_theme を発火させ、起動直後に同値で save が走る現象を回避）。
        - base = _pending_config or _loaded_cfg を起点に theme=new を replace。
        - 両方 None の compose 直後等では theme を含む最小 AppConfig を保険として構築。
        """
        if old == new:
            return
        base = self._pending_config or self._loaded_cfg
        if base is None:
            base = AppConfig(
                version=CURRENT_VERSION,
                tree_width=None,
                right_width=None,
                right_visible=self._right_visible,
                theme=new,
            )
        self._pending_config = dataclasses.replace(base, theme=new)
        self._restart_save_timer()

    def _resolved_right_width(self) -> int:
        """🟡 非表示中に save する際の right_width 解決順。

        last_right_width (直近表示時の幅) > loaded_cfg.right_width >
        initial_right_width > MIN_RIGHT_WIDTH の優先で取得する。
        """
        if self._last_right_width is not None:
            return self._last_right_width
        if self._loaded_cfg is not None and self._loaded_cfg.right_width is not None:
            return self._loaded_cfg.right_width
        if self._initial_right_width is not None:
            return self._initial_right_width
        from aidd_fv.services.config import MIN_RIGHT_WIDTH

        return MIN_RIGHT_WIDTH

    def _restart_save_timer(self) -> None:
        """🔵 既存 timer をリセットして 500ms debounce を再開する共通ヘルパ。"""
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
        # 🔵 Bug fix: porcelain は untracked dir / submodule をディレクトリ
        # パスとして報告するため、ChangedFile 経路や外部呼び出しでディレクトリ
        # が current_path に入ることがある。FileViewPane.load_file は
        # `open(path, "rb")` で IsADirectoryError を起こすため、ここで
        # 防御的に弾く (UI には何も表示せず bell も鳴らさない)。
        if new.is_dir():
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
        # 🟡 タスク008: "save" 経由の worktree 切替連鎖。
        if (target := self._pending_switch_path) is not None:
            self._pending_switch_path = None
            self._apply_worktree_switch(target)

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
        # 🔵 タスク006/008: 行数肥大を抑えるためロジックは tui_worktree_switch に委譲。
        from aidd_fv.commands import tui_worktree_switch as _wts

        _wts.apply_worktree_switch(self, new_path)

    def on_git_info_panel_worktree_changed(
        self, event: GitInfoPanel.WorktreeChanged
    ) -> None:
        """🔵 PRD FR-04: worktree 切替要求の受け口 (詳細は委譲先参照)。"""
        from aidd_fv.commands import tui_worktree_switch as _wts

        _wts.handle_worktree_changed(self, event)

    def _rollback_select(self, old_path: Path) -> None:
        """🔵 PRD §8.1: Select.value を二重 Changed なしで old_path に戻す。"""
        from aidd_fv.commands import tui_worktree_switch as _wts

        _wts.rollback_select(self, old_path)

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
        self.push_screen(HelpScreen(current_pane=current))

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
        """🔵 Intent: タスク仕様の Ctrl+B / Header ボタンから呼ばれるトグル本体。

        - 表示中 → 現在幅を `_last_right_width` に退避し、`#right` と
          `#splitter-right` を `display=False` に。
        - 非表示中 → 直前幅 / 初期幅でクランプ復元し再表示。
        - 状態変更後、Header ボタンラベルを更新し、保存をスケジュール。
        """
        self._safely_blur_right_pane()
        right = self.query_one("#right")
        splitter = self.query_one("#splitter-right")
        if self._right_visible:
            self._last_right_width = right.size.width
            right.display = False
            splitter.display = False
            self._right_visible = False
        else:
            right.display = True
            splitter.display = True
            terminal_w = self.size.width
            tree_w = self.query_one("#tree").size.width
            restore = self._last_right_width or self._initial_right_width or 0
            _, restore = clamp_widths(tree_w, restore, terminal_w)
            right.styles.width = restore
            self._right_visible = True
        self._update_header_button_label()
        self._schedule_save_pane_state()

    def _safely_blur_right_pane(self) -> None:
        """🟡 Intent: AIChatPanel Input にフォーカスがある状態で Ctrl+B を
        押した際、focus 配下の widget が消えるとクラッシュ要因になり得る。
        フォーカスを App ルートへ退避することで安全に倒す。
        """
        focused = self.focused
        if focused is None:
            return
        right = self.query_one("#right")
        if right in focused.ancestors_with_self:
            self.set_focus(None)

    def _update_header_button_label(self) -> None:
        """🔵 Intent: トグルボタン #toggle-right のラベルを現状態に同期。"""
        btn = self._try_query_id("#toggle-right", Button)
        if btn is None:
            return
        btn.label = "▶" if self._right_visible else "◀"

    def _try_query_id(self, selector: str, type_):  # type: ignore[no-untyped-def]
        # 🟡 query_one(selector, type) の防御版。compose 直後の不在で例外を吐かない。
        try:
            return self.query_one(selector, type_)
        except Exception:
            return None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """🔵 Intent: AppHeader の #toggle-right ボタン押下を action へ橋渡し。"""
        if event.button.id == "toggle-right":
            self.action_toggle_right_pane()

    def _schedule_save_pane_state(self) -> None:
        """🔵 Intent: トグルで変化した right_visible を pending に反映し
        500ms debounce で永続化する。

        - 既に pending があるなら base にして replace、無ければ loaded_cfg を base。
        - loaded_cfg も未確定 (compose 直後等) なら CURRENT_VERSION の最小 cfg。
        - tree_width / right_width はトグルで変更しないため、base を維持する。
        """
        base = self._pending_config or self._loaded_cfg
        if base is None:
            # 🟡 タスク005: base が None でも theme が消えないよう self.theme を反映。
            base = AppConfig(
                version=CURRENT_VERSION,
                tree_width=None,
                right_width=None,
                right_visible=self._right_visible,
                theme=self.theme,
            )
        self._pending_config = dataclasses.replace(
            base, right_visible=self._right_visible
        )
        self._restart_save_timer()
