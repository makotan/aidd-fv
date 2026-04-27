"""Tests for services/git_info の追加定数・型 (Task 001)。

🔵 PRD §5.2: GitInfoPanel 強化の前提となる定数群と ChangedFile dataclass を
検証する。
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import get_args

import pytest

from aidd_fv.services.git_info import (
    STATUS_DISPLAY_SYMBOL,
    WORKTREE_ICON_LINKED,
    WORKTREE_ICON_MAIN,
    ChangedFile,
    StatusCode,
    get_worktree_kind,
)

# 🔵 git_info を package 化したため、submodule を直接 monkeypatch 対象にする。
# - _run_git は worktree.py が import 済みのバインドを差し替える
# - get_status_map は status_map.py 内で list_changed_files が直接参照する
from aidd_fv.services.git_info import status_map as _git_info_status_map
from aidd_fv.services.git_info import worktree as git_info_module


def test_status_display_symbol_keys_match_status_code() -> None:
    # 🔵 PRD §5.2.2: STATUS_DISPLAY_SYMBOL のキー集合が StatusCode 全 6 値と一致。
    expected = set(get_args(StatusCode))
    assert set(STATUS_DISPLAY_SYMBOL.keys()) == expected
    assert expected == {
        "untracked",
        "modified",
        "staged",
        "deleted",
        "renamed",
        "conflict",
    }


def test_status_display_symbol_values_are_two_chars() -> None:
    # 🔵 PRD §5.2.2: 全値が長さ 2 の文字列。
    for code, symbol in STATUS_DISPLAY_SYMBOL.items():
        assert isinstance(symbol, str), code
        assert len(symbol) == 2, f"{code}: {symbol!r} は 2 文字でない"


def test_changed_file_is_frozen_and_eq() -> None:
    # 🔵 PRD §5.2.1: ChangedFile は frozen=True で eq 比較成立。
    a = ChangedFile(
        abs_path=Path("/tmp/x.py").resolve(),
        rel_path="x.py",
        code="modified",
        symbol="M ",
    )
    b = ChangedFile(
        abs_path=Path("/tmp/x.py").resolve(),
        rel_path="x.py",
        code="modified",
        symbol="M ",
    )
    assert a == b
    # frozen=True: 属性更新で例外が出る。
    import dataclasses

    try:
        a.rel_path = "y.py"  # type: ignore[misc]
    except dataclasses.FrozenInstanceError:
        pass
    else:
        raise AssertionError("ChangedFile is not frozen")


def test_worktree_icons_are_exact_chars() -> None:
    # 🔵 PRD §5.2.3: アイコン定数は文字単位で完全一致。
    assert WORKTREE_ICON_MAIN == "\U0001f33f"  # 🌿
    assert WORKTREE_ICON_LINKED == "\U0001f334"  # 🌴


# 🔵 Task 002: get_worktree_kind の振る舞いを subprocess._run_git の
# monkeypatch で検証する。
def _make_completed(stdout: str, returncode: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=["git"], returncode=returncode, stdout=stdout, stderr=""
    )


def test_get_worktree_kind_returns_main_when_paths_match(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 --git-dir と --git-common-dir が同じパス → "main"。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        if args == ["rev-parse", "--git-dir"]:
            return _make_completed(".git\n")
        if args == ["rev-parse", "--git-common-dir"]:
            return _make_completed(".git\n")
        raise AssertionError(f"unexpected args: {args}")

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) == "main"


def test_get_worktree_kind_returns_linked_when_paths_differ(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 --git-dir が `.git/worktrees/foo` で --git-common-dir が `.git` のような
    # 食い違い → "linked"。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        if args == ["rev-parse", "--git-dir"]:
            return _make_completed(".git/worktrees/foo\n")
        if args == ["rev-parse", "--git-common-dir"]:
            return _make_completed(".git\n")
        raise AssertionError(f"unexpected args: {args}")

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) == "linked"


def test_get_worktree_kind_returns_none_when_not_a_git_repo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 returncode != 0 → None。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        return _make_completed("", returncode=128)

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) is None


def test_get_worktree_kind_returns_none_when_git_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 FileNotFoundError は伝播せず None を返す。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        raise FileNotFoundError("git not found")

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) is None


def test_get_worktree_kind_returns_none_when_stdout_empty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 stdout が空（改行のみ含む）→ None（防御的）。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        if args == ["rev-parse", "--git-dir"]:
            return _make_completed("\n")
        if args == ["rev-parse", "--git-common-dir"]:
            return _make_completed(".git\n")
        raise AssertionError(f"unexpected args: {args}")

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) is None


def test_get_worktree_kind_resolves_relative_against_cwd(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 実体ディレクトリ tmp_path を渡しても (cwd / out).resolve() が
    # 例外を投げず、同一相対パス → "main" 判定が成立する。
    def fake_run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess:
        return _make_completed(".git\n")

    monkeypatch.setattr(git_info_module, "_run_git", fake_run_git)
    assert get_worktree_kind(tmp_path) == "main"


# -----------------------------------------------------------------------------
# Task 003: list_changed_files 純粋関数のテスト
# -----------------------------------------------------------------------------


def _patch_status_map(
    monkeypatch: pytest.MonkeyPatch,
    mapping: dict[Path, str],
) -> None:
    # 🔵 get_status_map を差し替えるユーティリティ。
    # list_changed_files は status_map.py 内の get_status_map を参照するため、
    # submodule 側を直接書き換える必要がある。
    monkeypatch.setattr(
        _git_info_status_map,
        "get_status_map",
        lambda cwd: dict(mapping),
    )


def test_list_changed_files_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    # 🔵 PRD §5.3.2: get_status_map が空辞書 → 空 list。
    from aidd_fv.services.git_info import list_changed_files

    _patch_status_map(monkeypatch, {})
    root = Path("/tmp/repo").resolve()
    result = list_changed_files(root, root)
    assert result == []


def test_list_changed_files_single_modified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 PRD §5.3.2: 1 件 modified のとき期待形状の ChangedFile が返る。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    abs_path = root / "src" / "foo.py"
    _patch_status_map(monkeypatch, {abs_path: "modified"})

    result = list_changed_files(root, root)
    assert result == [
        ChangedFile(
            abs_path=abs_path,
            rel_path="src/foo.py",
            code="modified",
            symbol="M ",
        ),
    ]


def test_list_changed_files_all_six_status_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 PRD §5.3.2: 全 6 種類の StatusCode が期待 symbol で出力される。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    paths_codes: dict[Path, str] = {
        root / "a_modified.py": "modified",
        root / "b_staged.py": "staged",
        root / "c_deleted.py": "deleted",
        root / "d_renamed.py": "renamed",
        root / "e_untracked.py": "untracked",
        root / "f_conflict.py": "conflict",
    }
    _patch_status_map(monkeypatch, paths_codes)

    result = list_changed_files(root, root)
    by_rel = {c.rel_path: c for c in result}
    assert by_rel["a_modified.py"].symbol == "M "
    assert by_rel["a_modified.py"].code == "modified"
    assert by_rel["b_staged.py"].symbol == "A "
    assert by_rel["b_staged.py"].code == "staged"
    assert by_rel["c_deleted.py"].symbol == "D "
    assert by_rel["c_deleted.py"].code == "deleted"
    assert by_rel["d_renamed.py"].symbol == "R "
    assert by_rel["d_renamed.py"].code == "renamed"
    assert by_rel["e_untracked.py"].symbol == "??"
    assert by_rel["e_untracked.py"].code == "untracked"
    assert by_rel["f_conflict.py"].symbol == "UU"
    assert by_rel["f_conflict.py"].code == "conflict"
    assert len(result) == 6


def test_list_changed_files_skips_outside_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 PRD §5.3.2: root 配下にないパスはスキップされる。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    inside = root / "inside.py"
    outside = Path("/tmp/outside.py").resolve()
    _patch_status_map(
        monkeypatch,
        {inside: "modified", outside: "modified"},
    )

    result = list_changed_files(root, root)
    rel_paths = [c.rel_path for c in result]
    assert rel_paths == ["inside.py"]


def test_list_changed_files_sorted_ascending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 PRD §5.3.2: rel_path の昇順 (POSIX 文字列辞書順) でソートされる。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    _patch_status_map(
        monkeypatch,
        {
            root / "z.py": "modified",
            root / "a.py": "modified",
            root / "src" / "b.py": "modified",
        },
    )

    result = list_changed_files(root, root)
    rel_paths = [c.rel_path for c in result]
    assert rel_paths == ["a.py", "src/b.py", "z.py"]


def test_list_changed_files_uses_posix_separator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 PRD §5.3.2: rel_path は POSIX 形式 (`/` 区切り) で出力される。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    abs_path = root / "src" / "sub" / "deep.py"
    _patch_status_map(monkeypatch, {abs_path: "modified"})

    result = list_changed_files(root, root)
    assert len(result) == 1
    assert "\\" not in result[0].rel_path
    assert result[0].rel_path == "src/sub/deep.py"


# -----------------------------------------------------------------------------
# Bug regression: status_map のキーがディレクトリの場合の展開
# -----------------------------------------------------------------------------


def test_list_changed_files_expands_untracked_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Bug regression: porcelain は untracked dir を `?? newdir/` で
    # 1 行報告し、status_map のキーがディレクトリになる。list_changed_files
    # は配下ファイルへ展開し、それぞれに親 status を伝播する。
    from aidd_fv.services.git_info import list_changed_files

    root = tmp_path
    untracked_dir = root / "newdir"
    untracked_dir.mkdir()
    (untracked_dir / "a.txt").write_text("x")
    (untracked_dir / "b.txt").write_text("y")
    sub = untracked_dir / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("z")

    _patch_status_map(monkeypatch, {untracked_dir.resolve(): "untracked"})

    result = list_changed_files(root, root)
    rel_paths = sorted(c.rel_path for c in result)
    assert rel_paths == ["newdir/a.txt", "newdir/b.txt", "newdir/sub/c.txt"]
    for c in result:
        assert c.code == "untracked"
        assert c.symbol == "??"
        assert c.abs_path.is_file(), f"{c.abs_path} はファイルである必要がある"


def test_list_changed_files_dir_with_no_files_yields_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 空ディレクトリは表示対象から除外し、IsADirectoryError の発生源を絶つ。
    from aidd_fv.services.git_info import list_changed_files

    root = tmp_path
    empty = root / "empty"
    empty.mkdir()
    _patch_status_map(monkeypatch, {empty.resolve(): "untracked"})

    result = list_changed_files(root, root)
    assert result == []


def test_list_changed_files_does_not_follow_symlinks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 シンボリックリンクは辿らない (循環防止)。
    from aidd_fv.services.git_info import list_changed_files

    root = tmp_path
    untracked_dir = root / "newdir"
    untracked_dir.mkdir()
    (untracked_dir / "real.txt").write_text("x")
    target_outside = tmp_path / "outside"
    target_outside.mkdir()
    (target_outside / "should_not_appear.txt").write_text("y")
    try:
        (untracked_dir / "link").symlink_to(target_outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink を作成できない環境")

    _patch_status_map(monkeypatch, {untracked_dir.resolve(): "untracked"})

    result = list_changed_files(root, root)
    rel_paths = sorted(c.rel_path for c in result)
    # link 経由で見える should_not_appear.txt は含まれない。
    assert rel_paths == ["newdir/real.txt"]


def test_list_changed_files_keeps_existing_file_entries_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 既存挙動 (ファイルパスはそのまま 1 件) は不変であることを再確認。
    from aidd_fv.services.git_info import list_changed_files

    root = Path("/tmp/repo").resolve()
    file_path = root / "src" / "foo.py"
    _patch_status_map(monkeypatch, {file_path: "modified"})
    result = list_changed_files(root, root)
    assert len(result) == 1
    assert result[0].rel_path == "src/foo.py"
    assert result[0].abs_path == file_path


# STATUS_CODE_COLOR
# 🔵 PRD §5.2: ステータス記号の色 + bold フラグ。tui_app.tcss:78-83 と一致。


def test_status_code_color_keys_match_status_display_symbol() -> None:
    # 🔵 PRD §5.2: STATUS_CODE_COLOR のキー集合は STATUS_DISPLAY_SYMBOL と完全一致。
    from aidd_fv.services.git_info import STATUS_CODE_COLOR

    assert set(STATUS_CODE_COLOR.keys()) == set(STATUS_DISPLAY_SYMBOL.keys())


def test_status_code_color_values_are_color_bool_tuples() -> None:
    # 🔵 全値が (str, bool) で、color が `#` で始まる 7 文字 HEX。
    from aidd_fv.services.git_info import STATUS_CODE_COLOR

    for code, value in STATUS_CODE_COLOR.items():
        assert isinstance(value, tuple), f"{code}: tuple ではない"
        assert len(value) == 2, f"{code}: 2-tuple ではない"
        color, bold = value
        assert isinstance(color, str), f"{code}: color が str ではない"
        assert isinstance(bold, bool), f"{code}: bold が bool ではない"
        assert color.startswith("#"), f"{code}: HEX が `#` で始まらない"
        assert len(color) == 7, f"{code}: HEX が 7 文字ではない"


def test_status_code_color_conflict_is_bold() -> None:
    # 🔵 conflict だけ bold=True。
    from aidd_fv.services.git_info import STATUS_CODE_COLOR

    assert STATUS_CODE_COLOR["conflict"][1] is True


def test_status_code_color_exact_values() -> None:
    # 🔵 tui_app.tcss:78-83 の HEX と完全一致。
    from aidd_fv.services.git_info import STATUS_CODE_COLOR

    assert STATUS_CODE_COLOR["modified"] == ("#F9E2AF", False)
    assert STATUS_CODE_COLOR["staged"] == ("#89B4FA", False)
    assert STATUS_CODE_COLOR["deleted"] == ("#F38BA8", False)
    assert STATUS_CODE_COLOR["renamed"] == ("#CBA6F7", False)
    assert STATUS_CODE_COLOR["untracked"] == ("#A6E3A1", False)
    assert STATUS_CODE_COLOR["conflict"] == ("#EBA0AC", True)
