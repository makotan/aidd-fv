"""Tests for services/config.save_config (atomic write / round-trip / theme).

🔵 タスク003 (003-config-load-save.md) の Test Strategy 準拠。
🔵 theme-persistence Plan タスク003 (theme save) の Test Strategy 準拠。
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from aidd_fv.services.config import (
    AppConfig,
    load_config,
    save_config,
)


def _set_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """テスト用に XDG_CONFIG_HOME を tmp_path に向け、想定 config 経路を返す。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "aidd-fv" / "config.yaml"


# ---------------------------------------------------------------------------
# save_config (panes)
# ---------------------------------------------------------------------------


def test_save_config_creates_parent_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 親ディレクトリが無くても自動作成する。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    assert not cfg_path.parent.exists()

    save_config(AppConfig(version=1, tree_width=30, right_width=40))

    assert cfg_path.parent.exists()
    assert cfg_path.exists()


def test_save_config_atomic_via_os_replace(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 os.replace を使った atomic write を行う(tempfile も残らない)。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)

    with patch("aidd_fv.services.config.os.replace", wraps=os.replace) as mock_replace:
        save_config(AppConfig(version=1, tree_width=30, right_width=40))
        assert mock_replace.called

    # 完了後に tempfile は残らず最終ファイルのみ存在
    assert cfg_path.exists()
    parent = cfg_path.parent
    leftovers = [p for p in parent.iterdir() if p != cfg_path]
    assert leftovers == []


def test_save_config_then_load_roundtrip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 save_config → load_config で同値が復元される。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(version=1, tree_width=30, right_width=40)
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []


# ---------------------------------------------------------------------------
# save_config (right_visible)
# ---------------------------------------------------------------------------


def test_save_load_roundtrip_with_right_visible_false(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 right_visible=False の round-trip で完全一致。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(version=1, tree_width=20, right_width=30, right_visible=False)
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []


# ---------------------------------------------------------------------------
# save_config (theme) - タスク003
# ---------------------------------------------------------------------------


def test_save_config_omits_theme_key_when_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme=None のときは YAML に theme キーを書き出さない (綺麗に保つ)。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(AppConfig(version=1, tree_width=30, right_width=20, theme=None))

    text = cfg_path.read_text(encoding="utf-8")
    assert "theme" not in text


def test_save_config_writes_theme_string_at_top_level(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme="nord" のとき YAML トップレベルに `theme: nord` が含まれる。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(AppConfig(version=1, tree_width=30, right_width=20, theme="nord"))

    text = cfg_path.read_text(encoding="utf-8")
    # 🔵 トップレベル (インデント無し) に theme: nord が出ること
    assert "\ntheme: nord\n" in f"\n{text}"


def test_save_config_theme_roundtrip_dracula(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme="dracula" の round-trip で完全一致。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(version=1, tree_width=30, right_width=20, theme="dracula")
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert loaded.theme == "dracula"
    assert warnings == []


def test_save_config_theme_roundtrip_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme=None の round-trip で None を維持 (キー非出力でも load 側で None)。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(version=1, tree_width=30, right_width=20, theme=None)
    save_config(original)

    loaded, warnings = load_config()
    assert loaded.theme is None
    assert loaded == original
    assert warnings == []


def test_save_config_theme_roundtrip_empty_string(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme="" は is not None なのでキーが出力され round-trip で "" を維持。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(version=1, tree_width=30, right_width=20, theme="")
    save_config(original)

    # YAML にはキーが出力される (空文字採用パス)
    text = cfg_path.read_text(encoding="utf-8")
    assert "theme:" in text

    loaded, warnings = load_config()
    assert loaded.theme == ""
    assert loaded == original
    assert warnings == []


# ---------------------------------------------------------------------------
# save_config (git_height) - panes 高さ永続化
# ---------------------------------------------------------------------------


def test_save_config_writes_git_height_in_panes_section(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 save_config 後の YAML に panes.git_height が書き出される。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(
        AppConfig(
            version=1,
            tree_width=30,
            right_width=40,
            git_height=12,
        )
    )

    import yaml as _yaml  # noqa: PLC0415

    data = _yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    panes = data.get("panes")
    assert isinstance(panes, dict)
    assert panes["git_height"] == 12
    # 削除済みキーは書き出されない
    assert "git_collapsed" not in panes
    assert "ai_collapsed" not in panes


def test_save_config_writes_git_height_null_when_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 git_height=None も panes.git_height: null として書き出される。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(
        AppConfig(
            version=1,
            tree_width=30,
            right_width=40,
            git_height=None,
        )
    )

    import yaml as _yaml  # noqa: PLC0415

    data = _yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    panes = data["panes"]
    assert "git_height" in panes
    assert panes["git_height"] is None


def test_save_load_roundtrip_git_height(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 save → load round-trip で git_height が維持される。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(
        version=1,
        tree_width=30,
        right_width=40,
        git_height=20,
    )
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []
