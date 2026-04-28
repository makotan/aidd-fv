"""Tests for services/config (compute_initial_widths / clamp_widths / AppConfig).

🔵 タスク002 (002-config-types-and-width-helpers.md) の Test Strategy 準拠。
🔵 タスク007 (007-e2e-and-docs.md) の perf テスト追加。

load_config / save_config 系のテストは tests/test_config_load.py /
tests/test_config_save.py に分割している。
"""

from __future__ import annotations

import statistics
import time
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from aidd_fv.services.config import (
    CURRENT_VERSION,
    DEFAULT_RATIO,
    MIN_GIT_HEIGHT,
    MIN_RIGHT_WIDTH,
    MIN_TREE_WIDTH,
    MIN_VIEW_WIDTH,
    AICloudConfig,
    AIConfig,
    AILocalConfig,
    AppConfig,
    clamp_heights,
    clamp_widths,
    compute_initial_widths,
    get_config_path,
    load_config,
    save_config,
)
from aidd_fv.services.config import (  # noqa: PLC2701
    _DEFAULT_CONFIG,
    _MIN_AI_HEIGHT_INTERNAL,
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
# clamp_heights - タスク004 (ai-pane-resize-collapse)
# ---------------------------------------------------------------------------


def test_clamp_heights_middle_value_unchanged() -> None:
    """🔵 中央値はそのまま返る (10 は [4, 23] 内)。"""
    assert clamp_heights(10, 30) == 10


def test_clamp_heights_below_min_clamped_up() -> None:
    """🔵 git_h が MIN_GIT_HEIGHT を下回る場合は MIN_GIT_HEIGHT にクランプ。"""
    assert clamp_heights(2, 30) == MIN_GIT_HEIGHT


def test_clamp_heights_above_max_clamped_down() -> None:
    """🔵 git_h が上限 (terminal_h - _MIN_AI_HEIGHT_INTERNAL - 1) を超えると上限に
    丸める。30 - 6 - 1 == 23。
    """
    assert clamp_heights(100, 30) == 30 - _MIN_AI_HEIGHT_INTERNAL - 1


def test_clamp_heights_terminal_too_small_returns_min() -> None:
    """🔵 端末高さが下限合計未満なら MIN_GIT_HEIGHT を返す。"""
    assert clamp_heights(10, 5) == MIN_GIT_HEIGHT


def test_clamp_heights_boundary_terminal_equals_min_total() -> None:
    """🔵 境界値: terminal_h == MIN_GIT_HEIGHT + _MIN_AI_HEIGHT_INTERNAL + 1 なら
    MIN_GIT_HEIGHT を返す (上限 == MIN_GIT_HEIGHT)。
    """
    boundary = MIN_GIT_HEIGHT + _MIN_AI_HEIGHT_INTERNAL + 1
    assert clamp_heights(MIN_GIT_HEIGHT, boundary) == MIN_GIT_HEIGHT


def test_clamp_heights_zero_terminal_returns_min() -> None:
    """🔵 terminal_h が 0 の極端ケースでも MIN_GIT_HEIGHT を返す。"""
    assert clamp_heights(10, 0) == MIN_GIT_HEIGHT
    assert clamp_heights(0, 0) == MIN_GIT_HEIGHT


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
# AppConfig (right_visible) - タスク001
# ---------------------------------------------------------------------------


def test_app_config_default_right_visible_is_true() -> None:
    """🔵 AppConfig の right_visible はデフォルト True (後方互換)。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.right_visible is True


# ---------------------------------------------------------------------------
# AppConfig (theme) - タスク001
# ---------------------------------------------------------------------------


def test_app_config_default_theme_is_none() -> None:
    """🔵 既存テスト互換: theme 未指定で AppConfig が生成でき theme is None。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.theme is None


def test_app_config_theme_can_be_set() -> None:
    """🔵 theme="nord" で生成でき cfg.theme == "nord"。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None, theme="nord")
    assert cfg.theme == "nord"


def test_app_config_theme_is_frozen() -> None:
    """🔵 theme への代入は FrozenInstanceError で拒否される (frozen 維持)。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None, theme="nord")
    with pytest.raises(FrozenInstanceError):
        cfg.theme = "x"  # type: ignore[misc]


def test_default_config_theme_is_none() -> None:
    """🔵 _DEFAULT_CONFIG.theme is None (Textual 既定にフォールバック)。"""
    assert _DEFAULT_CONFIG.theme is None


# ---------------------------------------------------------------------------
# AIConfig dataclass - タスク001 (ai-local-llm)
# ---------------------------------------------------------------------------


def test_ai_local_config_defaults() -> None:
    """🔵 AILocalConfig の各フィールドが PRD §5.2 既定値に一致する。"""
    cfg = AILocalConfig()
    assert cfg.base_url == "http://localhost:1234/v1"
    assert cfg.model == "lmstudio-community/Llama-3.2-3B-Instruct"
    assert cfg.api_key == ""


def test_ai_cloud_config_defaults() -> None:
    """🔵 AICloudConfig の model が既存 DEFAULT_MODEL と一致する。"""
    cfg = AICloudConfig()
    assert cfg.model == "anthropic/claude-sonnet-4"


def test_ai_config_defaults() -> None:
    """🔵 AIConfig() の provider == "local"、local/cloud は既定 dataclass。"""
    cfg = AIConfig()
    assert cfg.provider == "local"
    assert cfg.local == AILocalConfig()
    assert cfg.cloud == AICloudConfig()


def test_app_config_default_ai_is_none() -> None:
    """🔵 AppConfig は ai 引数なしで生成可能 (既存互換)、ai is None。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.ai is None


def test_app_config_replace_with_ai() -> None:
    """🔵 dataclasses.replace で ai を後付け設定可能 (frozen 性確認)。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    new_cfg = replace(cfg, ai=AIConfig())
    assert new_cfg.ai == AIConfig()
    # 元のインスタンスは不変
    assert cfg.ai is None


def test_ai_local_config_empty_api_key_allowed() -> None:
    """🔵 AILocalConfig(api_key="") が空文字を許容する (バリデーションエラーなし)。"""
    cfg = AILocalConfig(api_key="")
    assert cfg.api_key == ""


def test_ai_local_config_is_frozen() -> None:
    """🔵 AILocalConfig は frozen dataclass である。"""
    cfg = AILocalConfig()
    with pytest.raises(FrozenInstanceError):
        cfg.api_key = "x"  # type: ignore[misc]


def test_ai_config_is_frozen() -> None:
    """🔵 AIConfig は frozen dataclass である。"""
    cfg = AIConfig()
    with pytest.raises(FrozenInstanceError):
        cfg.provider = "cloud"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# AppConfig (git_height) - panes 高さ永続化
# ---------------------------------------------------------------------------


def test_app_config_default_git_height_is_none() -> None:
    """🔵 git_height はデフォルト None (未保存 = 1fr 等分)。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert cfg.git_height is None


def test_app_config_git_height_can_be_set() -> None:
    """🔵 git_height=12 で保持される。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None, git_height=12)
    assert cfg.git_height == 12


def test_app_config_replace_git_height_preserves_others() -> None:
    """🔵 dataclasses.replace で git_height のみ更新し他フィールドは保たれる。"""
    cfg = AppConfig(
        version=1,
        tree_width=20,
        right_width=10,
        right_visible=True,
        theme="nord",
    )
    new_cfg = replace(cfg, git_height=20)
    assert new_cfg.git_height == 20
    assert new_cfg.tree_width == 20
    assert new_cfg.right_width == 10
    assert new_cfg.right_visible is True
    assert new_cfg.theme == "nord"
    # 元のインスタンスは不変
    assert cfg.git_height is None


def test_app_config_git_height_is_frozen() -> None:
    """🔵 frozen=True により git_height への直接代入は FrozenInstanceError。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    with pytest.raises(FrozenInstanceError):
        cfg.git_height = 5  # type: ignore[misc]


def test_app_config_no_collapse_fields() -> None:
    """🔵 collapse 機能撤去: git_collapsed / ai_collapsed フィールドは存在しない。"""
    cfg = AppConfig(version=1, tree_width=None, right_width=None)
    assert not hasattr(cfg, "git_collapsed")
    assert not hasattr(cfg, "ai_collapsed")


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
