"""Pure function unit tests for truncate_path_left / _format_relative_path.

🔵 Plan: view-diff-header-bar / Task 001 (Red).

`truncate_path_left` は左側を ellipsis で省略して max_width に収めるユーティリティ。
`_format_relative_path` は cwd 配下のパスを相対表示し、配下でない場合は絶対パスへ
フォールバックする helper。両方とも Pilot 不要の pure function として
`src/aidd_fv/commands/widgets/file_view_pane.py` のモジュールトップに配置される
契約を pin する。

注: Task 001 では実装は存在しないため、本ファイルの import は ImportError で
失敗する想定 (Red)。Task 002 以降の Green 化で通る。
"""

from __future__ import annotations

from pathlib import Path

from aidd_fv.commands.widgets.file_view_pane import (
    _format_relative_path,
    truncate_path_left,
)

# ---------------------------------------------------------------------------
# truncate_path_left


def test_truncate_path_left_short_returns_as_is() -> None:
    """🔵 max_width 以下の文字列はそのまま返す。"""
    assert truncate_path_left("a/b/c.py", 20) == "a/b/c.py"


def test_truncate_path_left_long_path_truncates_left() -> None:
    """🔵 長いパスは左側を `...` で省略し、末尾 (basename) を残す。"""
    text = "src/aidd_fv/commands/widgets/file_view_pane.py"
    result = truncate_path_left(text, 25)
    assert len(result) <= 25, (
        f"result length {len(result)} should be <= max_width 25 (got {result!r})"
    )
    assert result.startswith("..."), (
        f"result should start with ellipsis '...', got {result!r}"
    )
    assert "file_view_pane.py" in result, (
        f"result should contain basename 'file_view_pane.py', got {result!r}"
    )


def test_truncate_path_left_max_width_equals_ellipsis_width() -> None:
    """🔵 max_width == len(ellipsis) のときは ellipsis を入れず末尾切詰。"""
    assert truncate_path_left("abcdef", 3) == "def"


def test_truncate_path_left_max_width_less_than_ellipsis_width() -> None:
    """🔵 max_width < len(ellipsis) のときも末尾切詰でフォールバック。"""
    assert truncate_path_left("abcdef", 2) == "ef"


def test_truncate_path_left_empty_string() -> None:
    """🔵 空文字は max_width にかかわらず空のまま。"""
    assert truncate_path_left("", 10) == ""


def test_truncate_path_left_max_width_zero() -> None:
    """🔵 max_width == 0 は空文字を返す。"""
    assert truncate_path_left("abc", 0) == ""


def test_truncate_path_left_max_width_negative() -> None:
    """🔵 max_width が負の値も空文字を返す (defensive)。"""
    assert truncate_path_left("abc", -1) == ""


def test_truncate_path_left_custom_ellipsis_single_char() -> None:
    """🔵 ellipsis を 1 文字 (`…`) にカスタマイズしたケース。"""
    assert truncate_path_left("abcdefg", 5, ellipsis="…") == "…defg"


# ---------------------------------------------------------------------------
# _format_relative_path


def test_format_relative_path_none_returns_empty() -> None:
    """🔵 current が None なら空文字。"""
    assert _format_relative_path(None, Path("/tmp")) == ""


def test_format_relative_path_inside_cwd_returns_relative() -> None:
    """🔵 cwd 配下のパスは相対表現で返す。"""
    assert _format_relative_path(Path("/tmp/foo.txt"), Path("/tmp")) == "foo.txt"


def test_format_relative_path_subdir_inside_cwd() -> None:
    """🔵 サブディレクトリ配下も相対表現で返す (OS 区切りでの相対パス)。"""
    expected = str(Path("sub/bar.py"))
    assert _format_relative_path(Path("/tmp/sub/bar.py"), Path("/tmp")) == expected


def test_format_relative_path_outside_cwd_falls_back_to_absolute() -> None:
    """🔴 cwd 外のパスは ValueError → 絶対パスフォールバック。"""
    other = Path("/other/x.py")
    assert _format_relative_path(other, Path("/tmp")) == str(other)
