"""Tests for services/config load_config / save_config (ai section).

🔵 ai-local-llm Plan タスク002 (002-config-yaml-io-ai.md) Test Strategy 準拠。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from aidd_fv.services.config import (
    AICloudConfig,
    AIConfig,
    AILocalConfig,
    AppConfig,
    load_config,
    save_config,
)
from aidd_fv.services.config import (  # noqa: PLC2701
    _WARN_AI_INVALID,
)


def _set_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """テスト用に XDG_CONFIG_HOME を tmp_path に向け、想定 config 経路を返す。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "aidd-fv" / "config.yaml"


# ---------------------------------------------------------------------------
# load_config (ai セクション)
# ---------------------------------------------------------------------------


def test_load_config_ai_section_full(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ai セクション付き YAML が AIConfig として読み込まれる。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "local"\n'
        "  local:\n"
        '    base_url: "http://example.com/v1"\n'
        '    model: "my-model"\n'
        '    api_key: "secret"\n'
        "  cloud:\n"
        '    model: "anthropic/claude-sonnet-4"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai == AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://example.com/v1",
            model="my-model",
            api_key="secret",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    assert warnings == []


def test_load_config_ai_section_missing_is_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ai キー欠落 (旧 YAML) は ai=None、警告なし (後方互換)。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\npanes:\n  tree_width: 30\n  right_width: 40\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is None
    assert warnings == []


def test_load_config_ai_not_dict_warns(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 ai が文字列等で dict でない → ai=None + [_WARN_AI_INVALID]。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        'version: 1\npanes:\n  tree_width: 30\n  right_width: 40\nai: "not-a-dict"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is None
    assert warnings == [_WARN_AI_INVALID]


def test_load_config_ai_provider_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 provider が "local"|"cloud" 以外 → 既定 AIConfig + 警告 1 件。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "invalid"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai == AIConfig()
    assert warnings == [_WARN_AI_INVALID]


def test_load_config_ai_local_base_url_int_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 local.base_url が int → 既定 local + [_WARN_AI_INVALID] 1 件のみ。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "local"\n'
        "  local:\n"
        "    base_url: 123\n"
        '    model: "my-model"\n'
        '    api_key: "secret"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is not None
    # 該当フィールド (base_url) のみ既定値、他は採用される
    assert cfg.ai.local.base_url == AILocalConfig().base_url
    assert cfg.ai.local.model == "my-model"
    assert cfg.ai.local.api_key == "secret"
    assert warnings == [_WARN_AI_INVALID]


def test_load_config_ai_cloud_model_none_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 cloud.model が None → 既定値 + [_WARN_AI_INVALID]。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "cloud"\n'
        "  cloud:\n"
        "    model: null\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is not None
    assert cfg.ai.provider == "cloud"
    assert cfg.ai.cloud.model == AICloudConfig().model
    assert warnings == [_WARN_AI_INVALID]


def test_load_config_ai_local_not_dict_invalid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 local が dict でない → 既定 AILocalConfig + [_WARN_AI_INVALID]。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "local"\n'
        '  local: "not-a-dict"\n',
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is not None
    assert cfg.ai.local == AILocalConfig()
    assert warnings == [_WARN_AI_INVALID]


def test_load_config_ai_warning_dedup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 複数フィールド不正でも _WARN_AI_INVALID は一度だけ。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        "version: 1\n"
        "panes:\n  tree_width: 30\n  right_width: 40\n"
        "ai:\n"
        '  provider: "local"\n'
        "  local:\n"
        "    base_url: 123\n"
        "    model: 456\n"
        "    api_key: 789\n"
        "  cloud:\n"
        "    model: null\n",
        encoding="utf-8",
    )

    cfg, warnings = load_config()
    assert cfg.ai is not None
    # 警告は重複追加されず 1 件
    assert warnings.count(_WARN_AI_INVALID) == 1


# ---------------------------------------------------------------------------
# save_config (ai セクション)
# ---------------------------------------------------------------------------


def test_save_config_omits_ai_when_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 cfg.ai is None → YAML に "ai" キーが含まれない。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(AppConfig(version=1, tree_width=30, right_width=40, ai=None))

    text = cfg_path.read_text(encoding="utf-8")
    assert "ai:" not in text


def test_save_config_writes_ai_section(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 cfg.ai is not None → YAML に "ai" セクションが書き出される。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(
        AppConfig(
            version=1,
            tree_width=30,
            right_width=40,
            ai=AIConfig(),
        )
    )

    text = cfg_path.read_text(encoding="utf-8")
    assert "ai:" in text
    assert "provider: local" in text


def test_save_config_ai_roundtrip_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 AIConfig() の round-trip で同値が復元される。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(
        version=1,
        tree_width=30,
        right_width=40,
        ai=AIConfig(),
    )
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []


def test_save_config_ai_roundtrip_custom(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 カスタム AIConfig の round-trip で同値が復元される (api_key=非空)。"""
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(
        version=1,
        tree_width=30,
        right_width=40,
        ai=AIConfig(
            provider="cloud",
            local=AILocalConfig(
                base_url="http://localhost:9999/v1",
                model="custom-model",
                api_key="secret-key",
            ),
            cloud=AICloudConfig(model="anthropic/claude-3-opus"),
        ),
    )
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []


def test_save_config_omits_api_key_when_empty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 local.api_key が空文字 → YAML に "api_key" キーが出力されない。"""
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    save_config(
        AppConfig(
            version=1,
            tree_width=30,
            right_width=40,
            ai=AIConfig(
                local=AILocalConfig(
                    base_url="http://localhost:1234/v1",
                    model="some-model",
                    api_key="",
                )
            ),
        )
    )

    text = cfg_path.read_text(encoding="utf-8")
    assert "api_key" not in text

    # 省略時も load では既定の "" が復元される
    loaded, warnings = load_config()
    assert loaded.ai is not None
    assert loaded.ai.local.api_key == ""
    assert warnings == []
