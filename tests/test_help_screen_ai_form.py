"""🔵 タスク004: フォーム値→AIConfig 純関数とバリデーションのテスト。

UI から切り離された純関数 (`build_ai_config_for_runtime`,
`build_ai_config_for_save`, `validate_ai_form`) の振る舞いを検証する。
"""

from __future__ import annotations

from aidd_fv.commands.widgets.help_screen_ai_form import (
    AIFormValues,
    build_ai_config_for_runtime,
    build_ai_config_for_save,
    validate_ai_form,
)
from aidd_fv.services.config import AICloudConfig, AIConfig, AILocalConfig


def _make_values(
    *,
    provider: str = "local",
    local_base_url: str = "http://localhost:1234/v1",
    local_model: str = "lmstudio-community/Llama-3.2-3B-Instruct",
    local_api_key: str = "",
    save_api_key: bool = False,
    cloud_model: str = "anthropic/claude-sonnet-4",
) -> AIFormValues:
    return AIFormValues(
        provider=provider,
        local_base_url=local_base_url,
        local_model=local_model,
        local_api_key=local_api_key,
        save_api_key=save_api_key,
        cloud_model=cloud_model,
    )


# ---------------------------------------------------------------------------
# build_ai_config_for_runtime
# ---------------------------------------------------------------------------


def test_build_ai_config_for_runtime_local_provider() -> None:
    """🔵 provider=local の値で local/cloud 双方が組まれた AIConfig を返す。"""
    values = _make_values(
        provider="local",
        local_base_url="http://localhost:1234/v1",
        local_model="local-model-x",
        local_api_key="secret-key",
        save_api_key=False,
        cloud_model="anthropic/claude-sonnet-4",
    )
    cfg = build_ai_config_for_runtime(values)
    assert cfg == AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:1234/v1",
            model="local-model-x",
            api_key="secret-key",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )


def test_build_ai_config_for_runtime_keeps_api_key_even_when_save_off() -> None:
    """🔵 ランタイム用は save_api_key=False でも api_key を保持する。"""
    values = _make_values(local_api_key="rt-key", save_api_key=False)
    cfg = build_ai_config_for_runtime(values)
    assert cfg.local.api_key == "rt-key"


# ---------------------------------------------------------------------------
# build_ai_config_for_save
# ---------------------------------------------------------------------------


def test_build_ai_config_for_save_keeps_api_key_when_save_on() -> None:
    """🔵 save_api_key=True なら api_key はフォーム値のまま保持される。"""
    values = _make_values(local_api_key="persist-me", save_api_key=True)
    cfg = build_ai_config_for_save(values)
    assert cfg.local.api_key == "persist-me"


def test_build_ai_config_for_save_blanks_api_key_when_save_off() -> None:
    """🔵 save_api_key=False なら api_key を空文字に置換する (YAML から省略させる)。"""
    values = _make_values(local_api_key="should-not-persist", save_api_key=False)
    cfg = build_ai_config_for_save(values)
    assert cfg.local.api_key == ""
    # 他フィールドは保持
    assert cfg.local.base_url == values.local_base_url
    assert cfg.local.model == values.local_model
    assert cfg.cloud.model == values.cloud_model
    assert cfg.provider == values.provider


# ---------------------------------------------------------------------------
# validate_ai_form
# ---------------------------------------------------------------------------


def test_validate_ai_form_empty_base_url() -> None:
    values = _make_values(local_base_url="")
    assert validate_ai_form(values) == "base_url is empty"


def test_validate_ai_form_invalid_scheme() -> None:
    values = _make_values(local_base_url="ftp://example/")
    assert validate_ai_form(values) == "base_url must start with http(s)://"


def test_validate_ai_form_local_model_empty() -> None:
    values = _make_values(provider="local", local_model="")
    assert validate_ai_form(values) == "model is empty"


def test_validate_ai_form_cloud_model_empty() -> None:
    values = _make_values(provider="cloud", cloud_model="")
    assert validate_ai_form(values) == "model is empty"


def test_validate_ai_form_all_valid_returns_none() -> None:
    values = _make_values(
        provider="local",
        local_base_url="http://localhost:1234/v1",
        local_model="lmstudio-community/Llama-3.2-3B-Instruct",
        local_api_key="",
        cloud_model="anthropic/claude-sonnet-4",
    )
    assert validate_ai_form(values) is None


def test_validate_ai_form_empty_api_key_is_ok() -> None:
    """🔵 LM Studio 互換: api_key 空文字は OK。"""
    values = _make_values(local_api_key="")
    assert validate_ai_form(values) is None


def test_validate_ai_form_https_localhost_is_ok() -> None:
    """🔵 https スキームも許容される。"""
    values = _make_values(local_base_url="https://localhost:1234/v1")
    assert validate_ai_form(values) is None
