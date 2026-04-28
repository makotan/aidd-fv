"""Tests for services/search_service: dependency smoke and rg availability."""

from __future__ import annotations

import shutil

import pytest


def test_pathspec_importable() -> None:
    # 🔵 Intent: PRD F2 - .gitignore 準拠のファイル名検索に pathspec を使うため、
    # 依存追加が反映されていることをスモーク確認する。
    import pathspec

    assert pathspec.PathSpec is not None


def test_is_ripgrep_available_true_when_which_returns_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aidd_fv.services import search_service

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/local/bin/rg")
    assert search_service.is_ripgrep_available() is True


def test_is_ripgrep_available_false_when_which_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aidd_fv.services import search_service

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert search_service.is_ripgrep_available() is False


def test_is_ripgrep_available_returns_bool_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aidd_fv.services import search_service

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/rg")
    result = search_service.is_ripgrep_available()
    assert isinstance(result, bool)
