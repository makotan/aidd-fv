"""TASK-001: tree-sitter PyCapsule ラップ実装の単体テスト.

AnnotatedTextArea._register_extra_languages が tree-sitter-typescript /
tree-sitter-ruby の PyCapsule を tree_sitter.Language でラップして
register_language するため、textual の Parser(self.language) 経路で
TypeError が発生せず TS/Ruby のシンタックスハイライトが実動作することを
担保する (NFR-005 plain text fallback も維持)。
"""

from __future__ import annotations

import builtins
from typing import Any

import pytest

pytest.importorskip("tree_sitter")
pytest.importorskip("tree_sitter_typescript")
pytest.importorskip("tree_sitter_ruby")


def test_extra_languages_available_after_init() -> None:
    """typescript / tsx / ruby が available_languages に登録されている."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    ta = AnnotatedTextArea("")
    available = set(ta.available_languages)
    assert "typescript" in available
    assert "tsx" in available
    assert "ruby" in available


@pytest.mark.parametrize("lang_name", ["typescript", "tsx", "ruby"])
def test_setting_language_does_not_raise(lang_name: str) -> None:
    """language を設定したとき textual の Parser(language) で TypeError が
    出ないこと (PyCapsule ではなく Language インスタンスが渡されること)."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    ta = AnnotatedTextArea("")
    # 失敗時は TypeError("...must be tree_sitter.Language, not PyCapsule") が
    # textual 内部で raise される。本実装で握り潰されないこと。
    ta.language = lang_name


def test_registered_value_is_tree_sitter_language() -> None:
    """register_language に渡された値が tree_sitter.Language インスタンス
    であること (PyCapsule をそのまま渡していないこと)."""
    import tree_sitter

    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    ta = AnnotatedTextArea("")
    # textual の TextArea._languages: dict[str, TextAreaLanguage]
    languages: dict[str, Any] = ta._languages  # type: ignore[attr-defined]
    for key in ("typescript", "tsx", "ruby"):
        entry = languages[key]
        assert isinstance(entry.language, tree_sitter.Language), (
            f"{key} must be tree_sitter.Language, got {type(entry.language)}"
        )


def test_typescript_import_failure_falls_back_to_plain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NFR-005: tree_sitter_typescript の import 失敗を握り潰し、
    plain text fallback として AnnotatedTextArea が生成できる."""
    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "tree_sitter_typescript":
            raise ImportError("forced typescript failure")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    ta = AnnotatedTextArea("")
    assert ta is not None
    # python (組み込み) は残ること.
    assert "python" in set(ta.available_languages)


def test_language_typeerror_does_not_break_other_registrations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """エッジケース: tree_sitter.Language が TypeError を上げる
    バージョンで実行された場合、例外を握り潰し他の登録に波及しないこと."""
    import tree_sitter

    def broken_language_init(*args: object, **kwargs: object) -> None:
        raise TypeError("simulated wrapper version mismatch")

    monkeypatch.setattr(tree_sitter, "Language", broken_language_init)

    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    ta = AnnotatedTextArea("")
    assert ta is not None
    # Language ラップが全滅しても python など組み込みは利用可能.
    assert "python" in set(ta.available_languages)
