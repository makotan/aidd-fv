"""FileViewPane: View/Diff tabbed widget for the central pane (TASK-008/009).

🔵 Intent: load_file → TextArea 表示, dirty 管理, Ctrl+S で write_text を呼ぶ
保存サイクル, CRLF newline 維持を担う。Diff タブは TASK-009 で本実装され、
タブ切替時に `git diff -- <path>` を Syntax(language="diff") でレンダする。
"""

from __future__ import annotations

from pathlib import Path

from rich.syntax import Syntax
from rich.text import Text
from textual.app import ComposeResult
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static, TabbedContent, TabPane, TextArea

from agent_tsumiki.services.file_io import (
    BinaryFileError,
    FileContent,
    FileIOService,
    FileTooLargeError,
)
from agent_tsumiki.services.git_info import GitInfoService, NotAGitRepoError

# 🔵 Intent: TextArea が組込みでサポートする言語のみ language= に渡す。
# detect_language_hint が返しうる値のうち TextArea.available_languages に
# 含まれないもの (typescript, ruby など) は None フォールバックする。
_TEXTAREA_SUPPORTED_LANGUAGES: frozenset[str] = frozenset(
    {
        "bash",
        "css",
        "go",
        "html",
        "java",
        "javascript",
        "json",
        "markdown",
        "python",
        "regex",
        "rust",
        "sql",
        "toml",
        "xml",
        "yaml",
    }
)


class FileViewPane(Widget):
    """🔵 中央ペインの View/Diff タブを束ねる Widget。

    - View タブは TextArea でテキスト編集
    - Diff タブは TASK-009 で本実装される (現状はプレースホルダ Static)
    - dirty reactive で TabPane "View" のラベルを `View *` に切替
    - save() 成功時に Saved メッセージを post する
    """

    # 🔵 Intent: dirty=True で TabPane ラベルを "View *" に変更する。
    dirty: reactive[bool] = reactive(False)

    class DirtyChanged(Message):
        """🔵 Intent: dirty 状態の変化を親 (TuiApp) に通知する。"""

        def __init__(self, dirty: bool) -> None:
            super().__init__()
            self.dirty = dirty

    class Saved(Message):
        """🔵 Intent: 保存成功を親に通知し、git status 再取得などの
        フックポイントとして利用される (TASK-009)。"""

    def __init__(
        self,
        *,
        fio: FileIOService,
        git: GitInfoService,
        cwd: Path,
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: FileIOService / GitInfoService を DI で受け取り、テスト時は
        # FakeFileIO / FakeGitInfo に差し替え可能とする。cwd は git diff の作業
        # ディレクトリ (リポジトリルート想定) として使う。
        super().__init__(id=id)
        self._fio = fio
        self._git = git
        self._cwd = cwd
        self._loaded: FileContent | None = None
        self._current_path: Path | None = None
        # 🔵 Intent: TextArea.text 代入は post_message(Changed) を非同期で
        # 投げるため、load_file 直後に届く Changed を 1 回スキップする
        # カウンタで吸収する (sync フラグでは間に合わない)。
        self._suppress_changed: int = 0

    def compose(self) -> ComposeResult:
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield TextArea("", id="text-area", read_only=False)
            with TabPane("Diff", id="diff-tab"):
                yield Static("(diff placeholder)", id="diff-static")

    # 🔵 Intent: 指定パスを読み込み View タブに表示する。
    # FileTooLargeError / BinaryFileError は警告メッセージで置換する。
    def load_file(self, path: Path) -> None:
        text_area = self.query_one("#text-area", TextArea)
        try:
            content = self._fio.read_text(path)
        except FileTooLargeError:
            self._suppress_changed += 1
            text_area.text = "(File too large to display, >2MB)"
            self._loaded = None
            self._current_path = path
            self.dirty = False
            return
        except BinaryFileError:
            self._suppress_changed += 1
            text_area.text = "(Binary file: cannot display)"
            self._loaded = None
            self._current_path = path
            self.dirty = False
            return

        self._loaded = content
        self._current_path = path
        self._suppress_changed += 1
        text_area.text = content.content
        # 🔵 Intent: TextArea がサポートする言語のみシンタックスハイライトを設定。
        hint = content.language_hint
        if hint is not None and hint in _TEXTAREA_SUPPORTED_LANGUAGES:
            text_area.language = hint
        else:
            text_area.language = None
        self.dirty = False

    # 🔵 Intent: 現在のパスを再読込する。未ロード時は no-op。
    def reload(self) -> None:
        if self._current_path is not None:
            self.load_file(self._current_path)

    # 🔵 Intent: 現在の TextArea 内容を fio.write_text 経由で書き戻す。
    # 例外時は dirty を維持し Saved を発火しない。
    def save(self) -> None:
        if self._loaded is None or self._current_path is None:
            return
        text_area = self.query_one("#text-area", TextArea)
        new_text = text_area.text
        try:
            self._fio.write_text(self._current_path, new_text, self._loaded.newline)
        except Exception:
            # 🔵 Intent: 書込失敗時は dirty=True のまま、Saved も発火しない。
            return

        # 🔵 Intent: 保存成功で _loaded を新しい content に差し替え (newline 維持)。
        self._loaded = FileContent(
            path=self._loaded.path,
            content=new_text,
            newline=self._loaded.newline,
            size=len(new_text.encode("utf-8")),
            language_hint=self._loaded.language_hint,
        )
        self.dirty = False
        self.post_message(self.Saved())

    # 🔵 Intent: dirty 変化に応じて TabPane "View" のラベルを切替し
    # DirtyChanged メッセージを post する。
    def watch_dirty(self, dirty: bool) -> None:
        # compose 前は #tabs が存在しないので safe-query する。
        try:
            tabs = self.query_one("#tabs", TabbedContent)
        except Exception:
            return
        try:
            view_tab = tabs.get_tab("view-tab")
        except Exception:
            return
        view_tab.label = "View *" if dirty else "View"
        self.post_message(self.DirtyChanged(dirty))

    # 🔵 Intent: TextArea 編集で dirty を立てる。load_file 直後の自動 Changed は
    # _suppress_changed カウンタで吸収する。
    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self._suppress_changed > 0:
            self._suppress_changed -= 1
            return
        if self._loaded is None:
            return
        self.dirty = True

    # 🔵 Intent: Diff タブに `git diff -- <path>` を Syntax(language="diff") で
    # レンダする。非 git / 変更無し / 未選択 のフォールバックも担う。
    def show_diff(self, path: Path) -> None:
        diff_static = self.query_one("#diff-static", Static)
        try:
            if not self._git.is_git_repo(self._cwd):
                diff_static.update(Text("Not a git repository", style="dim"))
                return
            diff_text = self._git.get_diff(self._cwd, path)
        except NotAGitRepoError:
            diff_static.update(Text("Not a git repository", style="dim"))
            return
        if not diff_text:
            diff_static.update(Text("No changes", style="dim"))
            return
        diff_static.update(Syntax(diff_text, "diff", theme="monokai", word_wrap=True))

    # 🔵 Intent: Diff タブ切替で遅延ロード。NFR-001 (選択 100ms) を保つため
    # ファイル選択タイミングでは diff を取得しない。
    def on_tabbed_content_tab_activated(
        self, event: TabbedContent.TabActivated
    ) -> None:
        # 🔵 Intent: TabActivated.pane は TabPane なので id は "diff-tab"。
        # event.tab は ContentTab で id にプレフィックス
        # `--content-tab-` が付くため pane を見るのが堅い。
        pane = getattr(event, "pane", None)
        pane_id = getattr(pane, "id", None) if pane is not None else None
        if pane_id == "diff-tab" and self._current_path is not None:
            self.show_diff(self._current_path)
