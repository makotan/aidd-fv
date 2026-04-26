"""Pure parser converting unified diff text into `list[DiffHunk]`.

VSCode 風 diff view (PRD §5.2) のために、`-` 連続ブロックと直後の `+`
連続ブロックを greedy zip で `modified_old` / `modified_new` ペア化し、
余りを pure `removed` / `added` として残す。副作用なし、I/O なし。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

# 🔵 PRD §5.2 / §5.3: side-by-side / inline 双方で使う行の意味タグ。
LineKind = Literal["context", "added", "removed", "modified_old", "modified_new"]


@dataclass(frozen=True)
class DiffLine:
    """🔵 1 行分のメタ情報。`text` は leading +/-/space を除いた中身のみ。"""

    kind: LineKind
    text: str
    old_lineno: int | None
    new_lineno: int | None


@dataclass(frozen=True)
class DiffPair:
    """🔵 side-by-side で同一行に並ぶ左右ペア。inline では順序通り展開する。

    - `left` が None → 純追加 (右だけ表示)
    - `right` が None → 純削除 (左だけ表示)
    - 両方非 None かつ kind が "context" → 共通行
    - 両方非 None かつ kind が "modified_*" → 変更ペア
    """

    left: DiffLine | None
    right: DiffLine | None


@dataclass(frozen=True)
class DiffHunk:
    """🔵 unified diff の 1 hunk 単位 (`@@ -a,b +c,d @@`)。"""

    header: str
    old_start: int
    new_start: int
    pairs: list[DiffPair]


# 🔵 hunk header 正規表現 (count 省略時は b=d=1 と解釈する)。
_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class _HunkBuilder:
    """🟡 推測: パース中の hunk 状態。完成後 `DiffHunk` に凍結する。"""

    header: str
    old_start: int
    new_start: int
    pairs: list[DiffPair]
    old_cursor: int
    new_cursor: int
    removed_buf: list[str]
    added_buf: list[str]


def _new_builder(header: str, old_start: int, new_start: int) -> _HunkBuilder:
    # 🟡 推測: 各 hunk ごとに lineno カーソルとバッファを初期化する補助。
    return _HunkBuilder(
        header=header,
        old_start=old_start,
        new_start=new_start,
        pairs=[],
        old_cursor=old_start,
        new_cursor=new_start,
        removed_buf=[],
        added_buf=[],
    )


def _flush_diff_block(builder: _HunkBuilder) -> None:
    """🔵 PRD §5.2: 連続 `-` ブロック (M) と直後の `+` ブロック (N) を flush。

    - K = min(M, N) 個を modified zip
    - 余った |M-N| 行は pure removed / added として並べる
    - 行番号は modified_old / removed が old_cursor、modified_new / added が
      new_cursor を 1 ずつ進める
    """
    removed = builder.removed_buf
    added = builder.added_buf
    if not removed and not added:
        return
    k = min(len(removed), len(added))
    # zip 部分: modified ペア
    for i in range(k):
        old_line = DiffLine(
            kind="modified_old",
            text=removed[i],
            old_lineno=builder.old_cursor,
            new_lineno=None,
        )
        builder.old_cursor += 1
        new_line = DiffLine(
            kind="modified_new",
            text=added[i],
            old_lineno=None,
            new_lineno=builder.new_cursor,
        )
        builder.new_cursor += 1
        builder.pairs.append(DiffPair(left=old_line, right=new_line))
    # 余り (削除側): pure removed
    for i in range(k, len(removed)):
        old_line = DiffLine(
            kind="removed",
            text=removed[i],
            old_lineno=builder.old_cursor,
            new_lineno=None,
        )
        builder.old_cursor += 1
        builder.pairs.append(DiffPair(left=old_line, right=None))
    # 余り (追加側): pure added
    for i in range(k, len(added)):
        new_line = DiffLine(
            kind="added",
            text=added[i],
            old_lineno=None,
            new_lineno=builder.new_cursor,
        )
        builder.new_cursor += 1
        builder.pairs.append(DiffPair(left=None, right=new_line))
    builder.removed_buf = []
    builder.added_buf = []


def _emit_context(builder: _HunkBuilder, text: str) -> None:
    # 🔵 PRD §5.2: context 行は left=right=context の 1 ペアとして並べる。
    line_old = DiffLine(
        kind="context",
        text=text,
        old_lineno=builder.old_cursor,
        new_lineno=builder.new_cursor,
    )
    line_new = DiffLine(
        kind="context",
        text=text,
        old_lineno=builder.old_cursor,
        new_lineno=builder.new_cursor,
    )
    builder.old_cursor += 1
    builder.new_cursor += 1
    builder.pairs.append(DiffPair(left=line_old, right=line_new))


def _finalize(builder: _HunkBuilder) -> DiffHunk:
    # 🟡 推測: hunk 終了時に未 flush なバッファを flush し、frozen DiffHunk に変換。
    _flush_diff_block(builder)
    return DiffHunk(
        header=builder.header,
        old_start=builder.old_start,
        new_start=builder.new_start,
        pairs=list(builder.pairs),
    )


def parse_diff_to_pairs(diff_text: str) -> list[DiffHunk]:
    """🔵 unified diff text を `list[DiffHunk]` に変換する純粋関数。

    アルゴリズム:
      - 入力を `splitlines(keepends=False)` で行分割
      - state = BEFORE_HUNK / IN_HUNK のステートマシン
      - `@@ -a,b +c,d @@` を見つけたら現在の hunk を finalize し、
        新しい hunk builder を開始する
      - IN_HUNK では:
        - `-` 行は removed_buf に積む
        - `+` 行は added_buf に積む
        - context (` `) 行が来たら直前の `-`/`+` ブロックを flush し、
          context ペアを emit する
        - `\\ No newline at end of file` 行は無視
        - rename / new file / `--- /dev/null` などの非 hunk header は
          IN_HUNK 中には来ない想定だが、来た場合も無視 (current hunk を
          flush せず維持) しても出力は壊れない
      - BEFORE_HUNK では `@@` 以外は全て読み飛ばす
      - 入力末尾で current hunk があれば finalize する

    エッジケース:
      - 空文字列 → []
      - hunk header が 1 件も無い (バイナリヘッダのみ等) → []
    """
    if diff_text == "":
        return []
    hunks: list[DiffHunk] = []
    current: _HunkBuilder | None = None
    for line in diff_text.splitlines():
        # No newline マーカーは常に無視する。
        if line.startswith("\\ No newline"):
            continue
        m = _HUNK_HEADER_RE.match(line)
        if m is not None:
            # 直前の hunk を finalize。
            if current is not None:
                hunks.append(_finalize(current))
            old_start = int(m.group(1))
            new_start = int(m.group(3))
            # header 全文 (改行を含まない) を保持する。
            current = _new_builder(line, old_start, new_start)
            continue
        if current is None:
            # BEFORE_HUNK: hunk 外は単に読み飛ばす。
            continue
        # IN_HUNK のディスパッチ。
        if line.startswith("-"):
            # ファイルヘッダ "--- a/path" は @@ より前にしか出ないため
            # IN_HUNK では純粋な削除行として扱える。
            current.removed_buf.append(line[1:])
            continue
        if line.startswith("+"):
            # 同上で "+++ b/path" は @@ より前。
            current.added_buf.append(line[1:])
            continue
        if line.startswith(" "):
            _flush_diff_block(current)
            _emit_context(current, line[1:])
            continue
        if line == "":
            # 空行 (まれだが defensive): context の代用としてスキップする。
            continue
        # それ以外 (rename header 等が IN_HUNK 中に紛れ込んだ場合) は無視。
        continue
    if current is not None:
        hunks.append(_finalize(current))
    return hunks
