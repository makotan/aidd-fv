"""TASK-009: FileViewPane × AnnotatedTextArea integration tests.

🔵 PRD §5.3 / FR-6 / NFR-004:
- load_file / save 経路で get_changed_lines を呼び、changed_lines を更新する。
- FileTooLarge / Binary / 例外時は空辞書フォールバック。
- save 失敗時は changed_lines を更新せず Saved も発火しない。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import (
    BinaryFileError,
    FileTooLargeError,
)
from tests.test_file_view_pane import FakeFileIO, _make_content


async def test_text_area_is_annotated_text_area(tmp_path: Path) -> None:
    """🔵 #text-area が AnnotatedTextArea インスタンスであること。"""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert isinstance(ta, AnnotatedTextArea)


async def test_load_file_applies_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 git 管理下ファイルを load → changed_lines に get_changed_lines の結果反映。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    expected = {1: "added", 3: "modified"}

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        return dict(expected)

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == expected


async def test_non_git_directory_yields_empty_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 非 git ディレクトリ → changed_lines == {}。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        return {}

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == {}


async def test_file_too_large_clears_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 FileTooLarge → changed_lines == {} かつ既存メッセージ維持。"""
    target = tmp_path / "big.bin"
    target.write_text("x")
    fio = FakeFileIO(read_error=FileTooLargeError(target, 9999999))

    called: list[Path] = []

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        called.append(path)
        return {1: "added"}  # 仮に呼ばれても安全側 → そもそも呼ばれてはいけない

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert "too large" in ta.text.lower()
        assert ta.changed_lines == {}
        # _loaded is None のため get_changed_lines は呼ばれない。
        assert called == []


async def test_binary_file_clears_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 バイナリ → changed_lines == {} かつ既存メッセージ維持。"""
    target = tmp_path / "bin.dat"
    target.write_text("x")
    fio = FakeFileIO(read_error=BinaryFileError(target))

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        return {1: "added"}

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert "binary" in ta.text.lower()
        assert ta.changed_lines == {}


async def test_get_changed_lines_exception_falls_back_to_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 NFR-004: 例外時は空辞書フォールバックで UI を壊さない。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        raise RuntimeError("boom")

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == {}


async def test_dirty_edit_keeps_changed_lines_until_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 編集 dirty 状態でも load 時の changed_lines は維持される (再計算しない)。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    call_log: list[str] = []

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        call_log.append("call")
        return {1: "modified"}

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        before = dict(ta.changed_lines)
        # 編集して dirty にする
        ta.text = "hello world"
        await pilot.pause()
        assert pane.dirty is True
        # 編集だけでは get_changed_lines は再呼出されず、changed_lines も変わらない。
        assert ta.changed_lines == before
        assert call_log.count("call") == 1


async def test_save_triggers_recompute_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 save 成功後に _recompute_changed_lines が呼ばれる。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    sequence: list[dict[int, str]] = [
        {1: "modified"},  # load 時
        {2: "added"},  # save 時
    ]
    call_log: list[int] = []

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        idx = len(call_log)
        call_log.append(idx)
        if idx < len(sequence):
            return dict(sequence[idx])
        return dict(sequence[-1])

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == {1: "modified"}
        ta.text = "edited"
        await pilot.pause()
        pane.save()
        await pilot.pause()
        assert ta.changed_lines == {2: "added"}
        assert len(call_log) == 2


async def test_save_failure_does_not_recompute_changed_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 save 失敗 (write_text 例外) → changed_lines 更新されず Saved 発火しない。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "hello")},
        write_error=OSError("disk full"),
    )

    sequence: list[dict[int, str]] = [
        {1: "modified"},  # load 時のみ呼ばれる想定
        {99: "added"},  # 万一 save 経由で呼ばれたら検知できる
    ]
    call_log: list[int] = []

    def fake_get_changed_lines(cwd: Path, path: Path) -> dict[int, str]:
        idx = len(call_log)
        call_log.append(idx)
        if idx < len(sequence):
            return dict(sequence[idx])
        return dict(sequence[-1])

    monkeypatch.setattr(
        "aidd_fv.commands.widgets.file_view_pane.get_changed_lines",
        fake_get_changed_lines,
    )

    saved_received: list[bool] = []
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        orig_post = pane.post_message

        def spy(message: object) -> bool:
            if isinstance(message, FileViewPane.Saved):
                saved_received.append(True)
            return orig_post(message)

        pane.post_message = spy  # type: ignore[method-assign]

        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == {1: "modified"}
        ta.text = "edited"
        await pilot.pause()
        pane.save()
        await pilot.pause()
        # 書込失敗のため Saved も changed_lines 再計算も発火しない。
        assert saved_received == []
        assert ta.changed_lines == {1: "modified"}
        assert len(call_log) == 1
