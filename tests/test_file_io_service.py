"""Tests for services/file_io."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from aidd_fv.services.file_io import (
    MAX_FILE_SIZE_BYTES,
    BinaryFileError,
    EditorLaunchError,
    FileTooLargeError,
    detect_language_hint,
    launch_editor,
    read_text,
    write_text,
)


def test_read_text_lf(tmp_path: Path) -> None:
    p = tmp_path / "lf.txt"
    p.write_bytes(b"a\nb\nc\n")
    fc = read_text(p)
    assert fc.content == "a\nb\nc\n"
    assert fc.newline == "\n"
    assert fc.size == 6


def test_read_text_crlf(tmp_path: Path) -> None:
    p = tmp_path / "crlf.txt"
    p.write_bytes(b"a\r\nb\r\n")
    fc = read_text(p)
    assert fc.newline == "\r\n"


def test_read_text_cr(tmp_path: Path) -> None:
    p = tmp_path / "cr.txt"
    p.write_bytes(b"a\rb\rc")
    fc = read_text(p)
    assert fc.newline == "\r"


def test_read_text_no_newline(tmp_path: Path) -> None:
    p = tmp_path / "none.txt"
    p.write_bytes(b"abc")
    fc = read_text(p)
    assert fc.newline == ""


def test_round_trip_crlf(tmp_path: Path) -> None:
    p = tmp_path / "rt.txt"
    original = b"alpha\r\nbeta\r\n"
    p.write_bytes(original)
    fc = read_text(p)
    out = tmp_path / "rt_out.txt"
    write_text(out, fc.content, newline=fc.newline)
    assert out.read_bytes() == original


def test_too_large(tmp_path: Path) -> None:
    p = tmp_path / "big.txt"
    p.write_bytes(b"a" * (MAX_FILE_SIZE_BYTES + 1))
    with pytest.raises(FileTooLargeError):
        read_text(p)


def test_exactly_max_size(tmp_path: Path) -> None:
    p = tmp_path / "max.txt"
    p.write_bytes(b"a" * MAX_FILE_SIZE_BYTES)
    fc = read_text(p)
    assert fc.size == MAX_FILE_SIZE_BYTES


def test_shift_jis_binary_error(tmp_path: Path) -> None:
    p = tmp_path / "sjis.txt"
    p.write_bytes("こんにちは".encode("shift_jis"))
    with pytest.raises(BinaryFileError):
        read_text(p)


def test_png_binary_error(tmp_path: Path) -> None:
    p = tmp_path / "x.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x00")
    with pytest.raises(BinaryFileError):
        read_text(p)


def test_launch_editor_uses_argv_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EDITOR", "myeditor")
    p = tmp_path / "x.txt"
    p.write_text("hi")
    with patch("aidd_fv.services.file_io.subprocess.run") as run:
        run.return_value.returncode = 0
        launch_editor(p)
        run.assert_called_once()
        args, kwargs = run.call_args
        assert args[0] == ["myeditor", str(p)]
        assert kwargs.get("shell", False) is False


def test_launch_editor_no_shell_injection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    malicious = "echo HACK; touch /tmp/should_not_exist"
    monkeypatch.setenv("EDITOR", malicious)
    p = tmp_path / "x.txt"
    p.write_text("hi")
    with patch("aidd_fv.services.file_io.subprocess.run") as run:
        run.return_value.returncode = 0
        launch_editor(p)
        argv = run.call_args[0][0]
        assert argv[0] == malicious
        assert len(argv) == 2


def test_launch_editor_default_vi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("EDITOR", raising=False)
    p = tmp_path / "x.txt"
    p.write_text("hi")
    with patch("aidd_fv.services.file_io.subprocess.run") as run:
        run.return_value.returncode = 0
        launch_editor(p)
        argv = run.call_args[0][0]
        assert argv[0] == "vi"


def test_launch_editor_nonzero_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EDITOR", "myeditor")
    p = tmp_path / "x.txt"
    p.write_text("hi")
    with patch("aidd_fv.services.file_io.subprocess.run") as run:
        run.return_value.returncode = 1
        with pytest.raises(EditorLaunchError):
            launch_editor(p)


def test_detect_language_hint_python() -> None:
    assert detect_language_hint(Path("a.py")) == "python"


def test_detect_language_hint_unknown() -> None:
    assert detect_language_hint(Path("a.xyz")) is None


def test_detect_language_hint_basic_set() -> None:
    cases = {
        "x.ts": "typescript",
        "x.js": "javascript",
        "x.md": "markdown",
        "x.json": "json",
        "x.toml": "toml",
        "x.go": "go",
        "x.rs": "rust",
    }
    for name, lang in cases.items():
        assert detect_language_hint(Path(name)) == lang


def test_detect_language_hint_sh_returns_bash() -> None:
    # 🔵 PRD FR-3: ".sh" は textual 表記の "bash" を返す ("shell" ではない)
    assert detect_language_hint(Path("a.sh")) == "bash"


def test_detect_language_hint_bash_returns_bash() -> None:
    # 🔵 PRD FR-3: ".bash" 新規追加
    assert detect_language_hint(Path("a.bash")) == "bash"


def test_detect_language_hint_cjs_returns_javascript() -> None:
    # 🔵 PRD FR-3: ".cjs" 新規追加
    assert detect_language_hint(Path("a.cjs")) == "javascript"


def test_detect_language_hint_mjs_returns_javascript() -> None:
    # 🔵 PRD FR-3: ".mjs" 新規追加
    assert detect_language_hint(Path("a.mjs")) == "javascript"


def test_detect_language_hint_uppercase_sh() -> None:
    # 🔵 既存挙動: path.suffix.lower() 経由で大文字拡張子も解決
    assert detect_language_hint(Path("A.SH")) == "bash"


def test_detect_language_hint_existing_mappings_regression() -> None:
    # 🔵 回帰: 既存マッピングが破壊されていない
    cases = {
        "x.py": "python",
        "x.tsx": "typescript",
        "x.jsx": "javascript",
        "x.rb": "ruby",
        "x.yaml": "yaml",
        "x.yml": "yaml",
        "x.sql": "sql",
        "x.html": "html",
        "x.css": "css",
    }
    for name, lang in cases.items():
        assert detect_language_hint(Path(name)) == lang
