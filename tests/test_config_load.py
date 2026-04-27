"""Tests for services/config.load_config (panes / right_visible / theme).

🔵 タスク003 (003-config-load-save.md) の Test Strategy 準拠。
🔵 theme-persistence Plan タスク002 (theme 読み出し) の Test Strategy 準拠。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from aidd_fv.services.config import (
    MIN_TREE_WIDTH,
    AppConfig,
    load_config,
)
from aidd_fv.services.config import (  # noqa: PLC2701
    _WARN_THEME_INVALID,
)


def _set_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """テスト用に XDG_CONFIG_HOME を tmp_path に向け、想定 config 経路を返す。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "aidd-fv" / "config.yaml"


# ---------------------------------------------------------------------------
# load_config (panes)
# ---------------------------------------------------------------------------


def test_load_config_missing_file_returns_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ファイル無しは (AppConfig(1, None, None), [])。"""
    _set_xdg(monkeypatch, tmp_path)
    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert warnings == []


def test_load_config_broken_yaml_returns_default_with_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 壊れた YAML で既定値 + 警告 1 件。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(":\n  ::\n  - [\n", encoding="utf-8")

    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert len(warnings) == 1
    assert "config.yaml 読み込み失敗、既定値で起動" in warnings[0]


def test_load_config_version_mismatch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 version != 1 で既定値 + 警告。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 2\npanes:\n  tree_width: 30\n  right_width: 40\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert len(warnings) == 1
    assert "config.yaml version 不一致、既定値で起動" in warnings[0]


def test_load_config_missing_panes_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 panes キー欠落時は既定値 + 警告。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text("version: 1\n", encoding="utf-8")

    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert len(warnings) == 1


def test_load_config_type_violation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 tree_width が文字列の型違反は既定値 + 警告。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        'version: 1\npanes:\n  tree_width: "abc"\n  right_width: 40\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert len(warnings) == 1


def test_load_config_version_string_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 version: '1' (文字列) は厳格に拒否される。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        'version: "1"\npanes:\n  tree_width: 30\n  right_width: 40\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg == AppConfig(version=1, tree_width=None, right_width=None)
    assert len(warnings) == 1


def test_load_config_below_min_clamped_with_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 下限割れ値はクランプされ警告が付く。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 5\n  right_width: 40\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.version == 1
    assert cfg.tree_width == MIN_TREE_WIDTH
    assert cfg.right_width == 40
    assert len(warnings) >= 1


# ---------------------------------------------------------------------------
# load_config (right_visible)
# ---------------------------------------------------------------------------


def test_load_config_missing_right_visible_defaults_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 right_visible キー欠落時は True、警告無し。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.right_visible is True
    assert warnings == []


def test_load_config_right_visible_false(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 panes.right_visible: false で False、警告無し。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n"
        "  tree_width: 30\n  right_width: 40\n  right_visible: false\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.right_visible is False
    assert warnings == []


def test_load_config_right_visible_string_invalid_falls_back_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 right_visible: "no" は型不正で True フォールバック + 警告 1 件。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n"
        '  tree_width: 30\n  right_width: 40\n  right_visible: "no"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.right_visible is True
    assert len(warnings) == 1
    assert "right_visible" in warnings[0]


def test_load_config_right_visible_int_invalid_falls_back_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 right_visible: 1 (int) は bool 不一致で True フォールバック + 警告。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\n  right_visible: 1\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.right_visible is True
    assert len(warnings) == 1
    assert "right_visible" in warnings[0]


def test_default_config_right_visible_is_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ファイル無し時の既定 AppConfig は right_visible=True。"""
    _set_xdg(monkeypatch, tmp_path)
    cfg, warnings = load_config()
    assert cfg.right_visible is True
    assert warnings == []


# ---------------------------------------------------------------------------
# load_config (theme) - タスク002
# ---------------------------------------------------------------------------


def test_load_config_missing_theme_key_no_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 旧 yaml (theme キー無し) で警告ゼロ + theme is None (後方互換)。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert warnings == []


def test_load_config_theme_string_nord(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: nord で cfg.theme == "nord"、警告ゼロ。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme: nord\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme == "nord"
    assert warnings == []


def test_load_config_theme_null_no_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: null は cfg.theme is None、警告ゼロ。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme: null\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert warnings == []


def test_load_config_theme_int_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: 123 は _WARN_THEME_INVALID + theme=None。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme: 123\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert _WARN_THEME_INVALID in warnings


def test_load_config_theme_list_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: [a, b] は _WARN_THEME_INVALID + theme=None。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n"
        "  tree_width: 30\n  right_width: 40\ntheme:\n  - a\n  - b\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert _WARN_THEME_INVALID in warnings


def test_load_config_theme_dict_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: {a: 1} は _WARN_THEME_INVALID + theme=None。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme:\n  a: 1\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert _WARN_THEME_INVALID in warnings


def test_load_config_theme_bool_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: true は str ではないため _WARN_THEME_INVALID + theme=None。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme: true\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme is None
    assert _WARN_THEME_INVALID in warnings


def test_load_config_theme_empty_string(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 theme: "" は str なので採用 (cfg.theme == "")、警告ゼロ。

    空文字の妥当性チェックは on_mount 側で防御する設計 (PRD §3.1.3)。
    """
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        'version: 1\npanes:\n  tree_width: 30\n  right_width: 40\ntheme: ""\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.theme == ""
    assert warnings == []
