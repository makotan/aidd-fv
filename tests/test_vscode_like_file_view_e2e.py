"""TASK-010: VSCode-like FileView E2E smoke tests.

🔵 PRD §7.2 / §7.3 受入基準:
- TypeScript / Ruby のハイライト言語が拡張子で自動セットされる
- git diff の結果が gutter マーカー (changed_lines) に反映される
- save 成功後に changed_lines が再計算される
- 非 git ディレクトリでも例外なく changed_lines == {} になる

Pilot ベースで TuiApp を起動し、FileViewPane.load_file / save を直接呼ぶ
統合スモーク。tree-sitter wheel が無い環境を考慮し importorskip で守る。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.file_view_pane import FileViewPane


def _tree_sitter_language_usable(lang_name: str) -> bool:
    """🔵 tree-sitter wheel と textual の API 互換性をプローブする.

    TASK-001 で AnnotatedTextArea は tree-sitter-* の PyCapsule を
    ``tree_sitter.Language`` インスタンスにラップしてから
    ``register_language`` する経路に修正済みのため、通常の開発環境では
    本ヘルパは True を返す。それでも下記要因で失敗しうるケースが残るため
    実効プローブ (AnnotatedTextArea 生成 → language 代入) を維持する:

    - tree-sitter wheel ABI が著しく旧く Language ラップが両シグネチャで
      失敗する (TypeError)
    - textual 側の SyntaxAwareDocument が Parser 実体化時に拒否する
    - highlights.scm の読み込み失敗 (パッケージリソース欠落)

    失敗時は False を返してテストを skip する (NFR-005: plain text
    fallback でも他テストは進行する)。
    """
    try:
        ta = AnnotatedTextArea("")
        if lang_name not in set(ta.available_languages):
            return False
        ta.language = lang_name
    except Exception:
        return False
    return True


def _git_env() -> dict[str, str]:
    """🔵 グローバル / システム設定の影響を排除し、author/committer を固定する."""
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _run_git(cwd: Path, args: list[str]) -> None:
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        env=_git_env(),
    )


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path/xdg に隔離し、config.yaml の影響を排除."""
    xdg = tmp_path / "xdg"
    xdg.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    return xdg


@pytest.fixture
def git_repo_with_modified_file(tmp_path: Path) -> Path:
    """🔵 git init + sample.txt 初期コミット → 末尾 1 行を unstaged 追加した状態.

    .txt にしているのは tree-sitter の wheel ABI 不一致による Parser 例外を
    避けるため (本テストは syntax highlight ではなく diff マーカーが対象)。
    """
    _run_git(tmp_path, ["init", "-b", "main"])
    target = tmp_path / "sample.txt"
    target.write_text("alpha\nbravo\n", encoding="utf-8")
    _run_git(tmp_path, ["add", "sample.txt"])
    _run_git(tmp_path, ["commit", "-m", "init"])
    # 🔵 末尾に 1 行追加 (unstaged) → 行 3 が "added" として検出される想定。
    target.write_text("alpha\nbravo\ncharlie\n", encoding="utf-8")
    return tmp_path


async def test_typescript_file_gets_syntax_highlight(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 PRD FR-2: .ts ファイル load → text_area.language == 'typescript'."""
    pytest.importorskip("tree_sitter_typescript")
    if not _tree_sitter_language_usable("typescript"):
        pytest.skip(
            "tree_sitter.Language ラップ経由のプローブが失敗 "
            "(wheel ABI 不一致 / textual API 非互換) のため skip"
        )
    target = tmp_path / "hello.ts"
    target.write_text("const x: number = 1;\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.language == "typescript"


async def test_ruby_file_gets_syntax_highlight(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 PRD FR-2: .rb ファイル load → text_area.language == 'ruby'."""
    pytest.importorskip("tree_sitter_ruby")
    if not _tree_sitter_language_usable("ruby"):
        pytest.skip(
            "tree_sitter.Language ラップ経由のプローブが失敗 "
            "(wheel ABI 不一致 / textual API 非互換) のため skip"
        )
    target = tmp_path / "hello.rb"
    target.write_text("puts 'hello'\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.language == "ruby"


def test_tree_sitter_language_usable_returns_true_in_dev_env() -> None:
    """🔵 TASK-002: 通常開発環境 (TASK-001 修正後) では typescript / ruby が
    プローブで True になる。これが False になる環境のみ E2E ハイライト 2 件
    が skip されることを担保する."""
    pytest.importorskip("tree_sitter_typescript")
    pytest.importorskip("tree_sitter_ruby")
    assert _tree_sitter_language_usable("typescript") is True
    assert _tree_sitter_language_usable("ruby") is True


def test_tree_sitter_language_usable_falls_back_to_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 TASK-002 エッジケース: register_language が失敗する状況を
    シミュレートし、ヘルパが False を返す → 呼出側が ``pytest.skip`` で
    終わることを確認する (テスト全体がエラーにならない)."""

    def _boom(self: Any, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("simulated register_language failure")

    monkeypatch.setattr(
        AnnotatedTextArea, "_register_extra_languages", _boom, raising=True
    )
    # 🔵 _register_extra_languages が __init__ で呼ばれて例外 → False 期待。
    assert _tree_sitter_language_usable("typescript") is False

    # 🔵 呼出側パターンと同じく skip されることを検証 (excinfo で確認)。
    with pytest.raises(pytest.skip.Exception):
        if not _tree_sitter_language_usable("ruby"):
            pytest.skip("simulated unusable")


async def test_changed_lines_shown_after_load(
    isolated_xdg: Path, git_repo_with_modified_file: Path
) -> None:
    """🔵 PRD FR-6: load_file 後に changed_lines に 'added' が含まれる."""
    repo = git_repo_with_modified_file
    target = repo / "sample.txt"
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        # 🔵 行 3 が末尾追加なので "added" であることを確認。
        assert ta.changed_lines.get(3) == "added"


async def test_changed_lines_recomputed_after_save(
    isolated_xdg: Path, git_repo_with_modified_file: Path
) -> None:
    """🔵 PRD FR-6: save → changed_lines が新しい diff 結果と一致する."""
    repo = git_repo_with_modified_file
    target = repo / "sample.txt"
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        # 🔵 load 直後: 末尾追加された行 3 が "added"。
        assert ta.changed_lines.get(3) == "added"

        # 🔵 編集して 1 行目を変更 → save → diff は行 1 modified + 行 3 added。
        ta.text = "ALPHA\nbravo\ncharlie\n"
        await pilot.pause()
        assert pane.dirty is True
        pane.save()
        await pilot.pause()

        # 🔵 save 後: 1 行目 modified (HEAD と内容が変わった) と
        # 行 3 added (HEAD には存在しない) が再計算結果に含まれる。
        assert ta.changed_lines.get(1) == "modified"
        assert ta.changed_lines.get(3) == "added"

        # 🔵 ファイル内容も実際に書き戻されていること。
        assert target.read_text(encoding="utf-8") == "ALPHA\nbravo\ncharlie\n"


async def test_non_git_directory_yields_empty_changed_lines(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 NFR-004: 非 git ディレクトリのファイル → changed_lines == {} (例外なし)."""
    target = tmp_path / "plain.txt"
    target.write_text("line1\nline2\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        assert ta.changed_lines == {}
