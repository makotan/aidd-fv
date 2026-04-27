"""diff hunk header の解析と get_changed_lines (new-side 行 → ChangeKind)。

🔵 Intent: 旧 git_info.py の VSCode 同等 diff hunk ロジックを切り出した。
runner にのみ依存する。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from aidd_fv.services.git_info.runner import _run_git, is_git_repo

# 🔵 PRD §5.4: diff hunk 用の行ごと変更種別語彙。
ChangeKind = Literal["added", "modified", "deleted"]

# 🔵 衝突時の優先度: modified > added > deleted。
_CHANGE_PRIORITY: dict[ChangeKind, int] = {
    "deleted": 1,
    "added": 2,
    "modified": 3,
}

# 🔵 hunk header の正規表現。`,b` `,d` 省略時は b=d=1 と解釈する。
_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _merge_change(acc: dict[int, ChangeKind], line_no: int, kind: ChangeKind) -> None:
    # 🔵 既存値より優先度が高い場合のみ上書きする (modified > added > deleted)。
    current = acc.get(line_no)
    if current is None or _CHANGE_PRIORITY[kind] > _CHANGE_PRIORITY[current]:
        acc[line_no] = kind


def _apply_hunk(acc: dict[int, ChangeKind], b: int, c: int, d: int) -> None:
    # 🔵 VSCode 同等仕様 (quickDiff.ts:getChangeType) に準拠:
    #   - originalEndLineNumber === 0 (b == 0)        → ChangeType.Add
    #   - modifiedEndLineNumber === 0 (d == 0)        → ChangeType.Delete
    #   - 両方 != 0 (b > 0 and d > 0)                 → ChangeType.Modify
    # decoration の range は modifiedStartLineNumber..modifiedEndLineNumber
    # 全行に対して付与される。よって b>0 かつ d>0 の場合は b/d の比に関わらず
    # 全 d 行 (c〜c+d-1) を modified として扱う。
    if b == 0 and d > 0:
        # 純追加: c〜c+d-1 を added (VSCode: ChangeType.Add)。
        for i in range(d):
            _merge_change(acc, c + i, "added")
        return
    if d == 0 and b > 0:
        # 純削除: max(c, 1) を 1 行のみ deleted。
        # VSCode は ChangeType.Delete を modifiedStartLineNumber=c (上の行) の
        # 末尾に三角マーカーで付与。1 行にまとめる aidd-fv の表現と整合する。
        _merge_change(acc, max(c, 1), "deleted")
        return
    if b > 0 and d > 0:
        # 同数および不均等とも全 d 行 modified (VSCode: ChangeType.Modify)。
        for i in range(d):
            _merge_change(acc, c + i, "modified")


def _parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]:
    """🔵 PRD §5.4 / VSCode 同等仕様: `git diff --unified=0` 出力をパースし、
    new-side 行番号 (1-based) → ChangeKind を返す純粋関数。

    分類仕様 (VSCode `quickDiff.ts:getChangeType` に準拠):
      - originalEndLineNumber === 0 相当 (b == 0, d > 0) → 全 d 行 added
      - modifiedEndLineNumber === 0 相当 (b > 0, d == 0) → max(c, 1) を deleted
      - 両方 != 0 (b > 0 かつ d > 0)                     → 全 d 行 modified
        (b/d が等しいか不均等かに関わらず modifiedStartLineNumber..
         modifiedEndLineNumber 全範囲を Modify decoration とする)

    パース仕様:
      - 各 hunk header `@@ -a,b +c,d @@` をマッチ。`,b` `,d` 省略時は b=d=1。
      - 衝突時は _CHANGE_PRIORITY (modified > added > deleted) で上書き。
      - 入力空文字 → {}。hunk header 不一致行は無視。

    参考: VSCode の `getChangeType` (microsoft/vscode
    src/vs/workbench/contrib/scm/common/quickDiff.ts) は IChange の
    originalEndLineNumber / modifiedEndLineNumber が 0 か否かのみで Add/
    Delete/Modify を判定し、Modify decoration は modifiedStartLineNumber
    から modifiedEndLineNumber まで全行に塗る。
    """
    result: dict[int, ChangeKind] = {}
    if diff_text == "":
        return result
    for line in diff_text.splitlines():
        m = _HUNK_HEADER_RE.match(line)
        if m is None:
            continue
        b = int(m.group(2)) if m.group(2) is not None else 1
        c = int(m.group(3))
        d = int(m.group(4)) if m.group(4) is not None else 1
        _apply_hunk(result, b, c, d)
    return result


def get_changed_lines(
    cwd: Path,
    path: Path,
) -> dict[int, ChangeKind]:
    """🔵 PRD §5.3 / FR-4: new-side 行番号 (1-based) → ChangeKind の辞書を返す。

    動作:
      - 非 git ディレクトリ → {}
      - git バイナリ不在 (FileNotFoundError) → {}
      - `git diff HEAD --unified=0 -- <path>` の returncode != 0 → {}
      - 変更なし (stdout 空) → {}
      - それ以外 → `_parse_diff_hunks(stdout)` の結果

    実装制約:
      - `git diff HEAD` は staged + unstaged を合算する (PRD FR-4)
      - subprocess は `_run_git` 経由 (shell=False, argv 渡し / NFR-002)
    """
    try:
        if not is_git_repo(cwd):
            return {}
        result = _run_git(cwd, ["diff", "HEAD", "--unified=0", "--", str(path)])
    except FileNotFoundError:
        return {}
    if result.returncode != 0:
        return {}
    if not result.stdout:
        return {}
    return _parse_diff_hunks(result.stdout)
