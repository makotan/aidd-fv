"""tui_ai_context モジュールの unit test.

build_file_context / build_diff_context が TuiApp から self 依存を切り離した
純粋関数として正しく振る舞うことを担保する。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_tsumiki.commands.tui_ai_context import (
    FILE_EXCERPT_MAX_LINES,
    build_diff_context,
    build_file_context,
)
from agent_tsumiki.services.ai_agent import FileContext
from agent_tsumiki.services.file_io import (
    BinaryFileError,
    FileContent,
    FileTooLargeError,
)


# -------------------- fakes --------------------


class _FakeFileIO:
    """FileIOService Protocol を満たす最小スタブ."""

    def __init__(self, content: str) -> None:
        self._content = content

    def read_text(self, path: Path) -> FileContent:
        return FileContent(
            path=path,
            content=self._content,
            newline="\n",
            size=len(self._content.encode("utf-8")),
            language_hint=None,
        )

    def write_text(  # pragma: no cover - 未使用
        self, path: Path, content: str, newline: str
    ) -> None:
        raise NotImplementedError

    def launch_editor(self, path: Path) -> int:  # pragma: no cover - 未使用
        raise NotImplementedError


class _RaisingFileIO:
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    def read_text(self, path: Path) -> FileContent:
        raise self._exc

    def write_text(  # pragma: no cover - 未使用
        self, path: Path, content: str, newline: str
    ) -> None:
        raise NotImplementedError

    def launch_editor(self, path: Path) -> int:  # pragma: no cover - 未使用
        raise NotImplementedError


class _FakeGit:
    """GitInfoService Protocol を get_diff のみ満たす最小スタブ."""

    def __init__(self, diff: str = "", exc: Exception | None = None) -> None:
        self._diff = diff
        self._exc = exc
        self.calls: list[tuple[Path, Path]] = []

    def get_status_map(self, cwd: Path):  # pragma: no cover - 未使用
        return {}

    def get_diff(self, cwd: Path, path: Path) -> str:
        self.calls.append((cwd, path))
        if self._exc is not None:
            raise self._exc
        return self._diff


# -------------------- build_file_context --------------------


def test_build_file_context_returns_none_when_path_is_none() -> None:
    fio = _FakeFileIO("hello")
    assert build_file_context(None, fio) is None


def test_build_file_context_returns_filecontext_for_text(tmp_path: Path) -> None:
    target = tmp_path / "foo.py"
    target.write_text("print('hello')\n")
    fio = _FakeFileIO("print('hello')")
    ctx = build_file_context(target, fio)
    assert isinstance(ctx, FileContext)
    assert ctx.path == str(target)
    assert ctx.content_excerpt == "print('hello')"


def test_build_file_context_returns_none_on_too_large(tmp_path: Path) -> None:
    target = tmp_path / "big.txt"
    fio = _RaisingFileIO(FileTooLargeError(target, 10**9))
    assert build_file_context(target, fio) is None


def test_build_file_context_returns_none_on_binary(tmp_path: Path) -> None:
    target = tmp_path / "bin.dat"
    fio = _RaisingFileIO(BinaryFileError(target))
    assert build_file_context(target, fio) is None


def test_build_file_context_truncates_to_max_lines(tmp_path: Path) -> None:
    total_lines = FILE_EXCERPT_MAX_LINES + 50
    body = "\n".join(f"line{i}" for i in range(total_lines))
    fio = _FakeFileIO(body)
    target = tmp_path / "long.txt"
    ctx = build_file_context(target, fio)
    assert ctx is not None
    excerpt_lines = ctx.content_excerpt.splitlines()
    assert len(excerpt_lines) == FILE_EXCERPT_MAX_LINES
    assert excerpt_lines[0] == "line0"
    assert excerpt_lines[-1] == f"line{FILE_EXCERPT_MAX_LINES - 1}"


# -------------------- build_diff_context --------------------


def test_build_diff_context_uses_root_when_path_is_none(tmp_path: Path) -> None:
    git = _FakeGit(diff="")
    result = build_diff_context(None, tmp_path, git, diff_max_lines=100)
    assert result == ""
    assert git.calls == [(tmp_path, tmp_path)]


def test_build_diff_context_returns_none_on_exception(tmp_path: Path) -> None:
    git = _FakeGit(exc=RuntimeError("boom"))
    result = build_diff_context(tmp_path / "f.py", tmp_path, git, diff_max_lines=100)
    assert result is None


def test_build_diff_context_returns_empty_string_for_empty_diff(tmp_path: Path) -> None:
    git = _FakeGit(diff="")
    result = build_diff_context(tmp_path / "f.py", tmp_path, git, diff_max_lines=100)
    assert result == ""


def test_build_diff_context_truncates_to_max_lines(tmp_path: Path) -> None:
    diff_lines = [f"+ line{i}" for i in range(50)]
    git = _FakeGit(diff="\n".join(diff_lines))
    result = build_diff_context(tmp_path / "f.py", tmp_path, git, diff_max_lines=10)
    assert result is not None
    out_lines = result.splitlines()
    assert len(out_lines) == 10
    assert out_lines[0] == "+ line0"
    assert out_lines[-1] == "+ line9"


def test_build_diff_context_passes_current_path_to_git(tmp_path: Path) -> None:
    target = tmp_path / "x.py"
    git = _FakeGit(diff="some diff")
    build_diff_context(target, tmp_path, git, diff_max_lines=100)
    assert git.calls == [(tmp_path, target)]


@pytest.mark.parametrize("max_lines,expected", [(1, 1), (5, 5), (1000, 50)])
def test_build_diff_context_max_lines_param(
    tmp_path: Path, max_lines: int, expected: int
) -> None:
    diff_lines = [f"@@ {i}" for i in range(50)]
    git = _FakeGit(diff="\n".join(diff_lines))
    result = build_diff_context(
        tmp_path / "f.py", tmp_path, git, diff_max_lines=max_lines
    )
    assert result is not None
    assert len(result.splitlines()) == expected
