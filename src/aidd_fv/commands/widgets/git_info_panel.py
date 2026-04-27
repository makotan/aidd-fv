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
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from aidd_fv.services.git_info import (
    STATUS_CODE_COLOR,
    WORKTREE_ICON_LINKED,
    WORKTREE_ICON_MAIN,
    ChangedFile,
    GitInfoService,
    NotAGitRepoError,
    get_worktree_kind,
    list_changed_files,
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

    def compose(self) -> ComposeResult:
        # 🔵 PRD §5.3.3: ヘッダ Static + OptionList の 2 段構成。
        yield Static("", id="git-header")
        yield _HScrollOptionList(id="git-list")

    def on_mount(self) -> None:
        # 🔵 Intent: マウント直後に初回 status を表示する (既存挙動維持)。
        self.refresh_status()

    def refresh_status(self) -> None:
        """🔵 NFR-06: 外部 API。ヘッダと OptionList を最新状態に更新する。"""
        header = self.query_one("#git-header", Static)
        option_list = self.query_one("#git-list", OptionList)

        # 🔵 非 git: branch 取得時に NotAGitRepoError → ヘッダのみ dim 表示。
        try:
            branch = self._git.get_branch(self._cwd)
        except NotAGitRepoError:
            header.update(Text("(not a git repo)", style="dim"))
            option_list.clear_options()
            option_list.display = False
            return

        # 🔵 git: worktree アイコン + branch をヘッダに反映。
        kind = get_worktree_kind(self._cwd)
        icon = WORKTREE_ICON_LINKED if kind == "linked" else WORKTREE_ICON_MAIN
        header_text = Text(f"{icon} {branch}", style="bold")
        header.update(header_text)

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
