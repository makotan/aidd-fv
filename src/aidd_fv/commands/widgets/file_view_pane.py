"""FileViewPane: View/Diff tabbed widget for the central pane (TASK-008/009/010).

🔵 Intent: load_file → TextArea 表示, dirty 管理, Ctrl+S で write_text を呼ぶ
保存サイクル, CRLF newline 維持を担う。Diff タブは TASK-010 で `DiffView`
Widget へ差し替えられ、タブ切替時の lazy 取得は維持しつつ
`DiffView.show_diff(path)` へ delegate する。
"""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import TabbedContent, TabPane, TextArea

from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.services.file_io import (
    BinaryFileError,
    FileContent,
    FileIOService,
    FileTooLargeError,
)
from aidd_fv.services.git_info import (
    ChangeKind,
    GitInfoService,
    get_changed_lines,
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
                yield AnnotatedTextArea(
                    "", id="text-area", read_only=False, show_line_numbers=True
                )
            with TabPane("Diff", id="diff-tab"):
                # 🟡 Intent: TASK-010 — 旧 Static(id="diff-static") を DiffView
                # に置き換え、scope/mode 切替・キャッシュを DiffView 側で管理する。
                # 🟡 Intent: DiffView は Static 派生で自身ではスクロールしないため、
                # VerticalScroll でラップしてはみ出した行をスクロール可能にする。
                with VerticalScroll(id="diff-scroll"):
                    yield DiffView(
                        git=self._git,
                        cwd=self._cwd,
                        id="diff-view",
                    )

    # 🔵 Intent: PRD FR-07 — 外部から cwd を差し替える公開 API。
    # 配下の DiffView も追従させる。`refresh_diff` は呼び側責務。
    def set_cwd(self, new_path: Path) -> None:
        self._cwd = new_path
        try:
            diff_view = self.query_one("#diff-view", DiffView)
        except Exception:
            return
        diff_view.set_cwd(new_path)

    # 🔵 Intent: PRD FR-05 / FR-07 — 編集中の状態を破棄して空表示に戻す。
    # `_suppress_changed` で text 代入時の Changed イベントを吸収し、
    # dirty が誤って True に立たないようにする。
    def clear(self) -> None:
        try:
            text_area = self.query_one("#text-area", AnnotatedTextArea)
        except Exception:
            text_area = None
        if text_area is not None:
            self._suppress_changed += 1
            text_area.text = ""
            text_area.changed_lines = {}
        self._loaded = None
        self._current_path = None
        self.dirty = False
        # DiffView もクリアする (path 依存表示を空に戻す)。
        try:
            diff_view = self.query_one("#diff-view", DiffView)
        except Exception:
            return
        diff_view.clear()

    # 🔵 Intent: 指定パスを読み込み View タブに表示する。
    # FileTooLargeError / BinaryFileError は警告メッセージで置換する。
    def load_file(self, path: Path) -> None:
        text_area = self.query_one("#text-area", AnnotatedTextArea)
        try:
            content = self._fio.read_text(path)
        except FileTooLargeError:
            self._suppress_changed += 1
            text_area.text = "(File too large to display, >2MB)"
            self._loaded = None
            self._current_path = path
            self.dirty = False
            self._recompute_changed_lines()
            self._refresh_diff_if_active()
            return
        except BinaryFileError:
            self._suppress_changed += 1
            text_area.text = "(Binary file: cannot display)"
            self._loaded = None
            self._current_path = path
            self.dirty = False
            self._recompute_changed_lines()
            self._refresh_diff_if_active()
            return

        self._loaded = content
        self._current_path = path
        self._suppress_changed += 1
        text_area.text = content.content
        # 🔵 Intent: TextArea.available_languages を動的に評価し、サポート対象の
        # 言語のみシンタックスハイライトを設定。後続タスクで register_language
        # により typescript / ruby などをインスタンス単位で追加できるようにする。
        hint = content.language_hint
        available = set(text_area.available_languages)
        if hint is not None and hint in available:
            text_area.language = hint
        else:
            text_area.language = None
        self.dirty = False
        self._recompute_changed_lines()
        self._refresh_diff_if_active()

    # 🟡 Intent: Diff タブがアクティブなときに別ファイルが選択された場合、
    # `on_tabbed_content_tab_activated` はタブ切替時しか発火しないため、
    # ここで明示的に DiffView.show_diff を呼んで追従させる。View タブが
    # アクティブな間は呼ばないので NFR-001 (選択 100ms / lazy 取得) を維持する。
    def _refresh_diff_if_active(self) -> None:
        if self._current_path is None:
            return
        try:
            tabs = self.query_one("#tabs", TabbedContent)
        except Exception:
            return
        if tabs.active == "diff-tab":
            self.show_diff(self._current_path)

    # 🔵 Intent: 現在のパスを再読込する。未ロード時は no-op。
    def reload(self) -> None:
        if self._current_path is not None:
            self.load_file(self._current_path)

    # 🔵 Intent: 現在の TextArea 内容を fio.write_text 経由で書き戻す。
    # 例外時は dirty を維持し Saved を発火しない。
    def save(self) -> None:
        if self._loaded is None or self._current_path is None:
            return
        text_area = self.query_one("#text-area", AnnotatedTextArea)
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
        self._recompute_changed_lines()
        self.post_message(self.Saved())

    # 🔵 Intent: get_changed_lines を呼び AnnotatedTextArea.changed_lines を更新する。
    def _recompute_changed_lines(self) -> None:
        """AnnotatedTextArea.changed_lines を最新の git diff で更新する。

        - _current_path が None / _loaded が None → 空辞書を反映
          (FileTooLarge / Binary も _loaded is None なので空辞書フォールバック)
        - 例外時は空辞書 (UI を壊さない / NFR-004)
        """
        text_area = self.query_one("#text-area", AnnotatedTextArea)
        if self._current_path is None or self._loaded is None:
            text_area.changed_lines = {}
            return
        try:
            result: dict[int, ChangeKind] = get_changed_lines(
                self._cwd, self._current_path
            )
        except Exception:
            result = {}
        text_area.changed_lines = result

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

    # 🟡 Intent: TASK-010 — Diff タブの実 widget を `DiffView` に差し替えたため、
    # 本メソッドは単純な delegate に縮退。フォールバック表示
    # (Not a git repository / No changes / Binary) は DiffView 内部で完結する。
    def show_diff(self, path: Path) -> None:
        self.query_one("#diff-view", DiffView).show_diff(path)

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
            # 🟡 Intent: TASK-007 で DiffView に追加された BINDINGS (s/i/1/2/3)
            # を有効化するため focus を移す。`query_one` 後に focus すれば
            # マウント直後でも安全。
            try:
                self.query_one("#diff-view", DiffView).focus()
            except Exception:
                # DiffView がまだマウントされていない極端なケースは sink。
                return
