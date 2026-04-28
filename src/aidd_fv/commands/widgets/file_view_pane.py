"""FileViewPane: View/Diff tabbed widget for the central pane (TASK-008/009/010).

🔵 Intent: load_file → TextArea 表示, dirty 管理, Ctrl+S で write_text を呼ぶ
保存サイクル, CRLF newline 維持を担う。Diff タブは TASK-010 で `DiffView`
Widget へ差し替えられ、タブ切替時の lazy 取得は維持しつつ
`DiffView.show_diff(path)` へ delegate する。
"""

from __future__ import annotations

from pathlib import Path

from textual import events
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, VerticalScroll
from textual.events import Resize
from textual.message import Message
from textual.reactive import reactive
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Button, Static, TabbedContent, TabPane, TextArea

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


# ---------------------------------------------------------------------------
# Module-level pure helpers (Plan: view-diff-header-bar)


def _format_relative_path(current: Path | None, cwd: Path) -> str:
    """🔵 cwd 相対パスを返すヘルパ。

    - current is None → ""
    - current が cwd 配下 → str(current.relative_to(cwd))
    - cwd 外 (ValueError) → str(current) (絶対パスフォールバック)
    """
    if current is None:
        return ""
    try:
        return str(current.relative_to(cwd))
    except ValueError:
        return str(current)


def truncate_path_left(text: str, max_width: int, ellipsis: str = "...") -> str:
    """🔵 左側を ellipsis で省略して max_width に収める pure function。

    実装ルール (Plan: view-diff-header-bar / Task 004):
    - max_width <= 0 → ""
    - len(text) <= max_width → text (そのまま)
    - max_width <= len(ellipsis) → text[-max_width:] (ellipsis を入れず末尾切詰)
    - else → ellipsis + text[-(max_width - len(ellipsis)):]

    str.len ベースで実装。CJK 全角は厳密に評価しないが、他 widget と同じ
    cell-wide 仮定 (1 文字 = 1 セル) で十分。
    """
    if max_width <= 0:
        return ""
    if len(text) <= max_width:
        return text
    elen = len(ellipsis)
    if max_width <= elen:
        return text[-max_width:]
    return ellipsis + text[-(max_width - elen) :]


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
        # 🔵 PRD §5.2 click-to-copy-path: titlebar フラッシュ用タイマー。
        # 連続クリック時は最後のクリックを起点に再スタートできるよう
        # 既存タイマーを stop してから差し替える。
        self._copy_flash_timer: Timer | None = None

    def compose(self) -> ComposeResult:
        # 🔵 Intent: view-diff-header-bar — 2 段兄弟構成。
        # 上段 (#file-view-titlebar, height:1) にファイル名 Static と履歴
        # ボタン群を配置し、下段 (#tabs) で TabbedContent を全幅占有する。
        # 旧 view-diff-tab-restore の Horizontal 兄弟 (overlay/dock 撤去版)
        # を更にシンプル化。`#tabs` の id は既存テスト互換のため維持する。
        with Horizontal(id="file-view-titlebar"):
            yield Static("", id="file-view-path")
            # 🔵 Intent: PRD §3.1 F-8 — 履歴ナビゲーション用のボタン群。
            # `Button.Pressed` ハンドラ配線は TuiApp 側 (TASK-003) で行う。
            with Container(id="history-buttons"):
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield AnnotatedTextArea(
                    "", id="text-area", read_only=False, show_line_numbers=True
                )
            with TabPane("Diff", id="diff-tab"):
                # 🟡 Intent: TASK-010 — 旧 Static(id="diff-static") を
                # DiffView に置き換え、scope/mode 切替・キャッシュを
                # DiffView 側で管理する。
                # 🟡 Intent: DiffView は Static 派生で自身ではスクロール
                # しないため、VerticalScroll でラップしてはみ出した行を
                # スクロール可能にする。
                with VerticalScroll(id="diff-scroll"):
                    yield DiffView(
                        git=self._git,
                        cwd=self._cwd,
                        id="diff-view",
                    )

    # 🔵 Intent: Plan: view-diff-header-bar — current_path / cwd から相対パス
    # を計算し Static#file-view-path を update する。未マウント時 (compose 前)
    # は黙って return (defensive)。Task 004: 利用可能幅に応じて左側を ellipsis
    # で省略する (truncate_path_left)。
    def _update_titlebar_path(self) -> None:
        try:
            label = self.query_one("#file-view-path", Static)
        except Exception:
            return
        text = _format_relative_path(self._current_path, self._cwd)
        # 🟡 padding 0 1 (左右 1 セル) を控除した利用可能幅。region.width == 0
        # の場合は未マウント想定で省略をスキップ (on_resize で再計算される)。
        region_width = label.region.width
        if region_width <= 0:
            label.update(text)
            return
        available = region_width - 2
        label.update(truncate_path_left(text, available))

    # 🔵 Intent: Plan: view-diff-header-bar / Task 004 — titlebar の利用可能幅
    # 変化時 (ターミナルリサイズ・ペイン分割サイズ変化など) に再計算する。
    # Static.update は同一テキストなら no-op に近いので頻繁に呼ばれても OK。
    def on_resize(self, event: Resize) -> None:
        self._update_titlebar_path()

    # 🔵 Intent: PRD §3.1 F-8 — 履歴端でボタンを disabled に切り替える
    # 公開 API。ボタン未マウント時 (compose 直前等) は無視 (defensive)。
    def set_history_buttons_enabled(self, *, back: bool, forward: bool) -> None:
        try:
            back_btn = self.query_one("#history-back", Button)
            back_btn.disabled = not back
        except Exception:
            # 未マウント時は黙って吸収する。
            pass
        try:
            forward_btn = self.query_one("#history-forward", Button)
            forward_btn.disabled = not forward
        except Exception:
            pass

    # 🔵 Intent: PRD FR-07 — 外部から cwd を差し替える公開 API。
    # 配下の DiffView も追従させる。`refresh_diff` は呼び側責務。
    def set_cwd(self, new_path: Path) -> None:
        self._cwd = new_path
        # 🔵 view-diff-header-bar: cwd 切替で titlebar 相対表示を再計算する。
        self._update_titlebar_path()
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
        # 🔵 view-diff-header-bar: titlebar を空文字に戻す。
        self._update_titlebar_path()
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
            self._update_titlebar_path()
            self._recompute_changed_lines()
            self._refresh_diff_if_active()
            return
        except BinaryFileError:
            self._suppress_changed += 1
            text_area.text = "(Binary file: cannot display)"
            self._loaded = None
            self._current_path = path
            self.dirty = False
            self._update_titlebar_path()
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
        self._update_titlebar_path()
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

    # ------------------------------------------------------------------
    # 🔵 PRD §5.2 click-to-copy-path: F-1 (header click) / F-3 (flash)
    # ------------------------------------------------------------------

    def _copy_path_to_clipboard(self, suffix: str = "") -> None:
        """🔵 PRD §5.2 — current_path のテキストをクリップボードへコピーする。

        - `_current_path is None` のときは no-op (titlebar フラッシュも発火しない)
        - cwd 配下なら相対パス、外なら絶対パス (`_format_relative_path`)
        - `suffix` は task 003 (gutter click) で `:LINE` を付けるための拡張用
        """
        if self._current_path is None:
            return
        text = _format_relative_path(self._current_path, self._cwd) + suffix
        # 🟢 Intent: Textual の App.copy_to_clipboard(text) を使用する
        # (PRD/Plan は `copy_to_text` と記載していたが実 API は `copy_to_clipboard`)。
        self.app.copy_to_clipboard(text)
        self._flash_titlebar()

    def _flash_titlebar(self) -> None:
        """🔵 PRD §5.2/§5.4 — titlebar に `--copied` クラスを付与し 600ms 後に外す。

        既存タイマーがあれば stop して上書きすることで、連続クリック時に
        最後のクリックから 0.6 秒後にクラスが外れる挙動になる。
        """
        try:
            titlebar = self.query_one("#file-view-titlebar", Horizontal)
        except Exception:
            return
        if self._copy_flash_timer is not None:
            try:
                self._copy_flash_timer.stop()
            except Exception:
                pass
            self._copy_flash_timer = None
        titlebar.add_class("file-view-titlebar--copied")
        self._copy_flash_timer = self.set_timer(0.6, self._unhighlight_titlebar)

    def _unhighlight_titlebar(self) -> None:
        """🟡 アンマウント耐性 — Pane が消えた後にタイマーが発火しても安全。"""
        if not self.is_mounted:
            return
        try:
            titlebar = self.query_one("#file-view-titlebar", Horizontal)
        except Exception:
            return
        titlebar.remove_class("file-view-titlebar--copied")
        self._copy_flash_timer = None

    def on_click(self, event: events.Click) -> None:
        """🟡 id ベース dispatch — `#file-view-path` クリックでパスをコピー。

        history ボタン (`#history-back` / `#history-forward`) の Click が
        バブルアップしてもこの分岐に入らないよう、id 完全一致で判定する。
        """
        widget = getattr(event, "widget", None)
        if widget is None:
            return
        if getattr(widget, "id", None) == "file-view-path":
            self._copy_path_to_clipboard("")

    # ------------------------------------------------------------------
    # 🔵 PRD §5.2 click-to-copy-path: F-2 (gutter click → path:line copy)
    # ------------------------------------------------------------------

    def on_annotated_text_area_line_number_clicked(
        self, message: AnnotatedTextArea.LineNumberClicked
    ) -> None:
        """🔵 PRD §5.2 - gutter クリックで suffix 付きパスをコピーする。

        002 で post される ``LineNumberClicked.suffix`` (``":N"`` または
        ``":S-E"``) をそのまま 001 で実装した ``_copy_path_to_clipboard``
        に渡し、F-1 (header click) と同じコピー + flash 機構を再利用する。
        ``_current_path is None`` 時の早期 return は ``_copy_path_to_clipboard``
        側で処理されるため、本ハンドラでは無条件に呼ぶだけでよい。
        """
        self._copy_path_to_clipboard(message.suffix)
