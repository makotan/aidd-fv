"""DiffView Widget skeleton (Task 006).

🔵 Intent: PRD §FR-06 / §FR-07 / §FR-10 / §5.3 — `Static` を継承した DiffView。
`mode` (side_by_side/inline) と `scope` (unstaged/staged/head) を reactive で
保持し、`show_diff(path)` / `refresh_diff()` で git → parse_diff_to_pairs →
DiffRenderer → update() の配線を行う。フォールバック表示 (非 git / 空 / バイナリ)
を含む。

実装メモ:
- watch_scope: hunks キャッシュを invalidate して再 fetch (再 git 起動)。
- watch_mode: キャッシュを保持したまま render のみ呼び直す (PRD NFR-P3)。
- Task 009 までは DiffStyles を空 Style で埋めた placeholder を使う。
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar, Literal

from rich.console import Group, RenderableType
from rich.style import Style
from rich.text import Text
from textual import events
from textual.binding import Binding
from textual.reactive import reactive
from textual.widgets import Static

from aidd_fv.commands.widgets.diff_renderer import DiffRenderer, DiffStyles
from aidd_fv.services.diff_parser import DiffHunk, parse_diff_to_pairs
from aidd_fv.services.git_info import (
    DiffScope,
    GitInfoService,
    NotAGitRepoError,
)

# 🔵 Intent: PRD §FR-08 — DiffView のレンダリングモード。
DiffMode = Literal["side_by_side", "inline"]

# 🔵 Intent: width フォールバック値。size.width が 0 (Test 環境 / 未マウント) の
# とき side_by_side が 0 列で破綻しないようにする。
_DEFAULT_RENDER_WIDTH: int = 120

# 🔵 Intent: バイナリ判定用マーカー。git diff のバイナリ出力にこの prefix が必ず
# 含まれる ("Binary files a/x and b/y differ")。
_BINARY_MARKER: str = "Binary files "

# 🔵 Intent: フォールバック表示文字列 (PRD §FR-10)。
_MSG_NOT_A_GIT_REPO: str = "Not a git repository"
_MSG_NO_CHANGES: str = "No changes"
_MSG_BINARY_FILE: str = "Binary file"

# 🔵 Intent: PRD §FR-09 — ヘッダのモード/スコープ表示用ラベルマップ。
_MODE_LABELS: dict[DiffMode, str] = {
    "side_by_side": "Side-by-side",
    "inline": "Inline",
}
_SCOPE_LABELS: dict[DiffScope, str] = {
    "unstaged": "Unstaged",
    "staged": "Staged",
    "head": "HEAD",
}

# 🔵 Intent: Task 009 — DiffStyles のフィールド名と DiffView の component class
# 名の対応表。`_build_styles` で 1 ループで DiffStyles を組み立てるのに使う。
_STYLE_FIELD_TO_COMPONENT: dict[str, str] = {
    "added_bg": "diff-view--added-bg",
    "removed_bg": "diff-view--removed-bg",
    "word_added": "diff-view--word-added",
    "word_removed": "diff-view--word-removed",
    "gutter": "diff-view--gutter",
    "lineno": "diff-view--lineno",
    "header": "diff-view--header",
}


def _build_default_styles() -> DiffStyles:
    """🟡 Intent: マウント前の暫定スタイル (Style.null() 7 件)。

    `__init__` 時点では Widget が未マウントで `get_component_rich_style` が
    意味のある Style を返さないため、`on_mount` で `_build_styles()` に
    置換するまでの placeholder として利用する。
    """
    empty = Style.null()
    return DiffStyles(
        added_bg=empty,
        removed_bg=empty,
        word_added=empty,
        word_removed=empty,
        gutter=empty,
        lineno=empty,
        header=empty,
    )


class DiffView(Static):
    """🔵 Intent: VSCode 風 diff view を担う Static 派生 Widget。

    - `mode` reactive で side_by_side / inline を切替 (FR-08)
    - `scope` reactive で unstaged / staged / head を切替 (FR-08)
    - `show_diff(path)` で表示対象パスを設定
    - `refresh_diff()` で git → parse → render の配線を実行
    """

    # 🔵 Intent: PRD §FR-12 / §5.3 / §5.4 — VS Code Dark+ 風の配色を採用。
    # `$text-muted` / `$accent` は Textual テーマ変数で、テーマ切替に追従する。
    DEFAULT_CSS = """
    DiffView {
        height: auto;
        width: 1fr;
    }
    DiffView > .diff-view--added-bg { background: #16331a; }
    DiffView > .diff-view--removed-bg { background: #3a1a1f; }
    DiffView > .diff-view--word-added { background: #1f6e2c; color: white; }
    DiffView > .diff-view--word-removed { background: #7a2e36; color: white; }
    DiffView > .diff-view--gutter { color: $text-muted; }
    DiffView > .diff-view--lineno { color: $text-muted; }
    DiffView > .diff-view--header { color: $accent; text-style: bold; }
    """

    # 🔵 Intent: PRD §FR-12 — DiffView 内で行 / ガター / 行内強調などに使う
    # 7 種の Style を CSS 経由で定義するための component class 名。
    COMPONENT_CLASSES: ClassVar[set[str]] = {
        "diff-view--added-bg",
        "diff-view--removed-bg",
        "diff-view--word-added",
        "diff-view--word-removed",
        "diff-view--gutter",
        "diff-view--lineno",
        "diff-view--header",
    }

    # 🔵 Intent: PRD §FR-09 — width がこの値未満なら強制 inline render する。
    # mode reactive 自体は変更しないため、ユーザーがリサイズで広げると
    # 自動的に side_by_side に戻る挙動が成立する。
    NARROW_THRESHOLD: ClassVar[int] = 100

    # 🔵 Intent: PRD §FR-06 / §FR-07 — DiffView focus 時のみ反応する Widget
    # スコープのキーバインド。`s` でモードトグル、`i` で inline 固定、`1`/`2`/`3`
    # で scope 切替。show=False で Footer に表示しない (画面を専有しない)。
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("s", "toggle_mode", "side/inline", show=False),
        Binding("i", "set_inline", "inline", show=False),
        Binding("1", "set_scope('unstaged')", "unstaged", show=False),
        Binding("2", "set_scope('staged')", "staged", show=False),
        Binding("3", "set_scope('head')", "head", show=False),
    ]

    mode: reactive[DiffMode] = reactive[DiffMode]("side_by_side")
    scope: reactive[DiffScope] = reactive[DiffScope]("head")

    can_focus: ClassVar[bool] = True

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        renderer: DiffRenderer | None = None,
        id: str | None = None,
    ) -> None:
        """🔵 Intent: GitInfoService と cwd を DI で受け取り、renderer は省略
        可能 (デフォルトは placeholder スタイルの DiffRenderer)。"""
        super().__init__(id=id)
        self._git = git
        self._cwd = cwd
        # 🟡 Intent: ヘッダ装飾用に DiffView 側で DiffStyles を保持する。
        # renderer が test ダブル等で _styles を持たない場合でも独立して動く。
        self._styles: DiffStyles = _build_default_styles()
        self._renderer: DiffRenderer = (
            renderer if renderer is not None else DiffRenderer(self._styles)
        )
        # 🔵 Intent: 表示対象パス。show_diff で更新、未設定なら refresh_diff は no-op。
        self._path: Path | None = None
        # 🔵 Intent: 直近 fetch した hunks のキャッシュ。mode 切替時の再 git 起動を
        # 回避するため (PRD NFR-P3)。scope 切替時に None に invalidate する。
        self._hunks_cache: list[DiffHunk] | None = None
        # 🔵 Intent: キャッシュが保持された scope。scope reactive と一致するときのみ
        # キャッシュ利用可。
        self._last_scope: DiffScope | None = None
        # 🔵 Intent: テスト容易化。最後に update() に渡した renderable を保持。
        self._last_renderable: RenderableType | str | None = None
        # 🔵 Intent: Textual の reactive はデスクリプタが初回アクセス時に
        # 遅延初期化され、その際 watch_* を 1 度発火させる。show_diff 後の
        # 最初の self.scope / self.mode 読出で予期せぬ再帰 refresh_diff が走る
        # のを防ぐため、_path is None の段階でダミーアクセスして初期化を済ませる。
        _ = self.scope
        _ = self.mode

    # 🔵 Intent: PRD §FR-12 — マウント完了後に CSS 由来の component style を
    # 取得して `_styles` / `_renderer` を再構築する。`get_component_rich_style`
    # は Widget マウント前は意味のある Style を返さないため、ここで実行する。
    def on_mount(self) -> None:
        self._styles = self._build_styles()
        self._renderer = DiffRenderer(self._styles)
        # 既に show_diff 済みであれば、新しい renderer で再描画する。
        if self._path is not None:
            # キャッシュが scope 一致する限り git 再呼出は走らない。
            self.refresh_diff()

    # 🔵 Intent: COMPONENT_CLASSES から `get_component_rich_style` で Style を
    # 取得し DiffStyles を組み立てる。default は `Style.null()` を返すため、
    # CSS 未定義 / theme 切替直後でも null fallback で安全に動く。
    # 🟡 Intent: partial=True で「component class が CSS で明示した属性」だけを
    # 取り出す。on_mount タイミングでは親 widget の `color` が未解決のため、
    # partial=False だと `background` のみ指定したクラスに対して foreground を
    # bgcolor と同値で埋めてしまい文字が消える事象があった。partial 取得なら
    # foreground は実描画時に親から継承され、文字が見えなくなる事故を防げる。
    def _build_styles(self) -> DiffStyles:
        kwargs: dict[str, Style] = {}
        for field, component in _STYLE_FIELD_TO_COMPONENT.items():
            kwargs[field] = self.get_component_rich_style(
                component, partial=True, default=Style.null()
            )
        return DiffStyles(**kwargs)

    # 🔵 Intent: PRD FR-07 — 外部から作業ディレクトリを差し替える公開 API。
    # キャッシュは無効化するが、`refresh_diff` は呼び出さない (呼び側責務)。
    def set_cwd(self, new_path: Path) -> None:
        self._cwd = new_path
        self._hunks_cache = None
        self._last_scope = None

    # 🔵 Intent: PRD FR-05 — 表示状態を空に戻す公開 API。`FileViewPane.clear`
    # から呼ばれる。再表示は呼び側が `show_diff` で行う。
    def clear(self) -> None:
        self._path = None
        self._hunks_cache = None
        self._last_scope = None
        self._update("")

    # 🔵 Intent: 表示対象パスを設定し refresh_diff を呼ぶ。Task 010 の
    # FileViewPane.show_diff と同じ役割。
    def show_diff(self, path: Path) -> None:
        self._path = path
        # path 変更時は scope 不一致扱いでキャッシュを無効化。
        self._hunks_cache = None
        self._last_scope = None
        self.refresh_diff()

    # 🔵 Intent: 現在の _path / scope / mode に基づき diff を取得 → パース →
    # レンダして update() を呼ぶ。フォールバック表示も担う。
    def refresh_diff(self) -> None:
        if self._path is None:
            return

        hunks = self._fetch_hunks_or_fallback()
        if hunks is None:
            # _fetch_hunks_or_fallback 内で update() 済み。
            return

        width = self.size.width or _DEFAULT_RENDER_WIDTH
        renderable = self._render_renderable(hunks, width)
        self._update(renderable)

    # 🟡 Intent: scope に基づき git → parse まで実行する。フォールバック表示が
    # 発生した場合は内部で update() を呼び None を返す。
    def _fetch_hunks_or_fallback(self) -> list[DiffHunk] | None:
        # キャッシュが現在の scope と一致すれば再利用。
        if self._hunks_cache is not None and self._last_scope == self.scope:
            return self._hunks_cache

        assert self._path is not None  # noqa: S101 — 呼び出し側で None チェック済み
        try:
            diff_text = self._git.get_diff(self._cwd, self._path, scope=self.scope)
        except NotAGitRepoError:
            self._hunks_cache = None
            self._last_scope = None
            self._update(_MSG_NOT_A_GIT_REPO)
            return None

        # バイナリ判定はパース前に行う (parse は context/+/- 行のみを見るので
        # バイナリヘッダのみだと空 hunks になり "No changes" と区別不能)。
        if _BINARY_MARKER in diff_text:
            self._hunks_cache = None
            self._last_scope = None
            self._update(_MSG_BINARY_FILE)
            return None

        hunks = parse_diff_to_pairs(diff_text)
        if not hunks and diff_text == "":
            self._hunks_cache = None
            self._last_scope = None
            self._update(_MSG_NO_CHANGES)
            return None

        self._hunks_cache = hunks
        self._last_scope = self.scope
        return hunks

    # 🔵 Intent: width に応じた effective mode を返す。
    # `width < NARROW_THRESHOLD` のとき強制 inline、そうでなければ self.mode。
    # 注意: mode reactive 自体は変更しない (PRD §FR-09)。
    def _effective_mode(self, width: int) -> DiffMode:
        if width < self.NARROW_THRESHOLD:
            return "inline"
        return self.mode

    # 🔵 Intent: ヘッダ行の Text を組み立てる。
    # フォーマット: `[<ModeLabel>[*]] [<ScopeLabel>] <path>`
    # `forced=True` のときだけ mode label に `*` を付ける (元 mode が
    # side_by_side だが effective が inline に落とされた状態を表す)。
    # path は cwd 配下なら相対 path、そうでなければ絶対 path をそのまま表示。
    def _build_header(self, effective: DiffMode, forced: bool) -> Text:
        # forced=True のときは「ユーザーが要求した self.mode のラベル + `*`」を
        # 出す (effective は inline でも表示は元 mode のまま)。forced=False は
        # effective をそのまま表示。
        if forced:
            mode_label = f"{_MODE_LABELS[self.mode]}*"
        else:
            mode_label = _MODE_LABELS[effective]
        scope_label = _SCOPE_LABELS[self.scope]
        path = self._path
        if path is None:
            path_str = ""
        else:
            try:
                rel = path.relative_to(self._cwd)
                path_str = str(rel)
            except ValueError:
                path_str = str(path)
        text = Text(f"[{mode_label}] [{scope_label}] {path_str}")
        text.stylize(self._styles.header)
        return text

    # 🔵 Intent: ヘッダ + body を Group として返す。effective mode に応じて
    # renderer.render_inline / render_side_by_side を呼び分ける。
    # `forced` は元 mode が side_by_side だったが narrow により inline に
    # 落とされたケースで True。
    def _render_renderable(self, hunks: list[DiffHunk], width: int) -> RenderableType:
        effective = self._effective_mode(width)
        forced = effective == "inline" and self.mode == "side_by_side"
        header = self._build_header(effective, forced)
        if effective == "inline":
            body = self._renderer.render_inline(hunks)
        else:
            body = self._renderer.render_side_by_side(hunks, width)
        return Group(header, body)

    # 🔵 Intent: PRD §FR-09 — Resize 時に effective mode を再評価するため
    # refresh_diff を呼び直す。`_path` 未設定なら refresh_diff が早期 return。
    def on_resize(self, event: events.Resize) -> None:
        del event  # 🟢 Intent: size は self.size.width 経由で取得するため未使用。
        self.refresh_diff()

    # 🟢 Intent: Static.update に渡す前に最後の renderable を記録する。テストで
    # _last_renderable を assert することで Pilot を使わずに検証できる。
    def _update(self, renderable: RenderableType | str) -> None:
        self._last_renderable = renderable
        self.update(renderable)

    # 🔵 Intent: scope reactive 変更時はキャッシュを無効化して再 fetch。
    def watch_scope(self, _old: DiffScope, _new: DiffScope) -> None:
        # __init__ 内の reactive 初期代入で発火するが、_path is None ならガード。
        if self._path is None:
            return
        self._hunks_cache = None
        self._last_scope = None
        self.refresh_diff()

    # 🔵 Intent: mode reactive 変更時はキャッシュを使って再 render のみ。
    def watch_mode(self, _old: DiffMode, _new: DiffMode) -> None:
        if self._path is None:
            return
        self.refresh_diff()

    # 🔵 Intent: PRD §FR-06 — `s` キーで side_by_side ⇄ inline をトグル。
    # mode 代入で watch_mode が走り refresh_diff (キャッシュ利用 render) される。
    def action_toggle_mode(self) -> None:
        self.mode = "inline" if self.mode == "side_by_side" else "side_by_side"

    # 🔵 Intent: PRD §FR-06 — `i` キーで inline を固定。既に inline の場合
    # reactive は同値代入 → watcher 非発火だが、no-op として無害。
    def action_set_inline(self) -> None:
        self.mode = "inline"

    # 🟡 Intent: PRD §FR-07 — `1`/`2`/`3` キーで scope を切替。Binding の
    # 引数は str で渡るため、Literal 範囲外をガードして不正値は無視する
    # (raise しない / scope を変更しない)。
    def action_set_scope(self, scope: str) -> None:
        if scope not in ("unstaged", "staged", "head"):
            return
        # 🔴 Intent: Literal[unstaged|staged|head] に narrowing するため
        # 直前のガードに依存する。型チェッカ向けに cast 相当の代入。
        self.scope = scope  # type: ignore[assignment]
