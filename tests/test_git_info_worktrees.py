"""Tests for services/git_info.list_worktrees.

🔵 PRD FR-02: `git worktree list --porcelain` 出力をパースして全 worktree
（bare 除外）を返す純粋関数の網羅的テスト。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from aidd_fv.services.git_info import (
    DETACHED_MARKER,
    Worktree,
    list_worktrees,
)


def _make_fake_run(
    porcelain: str,
    common_dir: str,
    *,
    is_inside: bool = True,
) -> object:
    """`_run_git` を擬装するヘルパー。

    rev-parse --is-inside-work-tree → returncode 0/1
    rev-parse --git-common-dir       → common_dir
    worktree list --porcelain        → porcelain
    """

    def _fake(
        cmd: list[str], *args: object, **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        # cmd = ["git", ...args]
        sub = cmd[1:]
        if sub[:2] == ["rev-parse", "--is-inside-work-tree"]:
            rc = 0 if is_inside else 1
            return subprocess.CompletedProcess(cmd, rc, stdout="true\n", stderr="")
        if sub[:2] == ["rev-parse", "--git-common-dir"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=common_dir + "\n", stderr=""
            )
        if sub[:2] == ["worktree", "list"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=porcelain, stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    return _fake


def test_main_only_returns_single_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main_path = tmp_path / "repo"
    main_path.mkdir()
    common_dir = str(main_path / ".git")
    porcelain = (
        f"worktree {main_path}\nHEAD abcdef1234567890\nbranch refs/heads/main\n\n"
    )
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run(porcelain, common_dir),
    )
    result = list_worktrees(main_path)
    assert len(result) == 1
    wt = result[0]
    assert isinstance(wt, Worktree)
    assert wt.path == main_path.resolve()
    assert wt.branch == "main"
    assert wt.is_detached is False
    assert wt.is_main is True


def test_main_plus_linked_sorted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main_path = tmp_path / "repo"
    feat_path = tmp_path / "repo-feat"
    bug_path = tmp_path / "repo-bug"
    for p in (main_path, feat_path, bug_path):
        p.mkdir()
    common_dir = str(main_path / ".git")
    # linked の path 昇順を検証するため、porcelain では feat -> bug の順で渡す。
    porcelain = (
        f"worktree {main_path}\n"
        "HEAD aaaaaaaaaa\n"
        "branch refs/heads/main\n"
        "\n"
        f"worktree {feat_path}\n"
        "HEAD bbbbbbbbbb\n"
        "branch refs/heads/feature/login\n"
        "\n"
        f"worktree {bug_path}\n"
        "HEAD cccccccccc\n"
        "branch refs/heads/bugfix\n"
        "\n"
    )
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run(porcelain, common_dir),
    )
    result = list_worktrees(main_path)
    assert len(result) == 3
    # main 先頭。
    assert result[0].path == main_path.resolve()
    assert result[0].is_main is True
    # 残り 2 件は path 昇順 → repo-bug, repo-feat。
    assert result[1].path == bug_path.resolve()
    assert result[2].path == feat_path.resolve()
    assert all(not w.is_main for w in result[1:])
    assert result[1].branch == "bugfix"
    assert result[2].branch == "feature/login"


def test_detached_head_marks_is_detached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main_path = tmp_path / "repo"
    detach_path = tmp_path / "repo-detach"
    main_path.mkdir()
    detach_path.mkdir()
    common_dir = str(main_path / ".git")
    porcelain = (
        f"worktree {main_path}\n"
        "HEAD aaaaaaa\n"
        "branch refs/heads/main\n"
        "\n"
        f"worktree {detach_path}\n"
        "HEAD 7777777deadbeef\n"
        "detached\n"
        "\n"
    )
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run(porcelain, common_dir),
    )
    result = list_worktrees(main_path)
    assert len(result) == 2
    detached = next(w for w in result if w.path == detach_path.resolve())
    assert detached.is_detached is True
    assert detached.branch == DETACHED_MARKER
    assert detached.is_main is False
    assert detached.head == "7777777deadbeef"


def test_bare_worktree_excluded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main_path = tmp_path / "repo"
    bare_path = tmp_path / "repo-bare"
    main_path.mkdir()
    bare_path.mkdir()
    common_dir = str(main_path / ".git")
    porcelain = (
        f"worktree {bare_path}\n"
        "bare\n"
        "\n"
        f"worktree {main_path}\n"
        "HEAD aaaaaaa\n"
        "branch refs/heads/main\n"
        "\n"
    )
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run(porcelain, common_dir),
    )
    result = list_worktrees(main_path)
    assert len(result) == 1
    assert result[0].path == main_path.resolve()
    # bare worktree は含まれない。
    assert all(w.path != bare_path.resolve() for w in result)


def test_non_git_returns_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run("", str(tmp_path / ".git"), is_inside=False),
    )
    assert list_worktrees(tmp_path) == []


def test_git_binary_missing_returns_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("git not found")

    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _raise,
    )
    assert list_worktrees(tmp_path) == []


def test_porcelain_empty_returns_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main_path = tmp_path / "repo"
    main_path.mkdir()
    common_dir = str(main_path / ".git")
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run("", common_dir),
    )
    assert list_worktrees(main_path) == []


def test_sort_order_main_first_then_path_asc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # main を最後の porcelain ブロックで返しても、ソート結果では先頭になる。
    main_path = tmp_path / "z-main-repo"
    a_path = tmp_path / "a-linked"
    m_path = tmp_path / "m-linked"
    for p in (main_path, a_path, m_path):
        p.mkdir()
    common_dir = str(main_path / ".git")
    porcelain = (
        f"worktree {a_path}\n"
        "HEAD aaa\n"
        "branch refs/heads/a\n"
        "\n"
        f"worktree {m_path}\n"
        "HEAD bbb\n"
        "branch refs/heads/m\n"
        "\n"
        f"worktree {main_path}\n"
        "HEAD ccc\n"
        "branch refs/heads/main\n"
        "\n"
    )
    monkeypatch.setattr(
        "aidd_fv.services.git_info.subprocess.run",
        _make_fake_run(porcelain, common_dir),
    )
    result = list_worktrees(main_path)
    assert [w.path for w in result] == [
        main_path.resolve(),
        a_path.resolve(),
        m_path.resolve(),
    ]
    assert result[0].is_main is True
    assert result[1].is_main is False
    assert result[2].is_main is False


def test_common_dir_failure_falls_back_to_first_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🟡 --git-common-dir が失敗した場合、porcelain 1 件目を main にフォールバック。
    main_path = tmp_path / "repo"
    feat_path = tmp_path / "repo-feat"
    main_path.mkdir()
    feat_path.mkdir()
    porcelain = (
        f"worktree {main_path}\n"
        "HEAD aaaaaaa\n"
        "branch refs/heads/main\n"
        "\n"
        f"worktree {feat_path}\n"
        "HEAD bbbbbbb\n"
        "branch refs/heads/feat\n"
        "\n"
    )

    def _fake(
        cmd: list[str], *args: object, **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        sub = cmd[1:]
        if sub[:2] == ["rev-parse", "--is-inside-work-tree"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="true\n", stderr="")
        if sub[:2] == ["rev-parse", "--git-common-dir"]:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="err")
        if sub[:2] == ["worktree", "list"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=porcelain, stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr("aidd_fv.services.git_info.subprocess.run", _fake)
    result = list_worktrees(main_path)
    assert len(result) == 2
    assert result[0].path == main_path.resolve()
    assert result[0].is_main is True
    assert result[1].is_main is False
