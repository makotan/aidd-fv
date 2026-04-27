"""porcelain v1 -z の解析と list_changed_files / compute_dirty_dirs。

🔵 Intent: 旧 git_info.py の「ステータス収集 + ツリー連動」部分を分離。
表示テーブル (status_code.py) と subprocess (runner.py) に依存する。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from aidd_fv.services.git_info.runner import _run_git, is_git_repo
from aidd_fv.services.git_info.status_code import (
    _CONFLICT_XY,
    _STATUS_PRIORITY,
    STATUS_DISPLAY_SYMBOL,
    StatusCode,
)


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
