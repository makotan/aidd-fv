"""SearchResultPanel: project-wide search results widget.

🔵 Intent: PRD §5.1 #search-result — `SearchResult` を受け取り、
Files / Matches の 2 セクションを `OptionList` で表示する。Enter で
`Jump(path, line)` メッセージを post し、TuiApp 側で対象ファイル/行へ
ジャンプする (PRD F2/F4)。ripgrep 未導入時は install 手順表示に切替。
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from aidd_fv.services.search_service import (
    FileNameHit,
    GrepHit,
    SearchResult,
)

# 🔵 PRD §5.4: ripgrep 未導入時のインストール手順 (3 OS)
_INSTALL_MACOS: str = "macOS:   brew install ripgrep"
_INSTALL_LINUX: str = "Linux:   apt install ripgrep / dnf install ripgrep"
_INSTALL_WINDOWS: str = "Windows: winget install BurntSushi.ripgrep.MSVC"


def _format_files_header(count: int, truncated: bool) -> str:
    # 🔵 Intent: PRD §5.4 — `Files (n)` / 上限超過時 `Files (n+) — +K more`。
    if truncated:
        return f"Files ({count}+) — +{count} more"
    return f"Files ({count})"


def _format_matches_header(count: int, truncated: bool) -> str:
    # 🔵 Intent: PRD §5.4 — `Matches (n)` / 上限超過時 `Matches (n+) — +K more`。
    if truncated:
        return f"Matches ({count}+) — +{count} more"
    return f"Matches ({count})"


def _format_file_hit_label(hit: FileNameHit) -> Text:
    # 🔵 Intent: ファイル名ヒットは root 相対パス文字列 1 行で表示する。
    text = Text(str(hit.path))
    text.no_wrap = True
    text.overflow = "ellipsis"
    return text


def _format_grep_hit_label(hit: GrepHit) -> Text:
    # 🔵 Intent: PRD §5.4 — `path:line` ヘッダ + before/matched/after 複数行。
    # matched 行は bold で強調、ヘッダは accent カラーで視認性を上げる。
    text = Text()
    text.append(f"{hit.path}:{hit.line}", style="bold cyan")
    for line in hit.before:
        text.append(f"\n  {line}", style="dim")
    text.append(f"\n  {hit.matched}", style="bold")
    for line in hit.after:
        text.append(f"\n  {line}", style="dim")
    return text


class SearchResultPanel(Vertical):
    """🔵 Intent: PRD §5.1 検索結果パネル。

    `update(result)` で再構築し、Files/Matches の Enter で `Jump` を post。
    error 時は install 手順ブロックに切替える。
    """

    DEFAULT_ID = "search-result"

    class Jump(Message):
        """🔵 PRD F2/F4: Files/Matches の Enter で post される Message。

        - `path`: root 相対 Path を絶対 Path に解決済みのもの
        - `line`: GrepHit は 1-based 行番号、FileNameHit は None
        """

        def __init__(self, path: Path, line: int | None) -> None:
            self.path = path
            self.line = line
            super().__init__()

    def __init__(self, *, root: Path, id: str = DEFAULT_ID) -> None:
        # 🔵 Intent: root は post 時に相対パスを絶対化するために保持。
        super().__init__(id=id)
        self._root = root
        # 🔵 Intent: option.id (`file:N` / `match:N`) → hit の dict。
        # update() 毎に作り直す。Enter ハンドラはここから引く。
        self._file_hits_by_idx: dict[int, FileNameHit] = {}
        self._grep_hits_by_idx: dict[int, GrepHit] = {}
        # 🔵 Intent: TASK-009 — mount 前に update() が呼ばれた場合の保留。
        # mount 直後 (`on_mount`) に保留結果を適用し、子 compose 完了後の
        # query_one が成功するようにする。
        self._pending_result: SearchResult | None = None

    def compose(self) -> ComposeResult:
        # 🔵 PRD §5.4: ヘッダ + Files セクション + Matches セクション + error ブロック。
        # error ブロックは初期 display=False。update() でトグルする。
        yield Static("", id="keyword-header")
        yield Static("", id="files-header")
        yield OptionList(id="files")
        yield Static("", id="matches-header")
        yield OptionList(id="matches")
        yield Static("", id="error-message")
        yield Static(_INSTALL_MACOS, id="install-macos")
        yield Static(_INSTALL_LINUX, id="install-linux")
        yield Static(_INSTALL_WINDOWS, id="install-windows")

    def on_mount(self) -> None:
        # 🔵 Intent: 初期描画は空セクション + error 非表示。update() 待ち。
        # mount 前に update() が呼ばれた場合は pending に積まれているので、
        # 子 compose が完了している on_mount のタイミングで適用する。
        self._set_error_visible(False)
        if self._pending_result is not None:
            pending = self._pending_result
            self._pending_result = None
            self._render_result(pending)

    # ------------------------------------------------------------------
    # Public API

    def update(self, result: SearchResult) -> None:
        """🔵 PRD §5.4: SearchResult を受け取りセクションを再構築する。

        - error あり: install 手順表示、Files/Matches を非表示。
        - error なし: Files/Matches を再描画、install ブロックを非表示。
        - mount 前 (子 compose 未完了) の場合は `_pending_result` に保留し、
          `on_mount` で確実に適用する (TASK-009 race fix)。
          `call_after_refresh` は子 compose 完了前に発火することがあるため
          `on_mount` を使う。
        """
        if not self.is_mounted:
            self._pending_result = result
            return
        self._render_result(result)

    def clear(self) -> None:
        """🔵 Intent: PRD §5.3 / Plan tui-full-reload — 検索結果パネルを
        初期表示状態 (空セクション + error 非表示 + キーワードヘッダ空) に戻す。

        Ctrl+R 全体リロードから呼ばれ、古い検索結果による誤操作を防ぐ。
        Jump メッセージは発行しない。例外は投げない (mount 前/未 compose も許容)。
        """
        # 内部 hit dict を先にクリアし、Enter ハンドラから古い hit が引かれない
        # ようにする (option_id parse 後の get で None になる経路に倒す)。
        self._file_hits_by_idx = {}
        self._grep_hits_by_idx = {}
        # mount 前 / compose 未完了でも例外を出さないため、各 query_one を
        # 個別に try で包む。冪等性 (空状態 → clear) も同じガードで守られる。
        try:
            self.query_one("#files", OptionList).clear_options()
        except Exception:
            pass
        try:
            self.query_one("#matches", OptionList).clear_options()
        except Exception:
            pass
        try:
            self.query_one("#keyword-header", Static).update("")
        except Exception:
            pass
        # 既存の display 切替ヘルパは内部で try ガード済みなのでそのまま呼ぶ。
        self._set_error_visible(False)
        self._set_results_visible(False)

    def _render_result(self, result: SearchResult) -> None:
        # 🔵 Intent: 実描画ルーチン。update() / pending 適用の双方から呼ぶ。
        keyword_header = self.query_one("#keyword-header", Static)
        keyword_header.update(f"\U0001f50d 検索: {result.query.keyword}")

        if result.error is not None:
            self._render_error(result.error)
            return

        # 🔵 通常結果: error 表示を畳んで Files/Matches を再構築。
        self._set_error_visible(False)
        self._set_results_visible(True)
        self._render_files(result)
        self._render_matches(result)

    # ------------------------------------------------------------------
    # Event handlers

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        # 🔵 PRD F2/F4: option.id を `file:N` / `match:N` でパースして
        # 対応する hit を取り出し、Jump メッセージを post する。
        option_id = event.option.id
        if option_id is None:
            return
        if option_id.startswith("file:"):
            try:
                idx = int(option_id.removeprefix("file:"))
            except ValueError:
                return
            hit = self._file_hits_by_idx.get(idx)
            if hit is None:
                return
            self.post_message(self.Jump(self._resolve_path(hit.path), None))
        elif option_id.startswith("match:"):
            try:
                idx = int(option_id.removeprefix("match:"))
            except ValueError:
                return
            ghit = self._grep_hits_by_idx.get(idx)
            if ghit is None:
                return
            self.post_message(self.Jump(self._resolve_path(ghit.path), ghit.line))

    # ------------------------------------------------------------------
    # Internal helpers

    def _resolve_path(self, rel: Path) -> Path:
        # 🔵 Intent: SearchResult が保持するパスは root 相対前提。絶対なら
        # そのまま返し、相対なら root と結合する。
        if rel.is_absolute():
            return rel
        return self._root / rel

    def _render_files(self, result: SearchResult) -> None:
        # 🔵 PRD §5.4: Files セクションのヘッダ更新 + OptionList 再構築。
        header = self.query_one("#files-header", Static)
        header.update(
            _format_files_header(len(result.file_name_hits), result.file_name_truncated)
        )
        files_list = self.query_one("#files", OptionList)
        files_list.clear_options()
        self._file_hits_by_idx = {}
        for idx, hit in enumerate(result.file_name_hits):
            self._file_hits_by_idx[idx] = hit
            files_list.add_option(Option(_format_file_hit_label(hit), id=f"file:{idx}"))

    def _render_matches(self, result: SearchResult) -> None:
        # 🔵 PRD §5.4: Matches セクションのヘッダ更新 + OptionList 再構築。
        header = self.query_one("#matches-header", Static)
        header.update(
            _format_matches_header(len(result.grep_hits), result.grep_truncated)
        )
        matches_list = self.query_one("#matches", OptionList)
        matches_list.clear_options()
        self._grep_hits_by_idx = {}
        for idx, hit in enumerate(result.grep_hits):
            self._grep_hits_by_idx[idx] = hit
            matches_list.add_option(
                Option(_format_grep_hit_label(hit), id=f"match:{idx}")
            )

    def _render_error(self, error: str) -> None:
        # 🔵 PRD §5.4: error 時は Files/Matches を非表示、install 手順を表示。
        self._set_results_visible(False)
        self._set_error_visible(True)
        # OptionList をクリアして古い hit 由来 Jump が起きないようにする。
        self.query_one("#files", OptionList).clear_options()
        self.query_one("#matches", OptionList).clear_options()
        self._file_hits_by_idx = {}
        self._grep_hits_by_idx = {}
        # error_static の文言は固定文言 (PRD §5.4) に揃える。
        # 引数 error の生メッセージは表示しないことで、UI 文言の一貫性を保つ。
        del error
        self.query_one("#error-message", Static).update("❌ ripgrep が見つかりません")

    def _set_error_visible(self, visible: bool) -> None:
        # 🔵 Intent: error ブロック (Static 4 個) の display を一括切替。
        for wid in (
            "#error-message",
            "#install-macos",
            "#install-linux",
            "#install-windows",
        ):
            try:
                w = self.query_one(wid, Static)
            except Exception:
                continue
            w.display = visible

    def _set_results_visible(self, visible: bool) -> None:
        # 🔵 Intent: Files/Matches セクション (Static + OptionList) の
        # display を一括切替。error 時に畳むのに使う。
        for wid in ("#files-header", "#matches-header"):
            try:
                self.query_one(wid, Static).display = visible
            except Exception:
                pass
        for wid in ("#files", "#matches"):
            try:
                self.query_one(wid, OptionList).display = visible
            except Exception:
                pass
