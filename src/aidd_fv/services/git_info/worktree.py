"""worktree 列挙と main / linked 判定。

🔵 Intent: 旧 git_info.py の `git worktree list --porcelain` 解析と
`get_worktree_kind` を切り出した。表示アイコン定数も同居させる。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from aidd_fv.services.git_info.branch import DETACHED_MARKER
from aidd_fv.services.git_info.runner import _run_git, is_git_repo

# 🔵 PRD §5.2.3: UI 層が直接参照する worktree アイコン定数。
WORKTREE_ICON_MAIN: str = "\U0001f33f"  # 🌿
WORKTREE_ICON_LINKED: str = "\U0001f334"  # 🌴

# 🔵 PRD §5.2.3: get_worktree_kind の戻り値型。
WorktreeKind = Literal["main", "linked"]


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


def get_worktree_kind(cwd: Path) -> WorktreeKind | None:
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
