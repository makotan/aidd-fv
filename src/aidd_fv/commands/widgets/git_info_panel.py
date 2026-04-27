"""GitInfoPanel: Right-top widget showing worktree-aware branch header and a
list of changed files (TASK-004 / git-panel-enhance).

🔵 Intent: 旧 `Static` 単体実装を `Vertical(Static, OptionList)` 構成に差し替え、
worktree アイコン併記ヘッダ + 更新ファイル一覧 + クリック連動 Message 発火を
実装する (FR-01, FR-02, FR-04, FR-06, FR-09, FR-10)。
外部 API `refresh_status()` は維持する (NFR-06)。
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from rich.segment import Segment
from rich.style import Style as RichStyle
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.geometry import Size
from textual.message import Message
from textual.strip import Strip
from textual.style import Style
from textual.visual import Padding as VisualPadding
from textual.widgets import OptionList, Select, Static
from textual.widgets.option_list import Option

from aidd_fv.services.git_info import (
    STATUS_CODE_COLOR,
    WORKTREE_ICON_LINKED,
    WORKTREE_ICON_MAIN,
    ChangedFile,
    GitInfoService,
    NotAGitRepoError,
    Worktree,
    get_worktree_kind,  # noqa: F401  # tests monkeypatch via this module
    list_changed_files,
    list_worktrees,
)


def format_changed_file_label(cf: ChangedFile) -> Text:
    # 🔵 PRD §5.3 — OptionList Option 用の Rich Text を構築する純粋関数。
    # ルート直下は 1 行 / それ以外は 2 行で組み立て、ステータス記号には
    # STATUS_CODE_COLOR の色 + bold を適用する。
    basename = PurePosixPath(cf.rel_path).name
    parent = PurePosixPath(cf.rel_path).parent
    color, bold = STATUS_CODE_COLOR[cf.code]
    symbol_style = RichStyle(color=color, bold=bold)
    if parent == PurePosixPath("."):
        text = Text.assemble((cf.symbol, symbol_style), " ", basename)
    else:
        text = Text.assemble(
            (cf.symbol, symbol_style),
            " ",
            basename,
            "\n   ",
            (parent.as_posix(), "dim"),
        )
    text.no_wrap = True
    text.overflow = "ellipsis"
    return text


def _format_worktree_label(wt: Worktree) -> str:
    # 🔵 PRD FR-01 / §5.4.1 — worktree の Select ラベル整形ルール:
    #   - is_main=True               → "🌿 <branch>"
    #   - linked & not detached      → "🌴 <branch>"
    #   - detached HEAD              → "🌴 (detached: <sha7>)"
    icon = WORKTREE_ICON_MAIN if wt.is_main else WORKTREE_ICON_LINKED
    if wt.is_detached:
        sha7 = wt.head[:7] if wt.head else ""
        return f"{icon} (detached: {sha7})"
    return f"{icon} {wt.branch}"


class _HScrollOptionList(OptionList):
    """🟡 Intent: 横スクロール対応 OptionList。

    既定の `OptionList` は仮想幅を可視幅に丸めるため横スクロールバーが出ない。
    本サブクラスは各 option の最適幅から最大値を算出し、可視幅より大きい場合は
    `virtual_size.width` を拡張し、strip も同幅で描画することで横スクロールを
    成立させる (textual 内部 API 依存)。
    """

    def _update_lines(self) -> None:
        # 🟡 親実装 (`OptionList._update_lines`) を再現しつつ、virtual_size.width
        # を「options の最大最適幅 (=横スクロール時のコンテンツ幅)」に拡張する。
        # super() を呼ぶと super 側で width=container を毎回上書きし、こちらが
        # 上書き返すという描画ループになるため、親は呼ばずに展開する。
        if not self.scrollable_content_region:
            return

        line_cache = self._line_cache
        lines = line_cache.lines
        next_index = lines[-1][0] + 1 if lines else 0
        get_visual = self._get_visual
        gutter = self._get_left_gutter_width()
        container_width = self.scrollable_content_region.width
        inner_width = container_width - gutter
        padding = self.get_component_styles("option-list--option").padding

        if next_index < len(self.options):
            for index, option in enumerate(self.options[next_index:], next_index):
                line_cache.index_to_line[index] = len(line_cache.lines)
                line_count = (
                    get_visual(option).get_height(
                        self.styles, inner_width - padding.width
                    )
                    + option._divider
                )
                line_cache.heights[index] = line_count
                line_cache.lines.extend(
                    [(index, line_no) for line_no in range(0, line_count)]
                )

        # 🟡 横スクロール用 virtual_size.width 計算: 最大コンテンツ幅 vs 可視幅。
        if self.options:
            content_w = max(
                self._get_visual_from_index(i).get_optimal_width(
                    self.styles, container_width
                )
                for i in range(len(self.options))
            )
            virtual_width = max(inner_width, content_w + padding.width)
        else:
            virtual_width = inner_width

        last_divider = self.options and self.options[-1]._divider
        virtual_size = Size(virtual_width, len(lines) - (1 if last_divider else 0))
        if virtual_size != self.virtual_size:
            self._option_render_cache.clear()
            self.virtual_size = virtual_size
            self._scroll_update(virtual_size)

    def _get_option_render(self, option: Option, style: Style) -> list[Strip]:
        padding = self.get_component_styles("option-list--option").padding
        render_width = max(
            self.virtual_size.width, self.scrollable_content_region.width
        )
        width = render_width - self._get_left_gutter_width()
        cache_key = (option, style, padding, width)
        cache = self._option_render_cache
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
        visual = self._get_visual(option)
        if padding:
            visual = VisualPadding(visual, padding)
        strips = visual.to_strips(self, visual, width, None, style)
        meta = {"option": self._option_to_index[option]}
        strips = [
            strip.extend_cell_length(width, style.rich_style).apply_meta(meta)
            for strip in strips
        ]
        if option._divider:
            sep_style = self.get_visual_style("option-list--separator")
            rule_segments = [Segment("─" * width, sep_style.rich_style)]
            strips.append(Strip(rule_segments, width))
        cache[cache_key] = strips
        return strips

    def render_line(self, y: int) -> Strip:
        # 🔵 横スクロール対応: 親実装が返す strip は virtual_size.width 相当の
        # 全幅 strip。フレームワーク側 (`_styles_cache.render_widget`) は
        # `adjust_cell_length(content_width)` で先頭から content_width だけ
        # を残してしまうため、scroll_offset.x を反映するには render_line で
        # 事前に scroll_x 分だけ左から削っておく必要がある。
        strip = super().render_line(y)
        scroll_x = int(self.scroll_offset.x)
        if scroll_x > 0:
            strip = strip.crop(scroll_x)
        return strip


class GitInfoPanel(Vertical):
    """🔵 Intent: branch + worktree icon と更新ファイル一覧を縦並びで表示する。

    非 git ディレクトリではヘッダのみ `(not a git repo)` を dim 表示し、
    OptionList は非表示にする (PRD §5.4.2)。
    """

    class FileChosen(Message):
        """🔵 FR-06: OptionList の行が選択された (Enter / クリック) ことを
        親 (TuiApp) に伝える Message。"""

        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    class WorktreeChanged(Message):
        """🔵 FR-03: ヘッダ Select で worktree が切り替えられたことを親
        (TuiApp) に伝える Message。

        - `new_path`: 新しく選ばれた worktree のパス
        - `old_path`: 変更前の worktree のパス (= 変更時点の `panel._cwd`)

        受信側 (TuiApp) は dirty チェック → 確認ダイアログ → 採用/ロールバック
        を判断する。ロールバック時は呼び出し元で `select.prevent(Select.Changed)`
        ブロック内で `select.value` を戻すことで本 Message の二重発火を防ぐ。
        """

        def __init__(self, new_path: Path, old_path: Path) -> None:
            super().__init__()
            self.new_path = new_path
            self.old_path = old_path

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: GitInfoService を DI 受領し、テスト時に差し替え可能にする。
        super().__init__(id=id)
        self._git = git
        self._cwd = cwd

    def set_cwd(self, new_path: Path) -> None:
        # 🔵 Intent: PRD FR-07 — 外部から作業ディレクトリを差し替える公開 API。
        # `refresh_status()` は呼び出さない (呼び側 = TuiApp の責務)。
        # 単体テストの責務分離を意識した設計。
        self._cwd = new_path

    def compose(self) -> ComposeResult:
        # 🔵 PRD FR-01: ヘッダは worktree 一覧 Select。非 git 用フォールバックの
        # Static も同時に mount し、refresh_status() で display を出し分ける。
        yield Static("", id="git-header-static")
        yield Select[str]([], id="git-header-select", prompt="", allow_blank=True)
        yield _HScrollOptionList(id="git-list")

    def on_mount(self) -> None:
        # 🔵 Intent: マウント直後に初回 status を表示する (既存挙動維持)。
        self.refresh_status()

    def refresh_status(self) -> None:
        """🔵 NFR-06 / PRD FR-01: 外部 API。
        Select の選択肢と display、Static のフォールバック表示、
        OptionList の更新ファイル一覧をすべて最新状態に更新する。
        """
        static = self.query_one("#git-header-static", Static)
        select = self.query_one("#git-header-select", Select)
        option_list = self.query_one("#git-list", OptionList)

        # 🔵 非 git: branch 取得時に NotAGitRepoError → Static のみ表示し
        # Select / OptionList を非表示にする。
        try:
            self._git.get_branch(self._cwd)
        except NotAGitRepoError:
            static.update(Text("(not a git repo)", style="dim"))
            static.display = True
            select.display = False
            option_list.clear_options()
            option_list.display = False
            return

        # 🔵 git: Static は非表示、Select に worktree 一覧を流し込む。
        static.display = False
        worktrees = list_worktrees(self._cwd)
        options = [(_format_worktree_label(wt), str(wt.path)) for wt in worktrees]
        select.set_options(options)
        # 🔵 現在の cwd を Select.value の初期値に設定 (FR-01)。
        # 🟡 worktree 一覧に現在 cwd が含まれない場合 (例: cwd が worktree
        # 配下のサブディレクトリ) は値設定をスキップし allow_blank に任せる。
        current_value = str(self._cwd.resolve())
        if any(value == current_value for _label, value in options):
            select.value = current_value
        select.display = True

        # 🔵 PRD §5.3.2: 更新ファイル一覧を OptionList に詰め直す。
        # 🟡 長パスを折り返さず横スクロールで見せるため Text(no_wrap=True) を使う。
        option_list.clear_options()
        files = list_changed_files(self._cwd, self._cwd)
        for cf in files:
            prompt = format_changed_file_label(cf)
            option_list.add_option(Option(prompt, id=str(cf.abs_path)))
        option_list.display = True

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        # 🔵 FR-06: option.id に埋めた abs_path を Path に戻して Message を post。
        option_id = event.option.id
        if option_id is None:
            return
        self.post_message(self.FileChosen(Path(option_id)))

    def on_select_changed(self, event: Select.Changed) -> None:
        # 🔵 FR-03: ヘッダ Select の変更のみ反応する。
        # - `event.select.id == "git-header-select"` で OptionList 等の他
        #   Select.Changed と分離する (現状他に Select は無いが防御的に判定)。
        # - `event.value is Select.BLANK` (allow_blank=True プレースホルダ) を弾く。
        # - 現在 `_cwd` と同じ値ならノイズなので post しない。
        # - `select.prevent(Select.Changed)` ブロック内では Textual が Changed
        #   自体を抑制するため、本ハンドラには到達しない (=呼び出し側で安全に
        #   ロールバック可能)。
        if event.select.id != "git-header-select":
            return
        if event.value is Select.BLANK:
            return
        new_value = str(event.value)
        if new_value == str(self._cwd):
            return
        self.post_message(
            self.WorktreeChanged(
                new_path=Path(new_value),
                old_path=self._cwd,
            )
        )
