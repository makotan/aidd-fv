"""Word-level diff renderer primitives (Task 003) and DiffRenderer (Task 004).

🔵 Intent: PRD §FR-05 / §5.3 に基づき modified ペアの旧/新文字列に対して
word-level の差分 span を返す純粋関数 ``compute_word_diff`` と、
``DiffHunk`` のリストを inline 形式でレンダする ``DiffRenderer`` を提供する。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from rich.console import Group, RenderableType
from rich.style import Style
from rich.text import Text

from aidd_fv.commands.widgets.diff_renderer_sbs import build_side_by_side_group
from aidd_fv.services.diff_parser import DiffHunk, DiffLine, DiffPair

# 🔵 Intent: PRD §8 リスク対策 — 閾値を超える長文では word-diff を諦め、
# equal 1 span のみを返して短絡する (パフォーマンス保護)。
WORD_DIFF_MAX_LEN: int = 500

# 🟡 Intent: word トークン化用の正規表現。単語 (\w+) / 連続空白 (\s+) /
# 単一非単語非空白文字 ([^\w\s]) のいずれかにマッチさせ、findall で連結すると
# 元文字列を完全復元できる。
_TOKEN_RE: re.Pattern[str] = re.compile(r"\w+|\s+|[^\w\s]")

# 🔵 Intent: WordSpan.kind の Literal 型。old_spans は {"equal","removed"}、
# new_spans は {"equal","added"} のみ取り得る。
SpanKind = Literal["equal", "added", "removed"]


@dataclass(frozen=True)
class WordSpan:
    """🔵 Intent: 文字オフセット範囲と差分種別を保持する不変データ。

    - ``start``: 元文字列内の文字オフセット (0-origin)
    - ``end``: 排他的な終端オフセット (``start < end`` 不変条件)
    - ``kind``: 差分種別。``equal`` は両側共通、``removed`` は old のみ、
      ``added`` は new のみに現れる。
    """

    start: int  # 🔵 文字オフセット (text 内、包含)
    end: int  # 🔵 排他的終端オフセット
    kind: SpanKind  # 🔵 差分種別 Literal


def compute_word_diff(old: str, new: str) -> tuple[list[WordSpan], list[WordSpan]]:
    """🔵 Intent: word-level の差分 span を ``(old_spans, new_spans)`` で返す。

    - ``old_spans`` の kind は ``equal`` / ``removed`` のみ。
    - ``new_spans`` の kind は ``equal`` / ``added`` のみ。
    - 隣接する同 kind の span は 1 つに merge する。空 span は出さない。
    - ``WORD_DIFF_MAX_LEN`` を超える長文 (どちらか一方でも) では計算をスキップし、
      equal 1 span のみを返す (パフォーマンス保護)。
    - 両方空文字列の場合は ``([], [])`` を返す。
    """
    # 🟡 短絡: 閾値超は equal 1 span (空文字列でない側のみ) を返す
    if len(old) > WORD_DIFF_MAX_LEN or len(new) > WORD_DIFF_MAX_LEN:
        old_spans: list[WordSpan] = [WordSpan(0, len(old), "equal")] if old else []
        new_spans: list[WordSpan] = [WordSpan(0, len(new), "equal")] if new else []
        return old_spans, new_spans

    # 🟡 片側が空 / 両方空のエッジケースを早期処理
    if not old and not new:
        return [], []
    if not old:
        return [], [WordSpan(0, len(new), "added")]
    if not new:
        return [WordSpan(0, len(old), "removed")], []

    old_tokens = _TOKEN_RE.findall(old)
    new_tokens = _TOKEN_RE.findall(new)

    # 🟡 各 token の文字長を累積し、token index → 文字 offset を引けるようにする
    old_offsets = _accumulate_offsets(old_tokens)
    new_offsets = _accumulate_offsets(new_tokens)

    raw_old: list[WordSpan] = []
    raw_new: list[WordSpan] = []

    matcher = SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        old_start = old_offsets[i1]
        old_end = old_offsets[i2]
        new_start = new_offsets[j1]
        new_end = new_offsets[j2]
        if tag == "equal":
            if old_start < old_end:
                raw_old.append(WordSpan(old_start, old_end, "equal"))
            if new_start < new_end:
                raw_new.append(WordSpan(new_start, new_end, "equal"))
        elif tag == "replace":
            if old_start < old_end:
                raw_old.append(WordSpan(old_start, old_end, "removed"))
            if new_start < new_end:
                raw_new.append(WordSpan(new_start, new_end, "added"))
        elif tag == "delete":
            if old_start < old_end:
                raw_old.append(WordSpan(old_start, old_end, "removed"))
        elif tag == "insert":
            if new_start < new_end:
                raw_new.append(WordSpan(new_start, new_end, "added"))

    return _merge_adjacent(raw_old), _merge_adjacent(raw_new)


def _accumulate_offsets(tokens: list[str]) -> list[int]:
    """🟢 Intent: token index i に対応する文字 offset を返すリストを構築する。

    戻り値の長さは ``len(tokens) + 1``。``offsets[i]`` は ``tokens[:i]`` を
    結合した文字数。``offsets[-1]`` は全 token を結合した総文字数に等しい。
    """
    offsets: list[int] = [0]
    cur = 0
    for tok in tokens:
        cur += len(tok)
        offsets.append(cur)
    return offsets


def _merge_adjacent(spans: list[WordSpan]) -> list[WordSpan]:
    """🟢 Intent: 隣接する同 kind の WordSpan を 1 つにマージする。

    SequenceMatcher の opcode 自体は隣接する同タグを返さないが、token 単位の
    分割によって ``[equal "a", equal " "]`` のような連続が生じうるため、最後に
    平坦化する。
    """
    merged: list[WordSpan] = []
    for span in spans:
        if merged and merged[-1].kind == span.kind and merged[-1].end == span.start:
            prev = merged[-1]
            merged[-1] = WordSpan(prev.start, span.end, prev.kind)
        else:
            merged.append(span)
    return merged


@dataclass(frozen=True)
class DiffStyles:
    """🔵 Intent: PRD §FR-03 / §5.3 / §5.4 — DiffRenderer が使う Style 一式。

    ``Style.null()`` (=``Style()``) フォールバックでも安全にレンダされる。
    """

    added_bg: Style  # 🔵 追加行の薄背景 (緑系)
    removed_bg: Style  # 🔵 削除行の薄背景 (赤系)
    word_added: Style  # 🔵 行内追加語 (濃緑)
    word_removed: Style  # 🔵 行内削除語 (濃赤)
    gutter: Style  # 🔵 +/-/  ガター列の文字色
    lineno: Style  # 🔵 行番号のディム
    header: Style  # 🔵 hunk header 行


class DiffRenderer:
    """🔵 Intent: PRD §5.3 — DiffHunk を inline 形式でレンダする純粋オブジェクト。

    state を持たないので thread-safe。``render_inline`` は副作用なし。
    """

    def __init__(self, styles: DiffStyles) -> None:
        # 🔵 Intent: テーマ Style を保持。レンダ時に参照する。
        self._styles = styles

    def render_inline(self, hunks: list[DiffHunk]) -> RenderableType:
        """🔵 Intent: ``hunks`` を inline 形式でレンダして Group(Text...) で返す。

        各行は 1 つの Text。各 hunk の前に header style の ``@@ ... @@`` 行を
        付与する。modified ペアは modified_old + modified_new の 2 行に展開する。
        """
        if not hunks:
            return Group()

        max_lineno = _compute_max_lineno(hunks)
        digits = max(1, len(str(max_lineno)))
        # 🟡 桁幅 = 桁数 + 1 (右側 1 スペース padding)
        col_width = digits + 1

        lines: list[Text] = []
        for hunk in hunks:
            lines.append(Text(hunk.header, style=self._styles.header))
            for pair in hunk.pairs:
                lines.extend(self._render_pair(pair, col_width))
        return Group(*lines)

    def _render_pair(self, pair: DiffPair, col_width: int) -> list[Text]:
        """🟡 Intent: 1 つの DiffPair を 1 ないし 2 行の Text に展開する。"""
        left = pair.left
        right = pair.right
        # 防御: 両方 None は無視
        if left is None and right is None:
            return []
        # context: 左右が同一の context 行
        if (
            left is not None
            and right is not None
            and left.kind == "context"
            and right.kind == "context"
        ):
            return [self._build_line(left, col_width)]
        # modified ペア: 2 行展開
        if (
            left is not None
            and right is not None
            and left.kind == "modified_old"
            and right.kind == "modified_new"
        ):
            old_text = self._build_line(left, col_width)
            new_text = self._build_line(right, col_width)
            self._apply_word_diff(old_text, new_text, left.text, right.text, col_width)
            return [old_text, new_text]
        # pure removed (left のみ)
        if left is not None and right is None:
            return [self._build_line(left, col_width)]
        # pure added (right のみ)
        if right is not None and left is None:
            return [self._build_line(right, col_width)]
        # 想定外: defensive に左右順で出す
        out: list[Text] = []
        if left is not None:
            out.append(self._build_line(left, col_width))
        if right is not None:
            out.append(self._build_line(right, col_width))
        return out

    def _build_line(self, line: DiffLine, col_width: int) -> Text:
        """🟢 Intent: ``DiffLine`` 1 件を ``Text`` 1 行に整形する。

        フォーマット: ``<old_no col><new_no col><sign><space><text>``
        - 各 lineno は ``col_width`` 文字幅で右寄せ space-padding
        - sign は 1 文字 + 1 スペース padding
        - 行種別ごとに行全体に背景 Style を適用する
        """
        sign = _sign_for(line.kind)
        old_str = _lineno_str(line.old_lineno, col_width, line.kind, side="old")
        new_str = _lineno_str(line.new_lineno, col_width, line.kind, side="new")
        text = Text()
        text.append(old_str, style=self._styles.lineno)
        text.append(new_str, style=self._styles.lineno)
        text.append(sign, style=self._styles.gutter)
        text.append(" ")  # gutter padding
        text.append(line.text)
        # 行全体背景
        bg = _bg_style(line.kind, self._styles)
        if bg is not None:
            text.style = bg
        return text

    def render_side_by_side(
        self,
        hunks: list[DiffHunk],
        width: int,
    ) -> RenderableType:
        """🔵 Intent: ``hunks`` を side-by-side 形式でレンダする。

        各 hunk ごとに ``Text(header)`` と 7 列の ``Table``
        (lineno|sign|text|sep|lineno|sign|text) を組み、``Group`` に並べて返す。
        modified ペアは同一 row に左右並列表示し、word-level 強調を付与する。

        - text 列幅 ``text_width = (width - lineno_w*2 - sign_w*2 - sep_w) // 2``
        - ``width`` が極端に小さい場合は ``text_width = max(1, ...)`` で続行
        - ``hunks`` が空のときは空 ``Group`` を返す
        """
        return build_side_by_side_group(
            hunks,
            width,
            styles=self._styles,
            sign_for=_sign_for,
            lineno_str=_lineno_str,
            bg_style=_bg_style,
            compute_max_lineno=_compute_max_lineno,
            compute_word_diff=compute_word_diff,
        )

    def _apply_word_diff(
        self,
        old_text: Text,
        new_text: Text,
        old_body: str,
        new_body: str,
        col_width: int,
    ) -> None:
        """🟡 Intent: word-diff を計算し、modified 行に span を stylize する。"""
        # prefix 列の長さ = old_col + new_col + sign(1) + padding(1)
        prefix_len = col_width * 2 + 2
        old_spans, new_spans = compute_word_diff(old_body, new_body)
        for span in old_spans:
            if span.kind == "removed":
                old_text.stylize(
                    self._styles.word_removed,
                    prefix_len + span.start,
                    prefix_len + span.end,
                )
        for span in new_spans:
            if span.kind == "added":
                new_text.stylize(
                    self._styles.word_added,
                    prefix_len + span.start,
                    prefix_len + span.end,
                )


def _compute_max_lineno(hunks: list[DiffHunk]) -> int:
    """🟢 Intent: 全 hunks 全 pairs から最大 lineno を求める (空時は 1)。"""
    max_n = 1
    for hunk in hunks:
        for pair in hunk.pairs:
            for line in (pair.left, pair.right):
                if line is None:
                    continue
                if line.old_lineno is not None and line.old_lineno > max_n:
                    max_n = line.old_lineno
                if line.new_lineno is not None and line.new_lineno > max_n:
                    max_n = line.new_lineno
    return max_n


def _sign_for(kind: str) -> str:
    """🟢 Intent: kind から 1 文字の sign を返す。"""
    if kind in ("added", "modified_new"):
        return "+"
    if kind in ("removed", "modified_old"):
        return "-"
    return " "


def _lineno_str(
    lineno: int | None, col_width: int, kind: str, side: Literal["old", "new"]
) -> str:
    """🟢 Intent: lineno を col_width 幅で右寄せ space-padding。

    None かつその列が空白扱い (added の old / removed の new / modified_old の new
    / modified_new の old) の場合は全て空白で埋める。
    """
    if lineno is None:
        return " " * col_width
    # 数値部分は (col_width - 1) 文字幅で右寄せ + 末尾 1 スペース padding
    num_width = col_width - 1
    return f"{lineno:>{num_width}d} "


def _bg_style(kind: str, styles: DiffStyles) -> Style | None:
    """🟢 Intent: 行種別から行全体に乗せる背景 Style を返す (context は None)。"""
    if kind in ("added", "modified_new"):
        return styles.added_bg
    if kind in ("removed", "modified_old"):
        return styles.removed_bg
    return None
