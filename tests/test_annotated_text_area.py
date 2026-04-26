"""TASK-004: AnnotatedTextArea skeleton tests.

🔵 Intent: AnnotatedTextArea は変更行マーカー付きの TextArea サブクラス。
本タスクでは骨組みとして:
- import / インスタンス化が成功すること
- typescript / tsx / ruby が register_language されていること
- tree-sitter の import 失敗時でも plain text fallback として
  インスタンス化が成功すること
- changed_lines reactive が代入で正しく更新されること
を担保する。
"""

from __future__ import annotations

import builtins

import pytest


def test_import_module() -> None:
    """🔵 モジュールから AnnotatedTextArea / ChangeKind を import できる。"""
    from aidd_fv.commands.widgets.annotated_text_area import (
        AnnotatedTextArea,
        ChangeKind,
    )

    assert AnnotatedTextArea is not None
    assert ChangeKind is not None


def test_instantiate_succeeds() -> None:
    """🔵 引数無し相当でインスタンス化できる。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    assert widget is not None


def test_extra_languages_registered() -> None:
    """🔵 typescript / tsx / ruby が available_languages に追加されている。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    available = set(widget.available_languages)
    assert "typescript" in available
    assert "tsx" in available
    assert "ruby" in available


def test_register_failure_falls_back_to_plain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 NFR-005: tree-sitter import が失敗しても インスタンス化は成功し、
    plain text fallback として動作する。"""
    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name in {"tree_sitter_typescript", "tree_sitter_ruby"}:
            raise ImportError(f"forced failure for {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    assert widget is not None
    # import が失敗した場合は extra languages は登録されない (デフォ言語のみ)。
    available = set(widget.available_languages)
    # 少なくともビルトイン (python など) は残る。
    assert "python" in available


def test_changed_lines_reactive_assignment() -> None:
    """🔵 changed_lines への代入が反映される (reactive 動作確認)。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    widget.changed_lines = {1: "added"}
    assert widget.changed_lines == {1: "added"}

    widget.changed_lines = {2: "modified", 3: "deleted"}
    assert widget.changed_lines == {2: "modified", 3: "deleted"}


def test_component_classes_includes_change_markers() -> None:
    """🔵 added/modified/deleted の COMPONENT_CLASSES が宣言されている。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    classes = AnnotatedTextArea.COMPONENT_CLASSES
    assert "text-area--added-line" in classes
    assert "text-area--modified-line" in classes
    assert "text-area--deleted-line" in classes
