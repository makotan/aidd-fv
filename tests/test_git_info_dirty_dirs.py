"""Tests for ``compute_dirty_dirs`` pure helper in ``services.git_info``."""

from __future__ import annotations

from pathlib import Path

from agent_tsumiki.services.git_info import StatusCode, compute_dirty_dirs


def _make_root(tmp_path: Path) -> Path:
    root = (tmp_path / "root").resolve()
    root.mkdir()
    return root


def test_single_file_returns_intermediate_ancestors(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    target = (root / "a" / "b" / "c.txt").resolve()
    status_map: dict[Path, StatusCode] = {target: "modified"}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == {root / "a", root / "a" / "b"}


def test_root_itself_is_not_included(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    target = (root / "a" / "b" / "c.txt").resolve()
    status_map: dict[Path, StatusCode] = {target: "untracked"}

    result = compute_dirty_dirs(status_map, root=root)

    assert root not in result


def test_file_directly_under_root_returns_empty(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    target = (root / "c.txt").resolve()
    status_map: dict[Path, StatusCode] = {target: "modified"}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == set()


def test_multiple_files_with_common_ancestor_are_deduplicated(
    tmp_path: Path,
) -> None:
    root = _make_root(tmp_path)
    p1 = (root / "a" / "b" / "c.txt").resolve()
    p2 = (root / "a" / "b" / "d.txt").resolve()
    status_map: dict[Path, StatusCode] = {p1: "modified", p2: "staged"}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == {root / "a", root / "a" / "b"}


def test_sibling_directories_both_appear(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    p1 = (root / "a" / "x.txt").resolve()
    p2 = (root / "b" / "y.txt").resolve()
    status_map: dict[Path, StatusCode] = {p1: "modified", p2: "untracked"}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == {root / "a", root / "b"}


def test_empty_status_map_returns_empty_set(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    status_map: dict[Path, StatusCode] = {}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == set()


def test_path_outside_root_is_skipped(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    outside = (tmp_path / "outside" / "z.txt").resolve()
    status_map: dict[Path, StatusCode] = {outside: "modified"}

    result = compute_dirty_dirs(status_map, root=root)

    assert result == set()


def test_path_outside_root_does_not_pollute_other_entries(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    inside = (root / "a" / "b" / "c.txt").resolve()
    outside = (tmp_path / "outside" / "z.txt").resolve()
    status_map: dict[Path, StatusCode] = {
        inside: "modified",
        outside: "untracked",
    }

    result = compute_dirty_dirs(status_map, root=root)

    assert result == {root / "a", root / "a" / "b"}


def test_status_code_value_does_not_affect_result(tmp_path: Path) -> None:
    root = _make_root(tmp_path)
    target = (root / "a" / "b" / "c.txt").resolve()

    codes: list[StatusCode] = [
        "untracked",
        "modified",
        "staged",
        "deleted",
        "renamed",
        "conflict",
    ]
    expected = {root / "a", root / "a" / "b"}
    for code in codes:
        result = compute_dirty_dirs({target: code}, root=root)
        assert result == expected, f"failed for code={code}"
