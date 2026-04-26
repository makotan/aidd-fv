"""Read-only wrapper around the `git` subprocess for branch/status/diff info."""

from __future__ import annotations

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


class GitInfoService(Protocol):
    """Protocol for the git info service used by UI layer."""

    def is_git_repo(self, cwd: Path) -> bool: ...
    def get_branch(self, cwd: Path) -> str: ...
    def get_status_short(self, cwd: Path) -> str: ...
    def get_diff(self, cwd: Path, path: Path) -> str: ...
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


def get_diff(cwd: Path, path: Path) -> str:
    # 🔵 タスク指示準拠: diff -- <path>（unstaged）。変更なしは空文字。
    _ensure_git_repo(cwd)
    args = ["diff", "--", str(path)]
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
