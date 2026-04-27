"""Read-only wrapper around the `git` subprocess for branch/status/diff info."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

# 🔵 PRD §5.3 / FR-05: ツリーに描画する Git 状態の語彙。
StatusCode = Literal[
    "untracked",
    "modified",
    "staged",
    "deleted",
    "renamed",
    "conflict",
]

# 🔵 FR-05: 高優先度ほど数値が大きい。MM のような複合状態を 1 つに丸める際に
# 既存値より優先度が高い場合のみ上書きする (実用上は同一パスが複数行に出ない
# 想定だが防御的に保持)。
_STATUS_PRIORITY: dict[StatusCode, int] = {
    "modified": 1,
    "staged": 2,
    "untracked": 3,
    "renamed": 4,
    "deleted": 5,
    "conflict": 6,
}

# 🔵 FR-05: porcelain v1 の XY 2 文字を StatusCode に丸めるテーブル。
# 競合 (UU/AA/DD/AU/UA/DU/UD) は最優先で conflict にする。
_CONFLICT_XY: frozenset[str] = frozenset({"UU", "AA", "DD", "AU", "UA", "DU", "UD"})

# 🔵 タスク指示準拠: detached HEAD のときに get_branch が返すマーカー文字列。
DETACHED_MARKER = "(detached)"

# 🔵 PRD §FR-01 / §5.3: get_diff の対象スコープ。
# unstaged → working tree vs index、
# staged → index vs HEAD、
# head → working tree vs HEAD。
DiffScope = Literal["unstaged", "staged", "head"]

# 🔵 NFR-S1: shell=False の argv 渡しを徹底するため、scope → 固定 argv プレフィックス
# のマッピング表を保持し、ユーザー入力を直接 argv に流さない。`--` 以降の path のみ
# 動的に組み立てる。
_DIFF_SCOPE_ARGS: dict[DiffScope, tuple[str, ...]] = {
    "unstaged": ("diff",),
    "staged": ("diff", "--cached"),
    "head": ("diff", "HEAD"),
}


class GitError(Exception):
    """Base for git service errors."""


class NotAGitRepoError(GitError):
    """target path is not inside a git working tree."""


class GitCommandError(GitError):
    """A git subprocess returned a non-zero exit code."""

    def __init__(self, cmd: list[str], returncode: int, stderr: str) -> None:
        super().__init__(f"git {' '.join(cmd)} failed: {stderr}")
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr


@dataclass(frozen=True)
class GitStatus:
    """Snapshot of branch name and short status output."""

    branch: str
    status_short: str


# 🔵 PRD §5.2.2 / FR-03: StatusCode → 表示記号 (2 文字幅) のテーブル。
# UI 層 (GitInfoPanel) からは値を直接参照する。
STATUS_DISPLAY_SYMBOL: dict[StatusCode, str] = {
    "modified": "M ",
    "staged": "A ",
    "deleted": "D ",
    "renamed": "R ",
    "untracked": "??",
    "conflict": "UU",
}

# 🔵 PRD §5.2 — ステータス記号の色 + bold フラグ。
# tui_app.tcss:78-83 の `directory-tree--git-*` と同じ HEX を採用する。
STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]] = {
    "modified": ("#F9E2AF", False),
    "staged": ("#89B4FA", False),
    "deleted": ("#F38BA8", False),
    "renamed": ("#CBA6F7", False),
    "untracked": ("#A6E3A1", False),
    "conflict": ("#EBA0AC", True),
}

# 🔵 PRD §5.2.3: UI 層が直接参照する worktree アイコン定数。
WORKTREE_ICON_MAIN: str = "\U0001f33f"  # 🌿
WORKTREE_ICON_LINKED: str = "\U0001f334"  # 🌴

# 🔵 PRD §5.2.3: get_worktree_kind の戻り値型。
WorktreeKind = Literal["main", "linked"]


@dataclass(frozen=True)
class ChangedFile:
    """🔵 PRD §5.2.1: list_changed_files の要素型。

    - abs_path: cwd 起点で resolve 済みの絶対パス
    - rel_path: root からの POSIX 形式相対パス (表示用)
    - code:     既存 StatusCode を再利用
    - symbol:   STATUS_DISPLAY_SYMBOL[code] の値
    """

    abs_path: Path
    rel_path: str
    code: StatusCode
    symbol: str


class GitInfoService(Protocol):
    """Protocol for the git info service used by UI layer."""

    def is_git_repo(self, cwd: Path) -> bool: ...
    def get_branch(self, cwd: Path) -> str: ...
    def get_status_short(self, cwd: Path) -> str: ...
    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str: ...
    def get_status(self, cwd: Path) -> GitStatus: ...


def _run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    # 🔵 タスク指示準拠: shell=False の argv 渡し、check=False で結果判定は呼び出し側。
    cmd = ["git", *args]
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def is_git_repo(cwd: Path) -> bool:
    # 🔵 タスク指示準拠: rev-parse --is-inside-work-tree の returncode で判定。
    # 🟡 推測: git バイナリ自体が無い場合は呼び出し側に FileNotFoundError を伝搬させ、
    # 「非 git ディレクトリ」と「git 不在環境」を区別できるようにする。
    result = _run_git(cwd, ["rev-parse", "--is-inside-work-tree"])
    return result.returncode == 0


def _ensure_git_repo(cwd: Path) -> None:
    # 🔵 タスク指示準拠: is_git_repo 以外は非 git で NotAGitRepoError を投げる。
    if not is_git_repo(cwd):
        raise NotAGitRepoError(f"{cwd} is not inside a git working tree")


def _check_git_result(
    result: subprocess.CompletedProcess[str], args: list[str]
) -> None:
    # 🔵 タスク指示準拠: 非ゼロ終了は GitCommandError として伝搬する。
    if result.returncode != 0:
        raise GitCommandError(
            cmd=["git", *args],
            returncode=result.returncode,
            stderr=result.stderr,
        )


def get_branch(cwd: Path) -> str:
    # 🔵 タスク指示準拠: branch --show-current が空なら detached HEAD と見なす。
    _ensure_git_repo(cwd)
    args = ["branch", "--show-current"]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    branch = result.stdout.rstrip("\n")
    if branch == "":
        return DETACHED_MARKER
    return branch


def get_status_short(cwd: Path) -> str:
    # 🔵 タスク指示準拠: status -s を返し、末尾改行を除去して clean = "" にする。
    _ensure_git_repo(cwd)
    args = ["status", "-s"]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    return result.stdout.rstrip("\n")


def get_diff(
    cwd: Path,
    path: Path,
    *,
    scope: DiffScope = "unstaged",
) -> str:
    # 🔵 PRD §FR-01: scope に応じて 3 種の diff (unstaged / staged / head) を返す。
    # 🔵 NFR-S1: argv プレフィックスは固定表 (_DIFF_SCOPE_ARGS) から引き、
    # path のみ str(path) で末尾に追加する。変更なしは空文字。
    _ensure_git_repo(cwd)
    args = [*_DIFF_SCOPE_ARGS[scope], "--", str(path)]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    return result.stdout.rstrip("\n")


def get_status(cwd: Path) -> GitStatus:
    # 🔵 タスク指示準拠: branch と status_short を束ねた GitStatus を返す。
    _ensure_git_repo(cwd)
    return GitStatus(
        branch=get_branch(cwd),
        status_short=get_status_short(cwd),
    )


def _classify_xy(xy: str) -> StatusCode | None:
    # 🔵 FR-05: XY → StatusCode マッピング。マップ表に無いコードは None で
    # 呼び出し側が「無視」できるようにする。
    if xy in _CONFLICT_XY:
        return "conflict"
    if xy == "??":
        return "untracked"
    if xy == "!!":
        return None
    x, y = xy[0], xy[1]
    # rename / copy は new 側を renamed とする (orig は呼び出し側で除外済)。
    if x in ("R", "C"):
        return "renamed"
    if y == "D" or x == "D":
        return "deleted"
    if x == "A":
        return "staged"
    if x == "M":
        return "staged"
    if y == "M":
        return "modified"
    return None


def _merge_status(acc: dict[Path, StatusCode], path: Path, code: StatusCode) -> None:
    # 🔵 FR-05: 既存値より優先度が高い場合のみ上書きする。
    current = acc.get(path)
    if current is None or _STATUS_PRIORITY[code] > _STATUS_PRIORITY[current]:
        acc[path] = code


def _parse_porcelain_z(cwd: Path, raw: str) -> dict[Path, StatusCode]:
    # 🔵 PRD §5.3: porcelain v1 -z の NUL 区切り文字列をパースする。
    # フォーマット: 各エントリは "XY <path>\0"。XY が R/C で始まる場合のみ
    # 続けて "<orig>\0" が追加される。
    result: dict[Path, StatusCode] = {}
    tokens = raw.split("\x00")
    # 末尾の空要素 (区切りで終わる) を除去。
    if tokens and tokens[-1] == "":
        tokens.pop()
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if len(token) < 4:
            # "XY <path>" の最低長 (XY + space + 1 char) に満たない場合はスキップ。
            i += 1
            continue
        xy = token[:2]
        path_str = token[3:]
        code = _classify_xy(xy)
        # rename/copy は次の token が orig path となる。コードに関係なく消費する。
        if xy[0] in ("R", "C"):
            i += 2
        else:
            i += 1
        if code is None:
            continue
        abs_path = (cwd / path_str).resolve()
        _merge_status(result, abs_path, code)
    return result


def get_status_map(cwd: Path) -> dict[Path, StatusCode]:
    """🔵 PRD §5.3: 絶対パス→StatusCode の辞書を返す純粋関数。

    - 非 git ディレクトリ / `git` バイナリ不在 → 空辞書を返す (例外無し)。
    - rename `R  NEW\\0ORIG\\0` は new 側のみエントリ化する (orig は無視)。
    - XY → StatusCode は FR-05 優先順位 (conflict > deleted > renamed
      > untracked > staged > modified) で 1 つに丸める。
    - パスは `(cwd / rel).resolve()` で絶対化する。
    - `!!` (ignored) およびマッピング表に無いコードは無視する。
    """
    # 🔵 非 git は早期 return。is_git_repo は内部で git 起動するため、
    # FileNotFoundError が出る環境でも空辞書で済むよう try で包む。
    try:
        if not is_git_repo(cwd):
            return {}
        result = _run_git(cwd, ["status", "--porcelain=v1", "-z"])
    except FileNotFoundError:
        return {}
    if result.returncode != 0:
        return {}
    return _parse_porcelain_z(cwd, result.stdout)


@dataclass(frozen=True)
class Worktree:
    """🔵 PRD §5.2 / FR-02: list_worktrees の要素型。

    - path: worktree の絶対パス (resolve 済み)
    - branch: ブランチ名 (refs/heads/ プレフィックス除去後)。detached の場合は
      DETACHED_MARKER。
    - is_detached: detached HEAD なら True。
    - is_main: main worktree (== --git-common-dir の親) なら True。
    - head: HEAD の sha (porcelain v1 の "HEAD <sha>" 行の値)。03 の sha7
      表示で使うため保持。detached HEAD 表示用。
    """

    path: Path
    branch: str
    is_detached: bool
    is_main: bool
    head: str = ""


def _parse_worktree_porcelain(raw: str) -> list[dict[str, str | bool]]:
    """🔵 FR-02: `git worktree list --porcelain` 出力を中間 dict のリストに
    パースする純粋関数。

    - 空行で worktree ブロックを区切る。
    - "worktree <path>" / "HEAD <sha>" / "branch refs/heads/<name>" /
      "detached" / "bare" のいずれかをキーに格納する。
    - bare 行を含むブロックは bare=True フラグを立てる (呼び出し側で除外)。
    """
    blocks: list[dict[str, str | bool]] = []
    current: dict[str, str | bool] = {}
    for line in raw.splitlines():
        if line == "":
            if current:
                blocks.append(current)
                current = {}
            continue
        if line.startswith("worktree "):
            current["path"] = line[len("worktree ") :]
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD ") :]
        elif line.startswith("branch "):
            ref = line[len("branch ") :]
            if ref.startswith("refs/heads/"):
                ref = ref[len("refs/heads/") :]
            current["branch"] = ref
        elif line == "detached":
            current["detached"] = True
        elif line == "bare":
            current["bare"] = True
    if current:
        blocks.append(current)
    return blocks


def list_worktrees(cwd: Path) -> list[Worktree]:
    """🔵 PRD FR-02: `git worktree list --porcelain` をパースして全 worktree
    を返す純粋関数。

    動作:
      - 非 git / git バイナリ不在 → 空リスト (例外を投げない)
      - bare worktree は除外
      - is_main 降順 → path 昇順でソート
      - branch が無い (`detached`) → is_detached=True / branch=DETACHED_MARKER
      - main 判定は `_run_git(cwd, ["rev-parse", "--git-common-dir"])` を絶対化
        した parent と各 worktree path を比較。
        🟡 取得に失敗した場合のフォールバックとして porcelain 1 件目を main 扱い。

    実装制約 (NFR):
      - subprocess は `_run_git` 経由 (shell=False)
      - 例外を絶対に外に漏らさない
    """
    try:
        if not is_git_repo(cwd):
            return []
        result = _run_git(cwd, ["worktree", "list", "--porcelain"])
    except FileNotFoundError:
        return []
    if result.returncode != 0:
        return []
    raw = result.stdout
    if raw.strip() == "":
        return []

    blocks = _parse_worktree_porcelain(raw)
    if not blocks:
        return []

    # 🟡 main 判定: --git-common-dir → 絶対化した親ディレクトリと比較。
    # 取得に失敗した場合は porcelain 1 件目をフォールバック main とする。
    main_path: Path | None = None
    try:
        cd = _run_git(cwd, ["rev-parse", "--git-common-dir"])
        if cd.returncode == 0:
            cd_out = cd.stdout.strip()
            if cd_out != "":
                # --git-common-dir は通常 ".git" を返す。worktree path は
                # その parent (== main worktree のルート)。
                resolved = (cwd / cd_out).resolve()
                main_path = resolved.parent
    except FileNotFoundError:
        # 既に worktree list 取得済みなのでここには通常到達しないが防御。
        main_path = None

    fallback_main_str: str | None = None
    if main_path is None and blocks:
        first_path = blocks[0].get("path")
        if isinstance(first_path, str):
            fallback_main_str = first_path

    items: list[Worktree] = []
    for block in blocks:
        if block.get("bare") is True:
            continue
        path_str = block.get("path")
        if not isinstance(path_str, str) or path_str == "":
            continue
        wt_path = Path(path_str).resolve()
        is_detached = bool(block.get("detached", False))
        if is_detached:
            branch = DETACHED_MARKER
        else:
            branch_val = block.get("branch")
            branch = branch_val if isinstance(branch_val, str) else DETACHED_MARKER
            if branch == DETACHED_MARKER:
                # branch も detached も無いケースは念のため detached 扱い。
                is_detached = True
        head_val = block.get("head")
        head = head_val if isinstance(head_val, str) else ""

        if main_path is not None:
            is_main = wt_path == main_path
        else:
            is_main = (
                fallback_main_str is not None
                and Path(fallback_main_str).resolve() == wt_path
            )

        items.append(
            Worktree(
                path=wt_path,
                branch=branch,
                is_detached=is_detached,
                is_main=is_main,
                head=head,
            )
        )

    # is_main=True 先頭 (降順) → path 昇順でソート。
    items.sort(key=lambda w: (not w.is_main, str(w.path)))
    return items


def get_worktree_kind(cwd: Path) -> Literal["main", "linked"] | None:
    """🔵 PRD §5.3.1: cwd の worktree 種別 (main / linked) を返す純粋関数。

    --git-dir と --git-common-dir を `(cwd / out).resolve()` で絶対化して比較。
    NFR-07: 非 git / git 不在 / 空 stdout はすべて None を返す (例外を投げない)。
    """
    try:
        gd = _run_git(cwd, ["rev-parse", "--git-dir"])
        if gd.returncode != 0:
            return None
        cd = _run_git(cwd, ["rev-parse", "--git-common-dir"])
        if cd.returncode != 0:
            return None
    except FileNotFoundError:
        return None
    gd_out, cd_out = gd.stdout.strip(), cd.stdout.strip()
    if gd_out == "" or cd_out == "":
        return None
    return "main" if (cwd / gd_out).resolve() == (cwd / cd_out).resolve() else "linked"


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


def list_changed_files(cwd: Path, root: Path) -> list[ChangedFile]:
    """🔵 PRD §5.3.2: 更新ファイル一覧を表示用に整形する純粋関数。

    実装:
      1. get_status_map(cwd) を呼ぶ
      2. 各 (abs_path, code) について root からの相対パスを計算
         - root 配下でないものはスキップ (ValueError → continue)
      3. abs_path が **ディレクトリ** の場合 (porcelain が `?? newdir/`
         のように untracked dir を 1 行で報告する／submodule 等)、
         配下のファイルを再帰的に列挙して個別 ChangedFile に展開する。
         - status code は親ディレクトリと同じものを各ファイルへ伝播。
         - シンボリックリンクは辿らない (循環防止)。
         - 列挙時の OSError (権限等) は当該ディレクトリをスキップ。
      4. STATUS_DISPLAY_SYMBOL[code] を symbol に詰める
      5. rel_path (POSIX 形式) の文字列辞書順でソート

    エラーハンドリング:
      - get_status_map が空辞書 → 空 list
      - ディレクトリ展開で配下ファイルが 0 件なら当該エントリは結果から除外
        (空ディレクトリを開けない FileViewPane に渡さないようにするため)
    """
    status_map = get_status_map(cwd)
    items: list[ChangedFile] = []
    for abs_path, code in status_map.items():
        try:
            rel = abs_path.relative_to(root)
        except ValueError:
            # 🔵 root 配下でないパスはスキップ。
            continue
        if abs_path.is_dir():
            # 🔵 Bug fix: untracked dir / submodule のように status_map の
            # キーがディレクトリのケースを配下ファイルに展開する。
            # 展開された各ファイルへ親の status code を伝播し、UI 上で
            # クリックすると正しく load_file 可能なエントリだけを返す。
            items.extend(_expand_dir_entry(abs_path, root, code))
            continue
        rel_path = rel.as_posix()
        items.append(
            ChangedFile(
                abs_path=abs_path,
                rel_path=rel_path,
                code=code,
                symbol=STATUS_DISPLAY_SYMBOL[code],
            )
        )
    return sorted(items, key=lambda c: c.rel_path)


def _expand_dir_entry(
    dir_path: Path, root: Path, code: StatusCode
) -> list[ChangedFile]:
    """🔵 Bug fix: status_map の値がディレクトリのとき配下ファイルへ展開する。

    - シンボリックリンクは辿らない (循環防止 / NFR-S1)。
    - 列挙中の OSError (PermissionError 等) は無視し空リストを返す。
    - root 配下でないファイルはスキップ。
    """
    out: list[ChangedFile] = []
    try:
        # rglob はシンボリックリンクを辿るため os.walk(followlinks=False)
        # を使い、ループ防止と挙動の一貫性を確保する。
        for dirpath, _dirnames, filenames in os.walk(dir_path, followlinks=False):
            for name in filenames:
                file_abs = (Path(dirpath) / name).resolve()
                try:
                    rel = file_abs.relative_to(root)
                except ValueError:
                    continue
                out.append(
                    ChangedFile(
                        abs_path=file_abs,
                        rel_path=rel.as_posix(),
                        code=code,
                        symbol=STATUS_DISPLAY_SYMBOL[code],
                    )
                )
    except OSError:
        return []
    return out


def compute_dirty_dirs(
    status_map: dict[Path, StatusCode],
    *,
    root: Path,
) -> set[Path]:
    """🔵 PRD §5.3: status_map の各パスについて、root を上限とする全祖先
    ディレクトリ集合を返す純粋関数。

    - `root` 自身は集合に含めない (DirectoryTree のルートを集約色にしない)。
    - パスは絶対パス (`Path.resolve()` 済み) を前提にする。
    - `root` に到達できないパス (root の外側) はスキップし、何も追加しない。
    - StatusCode の値は参照しない (キーのみ走査する)。
    """
    # 🔵 各 path について parents を辿り、root を見つけたら停止する。
    # root に到達せず parents が尽きた場合はそのパスを丸ごとスキップする。
    dirty: set[Path] = set()
    for path in status_map:
        ancestors: list[Path] = []
        reached_root = False
        for parent in path.parents:
            if parent == root:
                reached_root = True
                break
            ancestors.append(parent)
        if reached_root:
            dirty.update(ancestors)
    return dirty
