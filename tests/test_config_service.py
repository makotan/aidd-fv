"""Tests for services/config (compute_initial_widths / clamp_widths / AppConfig).

🔵 タスク002 (002-config-types-and-width-helpers.md) の Test Strategy 準拠。
🔵 タスク003 (003-config-load-save.md) の Test Strategy 準拠。
🔵 タスク007 (007-e2e-and-docs.md) の perf テスト追加。
"""

from __future__ import annotations

import os
import statistics
import time
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

import pytest

from aidd_fv.services.config import (
    CURRENT_VERSION,
    DEFAULT_RATIO,
    MIN_RIGHT_WIDTH,
    MIN_TREE_WIDTH,
    MIN_VIEW_WIDTH,
    AppConfig,
    clamp_widths,
    compute_initial_widths,
    get_config_path,
    load_config,
    save_config,
)


# ---------------------------------------------------------------------------
# compute_initial_widths
# ---------------------------------------------------------------------------


def test_compute_initial_widths_exact_ratio_70() -> None:
    """🔵 70 は 2:4:1 で綺麗に割り切れる (20,40,10)。"""
    assert compute_initial_widths(70) == (20, 40, 10)


def test_compute_initial_widths_100_floor() -> None:
    """🔵 100*2/7=28.57→28, 100*1/7=14.28→14, view は残余で 58。"""
    tree, view, right = compute_initial_widths(100)
    assert tree == 28
    assert right == 14
    assert view == 58
    assert tree + view + right == 100


def test_compute_initial_widths_narrow_35_view_clamped() -> None:
    """🔵 35 では floor(35*4/7)=20 が view、tree=10/right=5 は下限割れするので
    全下限フォールバックして tree=15, right=10, view=最低20 を保証する。
    """
    tree, view, right = compute_initial_widths(35)
    assert tree >= MIN_TREE_WIDTH
    assert right >= MIN_RIGHT_WIDTH
    assert view >= MIN_VIEW_WIDTH


def test_compute_initial_widths_extreme_narrow_7() -> None:
    """🔵 端末幅 7 のような極端に狭い場合、下限値を維持し合計が下限合計以上。"""
    tree, view, right = compute_initial_widths(7)
    assert tree >= MIN_TREE_WIDTH
    assert view >= MIN_VIEW_WIDTH
    assert right >= MIN_RIGHT_WIDTH
    assert tree + view + right >= MIN_TREE_WIDTH + MIN_VIEW_WIDTH + MIN_RIGHT_WIDTH


def test_compute_initial_widths_sum_does_not_exceed_when_wide_enough() -> None:
    """🔵 十分に広い端末 (>= 下限合計) では合計 == terminal_width。"""
    for w in (45, 70, 100, 200):
        tree, view, right = compute_initial_widths(w)
        assert tree + view + right == w


def test_compute_initial_widths_default_ratio_is_2_4_1() -> None:
    """🔵 DEFAULT_RATIO は (2,4,1)。"""
    assert DEFAULT_RATIO == (2, 4, 1)


def test_compute_initial_widths_custom_ratio() -> None:
    """🔵 比率を引数で渡せる。1:1:1 で 90 → (30,30,30)。"""
    tree, view, right = compute_initial_widths(90, ratio=(1, 1, 1))
    assert tree == 30
    assert view == 30
    assert right == 30


# ---------------------------------------------------------------------------
# clamp_widths
# ---------------------------------------------------------------------------


def test_clamp_widths_below_min_clamped_up() -> None:
    """🔵 下限割れの入力は下限値にクランプされる。"""
    assert clamp_widths(10, 5, 100) == (15, 10)


def test_clamp_widths_no_change_when_in_range() -> None:
    """🔵 制約をすべて満たす入力はそのまま返る。view = 100-30-40 = 30 で下限OK。"""
    assert clamp_widths(30, 40, 100) == (30, 40)


def test_clamp_widths_view_underflow_scales_down() -> None:
    """🔵 tree=80, right=80, W=100 → view 下限 20 を維持するため tree+right<=80。
    超過分は right から優先削減。
    """
    tree, right = clamp_widths(80, 80, 100)
    assert tree >= MIN_TREE_WIDTH
    assert right >= MIN_RIGHT_WIDTH
    assert 100 - tree - right >= MIN_VIEW_WIDTH
    assert tree + right <= 100 - MIN_VIEW_WIDTH


def test_clamp_widths_extreme_narrow_returns_floor_pair() -> None:
    """🔵 W が下限合計を下回る極端なケースは下限値ペアを返す。"""
    tree, right = clamp_widths(50, 50, 30)
    assert tree == MIN_TREE_WIDTH
    assert right == MIN_RIGHT_WIDTH


def test_clamp_widths_right_reduced_first() -> None:
    """🔵 超過時は right から優先的に削る。"""
    # tree=40, right=50, W=100 → 残 10 で view 不足。
    # 超過は (40+50) - (100-20) = 10。right から先に削るので right=40, tree=40。
    tree, right = clamp_widths(40, 50, 100)
    assert tree + right == 100 - MIN_VIEW_WIDTH
    assert tree == 40
    assert right == 40


def test_clamp_widths_right_then_tree_reduction() -> None:
    """🔵 right を下限まで削っても足りない場合は tree からも削る。"""
    # tree=70, right=20, W=100 → tree+right=90, 許容80。超過10。
    # right を下限10まで削ると -10。残超過 0。よって tree=70, right=10
    tree, right = clamp_widths(70, 20, 100)
    assert tree + right <= 100 - MIN_VIEW_WIDTH
    assert right >= MIN_RIGHT_WIDTH
    assert tree >= MIN_TREE_WIDTH


# ---------------------------------------------------------------------------
# AppConfig
# ---------------------------------------------------------------------------


def test_app_config_instantiation() -> None:
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.version == 1
    assert cfg.tree_width is None
    assert cfg.right_width is None


def test_app_config_is_frozen() -> None:
    cfg = AppConfig(version=1, tree_width=20, right_width=10)
    with pytest.raises(FrozenInstanceError):
        cfg.version = 2  # type: ignore[misc]


def test_current_version_is_1() -> None:
    assert CURRENT_VERSION == 1


# ---------------------------------------------------------------------------
# get_config_path
# ---------------------------------------------------------------------------


def test_get_config_path_with_xdg_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """🔵 XDG_CONFIG_HOME 設定時はそれを基底に解決する。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", "/tmp/xdg")
    assert get_config_path() == Path("/tmp/xdg/aidd-fv/config.yaml")


def test_get_config_path_without_xdg_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """🔵 XDG_CONFIG_HOME 未定義時は ~/.config/aidd-fv/config.yaml。"""
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: Path("/home/tester")))
    assert get_config_path() == Path("/home/tester/.config/aidd-fv/config.yaml")


# ---------------------------------------------------------------------------
# load_config
# ---------------------------------------------------------------------------


def _set_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """テスト用に XDG_CONFIG_HOME を tmp_path に向け、想定 config 経路を返す。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "aidd-fv" / "config.yaml"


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
# save_config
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
# right_visible (タスク001)
# ---------------------------------------------------------------------------


def test_app_config_default_right_visible_is_true() -> None:
    """🔵 AppConfig の right_visible はデフォルト True (後方互換)。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.right_visible is True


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


def test_default_config_right_visible_is_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ファイル無し時の既定 AppConfig は right_visible=True。"""
    _set_xdg(monkeypatch, tmp_path)
    cfg, warnings = load_config()
    assert cfg.right_visible is True
    assert warnings == []


# ---------------------------------------------------------------------------
# perf (NFR-001): load_config が中央値 50ms 以内に完了する
# ---------------------------------------------------------------------------


@pytest.mark.perf
def test_load_config_under_50ms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 NFR-001: 中央値で 50ms 以内に load_config が完了することを確認。

    50 回計測して `statistics.median` で評価することで、GC や OS スケジューリング
    による単発の揺らぎを除去する。事前に 1 度 save_config を呼んで mkdir コストや
    テンポラリファイル生成コストを除外する。
    """
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    save_config(AppConfig(version=1, tree_width=30, right_width=40))

    durations: list[float] = []
    for _ in range(50):
        t0 = time.perf_counter()
        load_config()
        durations.append(time.perf_counter() - t0)

    median = statistics.median(durations)
    assert median < 0.05, (
        f"median load_config took {median * 1000:.2f}ms (>50ms). "
        f"samples (ms)={[f'{d * 1000:.1f}' for d in durations[:5]]}..."
    )
