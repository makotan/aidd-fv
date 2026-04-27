"""ai-local-llm タスク010: 統合エンドツーエンドテスト.

Plan: docs/dev/plans/ai-local-llm/tasks/010-integration-tests-and-back-compat.md

PRD §7.2 のテストカテゴリの統合経路を確認するための新規テスト群。
個別単体テストはタスク001〜009 で追加済み。本ファイルはそれらの**接続点**を
end-to-end の最小構成で組み合わせて確認する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from aidd_fv.cli import app
from aidd_fv.commands import tui as tui_module
from aidd_fv.services import ai_agent
from aidd_fv.services.ai_agent import (
    AICallError,
    create_ai_agent,
)
from aidd_fv.services.config import (
    AICloudConfig,
    AIConfig,
    AILocalConfig,
    AppConfig,
    CURRENT_VERSION,
    load_config,
    save_config,
)

runner = CliRunner()


# ---------------------------------------------------------------------------
# テスト用ヘルパ
# ---------------------------------------------------------------------------


def _set_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path に向けて、想定 config.yaml パスを返す。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "aidd-fv" / "config.yaml"


def _clear_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """🔵 API キー env を全て unset (cloud 経路の None 動作確認用)。"""
    for key in ai_agent.API_KEY_ENV_VARS:
        monkeypatch.delenv(key, raising=False)


class _FakeHermes:
    """🔵 hermes-agent.Agent のスタンドイン (kwargs を保持し、chat を fake する)。"""

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    def chat(self, prompt: str) -> str:
        return f"echo: {prompt}"


class _FakeTuiApp:
    """🔵 TuiApp 起動 (.run()) を阻止しつつ、引数を観測するためのダミー。"""

    instances: list[_FakeTuiApp] = []

    def __init__(
        self,
        *,
        root_path: Path,
        agent: Any | None,
        show_hidden: bool,
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.root_path = root_path
        self.agent = agent
        self.show_hidden = show_hidden
        self.ai_config = ai_config
        self.config_path = config_path
        self.run_called = False
        _FakeTuiApp.instances.append(self)

    def run(self) -> None:
        self.run_called = True


@pytest.fixture(autouse=True)
def _reset_fake_instances() -> None:
    _FakeTuiApp.instances = []


# ---------------------------------------------------------------------------
# 1) save_config → load_config ラウンドトリップ統合
# ---------------------------------------------------------------------------


def test_integration_save_load_roundtrip_preserves_ai_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: AIConfig を含む AppConfig が save → load で完全復元される。

    タスク 001/002 の単体テストは個別フィールドを検証しているが、本テストは
    全フィールド非デフォルト値での round-trip を一括で検証する。
    """
    _set_xdg(monkeypatch, tmp_path)
    original = AppConfig(
        version=CURRENT_VERSION,
        tree_width=42,
        right_width=33,
        right_visible=False,
        theme="my-theme",
        ai=AIConfig(
            provider="local",
            local=AILocalConfig(
                base_url="http://x:9999/v1",
                model="custom-model",
                api_key="some-key",
            ),
            cloud=AICloudConfig(model="anthropic/claude-3-opus"),
        ),
    )
    save_config(original)

    loaded, warnings = load_config()
    assert loaded == original
    assert warnings == []


# ---------------------------------------------------------------------------
# 2) Config → load_config → AppConfig.ai → create_ai_agent → _HermesAdapter
# ---------------------------------------------------------------------------


def test_integration_config_to_agent_local_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: ai セクション付き YAML を書き、load_config 経由で取得した
    AIConfig を create_ai_agent に渡すと、env API キー無しでも _HermesAdapter
    (provider="local", base_url=...) が返る。
    """
    _clear_api_keys(monkeypatch)
    _set_xdg(monkeypatch, tmp_path)

    # 🔵 ai セクション付き AppConfig を保存 (round-trip 経路を信頼)
    original = AppConfig(
        version=CURRENT_VERSION,
        tree_width=30,
        right_width=40,
        ai=AIConfig(
            provider="local",
            local=AILocalConfig(
                base_url="http://lmstudio:1234/v1",
                model="my-local-model",
            ),
        ),
    )
    save_config(original)

    cfg, warnings = load_config()
    assert warnings == []
    assert cfg.ai is not None

    # 🔵 hermes 生成は fake で差し替え (実 hermes 依存を排除)。
    captured: dict[str, Any] = {}

    def fake_factory(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> _FakeHermes:
        captured["model"] = model
        captured["base_url"] = base_url
        captured["api_key"] = api_key
        return _FakeHermes()

    monkeypatch.setattr(ai_agent, "_create_hermes", fake_factory)

    agent = create_ai_agent(cfg.ai)
    assert agent is not None
    assert agent.provider == "local"
    assert agent.base_url == "http://lmstudio:1234/v1"
    assert agent.model == "my-local-model"
    assert agent.last_error is None
    # 🔵 hermes に渡された値も config 由来であること
    assert captured["model"] == "my-local-model"
    assert captured["base_url"] == "http://lmstudio:1234/v1"


def test_integration_config_to_agent_cloud_without_api_key_returns_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: provider=cloud かつ env API キー無しのとき、create_ai_agent
    は None を返す (cloud 経路の env キー必須要件)。
    """
    _clear_api_keys(monkeypatch)
    _set_xdg(monkeypatch, tmp_path)

    cfg = AppConfig(
        version=CURRENT_VERSION,
        tree_width=30,
        right_width=40,
        ai=AIConfig(provider="cloud"),
    )
    save_config(cfg)

    loaded, warnings = load_config()
    assert warnings == []
    assert loaded.ai is not None and loaded.ai.provider == "cloud"

    agent = create_ai_agent(loaded.ai)
    assert agent is None


def test_integration_chat_failure_records_last_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: local 経路で hermes.chat が例外を投げた場合、AICallError
    が raise されつつ last_error に保存される (連続失敗で上書き)。
    """
    _clear_api_keys(monkeypatch)
    _set_xdg(monkeypatch, tmp_path)

    class _FailingHermes:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.fail_messages = ["first error", "second error"]

        def chat(self, prompt: str) -> str:
            raise RuntimeError(self.fail_messages.pop(0))

    failing = _FailingHermes()

    def fake_factory(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> _FailingHermes:
        return failing

    monkeypatch.setattr(ai_agent, "_create_hermes", fake_factory)

    agent = create_ai_agent(AIConfig(provider="local"))
    assert agent is not None

    with pytest.raises(AICallError):
        agent.chat("hello")
    assert agent.last_error is not None
    assert agent.last_error.message == "first error"
    first_ts = agent.last_error.timestamp

    with pytest.raises(AICallError):
        agent.chat("hello again")
    assert agent.last_error is not None
    # 🔵 連続失敗で上書きされていること
    assert agent.last_error.message == "second error"
    # 🔵 ISO 8601 形式 (例: 2026-04-27T...)
    assert "T" in first_ts


# ---------------------------------------------------------------------------
# 3) tui CLI → load_config → TuiApp への ai_config 伝搬
# ---------------------------------------------------------------------------


def test_integration_tui_cli_propagates_ai_config_to_tuiapp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: 一時 config.yaml を書いて aidd-fv tui を CliRunner で実行し、
    TuiApp に ai_config と config_path が伝搬されること。

    TuiApp.run() は _FakeTuiApp で阻止し、コンストラクタ引数を観測する。
    """
    cfg_path = _set_xdg(monkeypatch, tmp_path)
    monkeypatch.setattr(tui_module, "TuiApp", _FakeTuiApp)

    # 🔵 既知の AIConfig を含む YAML を物理的に書き出す
    original = AppConfig(
        version=CURRENT_VERSION,
        tree_width=30,
        right_width=40,
        ai=AIConfig(
            provider="local",
            local=AILocalConfig(
                base_url="http://propagated:7777/v1",
                model="propagated-model",
            ),
        ),
    )
    save_config(original)
    assert cfg_path.exists()

    # 🔵 hermes 生成は fake で差し替え (本テストは伝搬経路のみ検証)
    monkeypatch.setattr(
        ai_agent,
        "_create_hermes",
        lambda model, *, base_url=None, api_key=None: _FakeHermes(),
    )

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0, result.stdout
    assert len(_FakeTuiApp.instances) == 1
    instance = _FakeTuiApp.instances[0]
    assert instance.run_called is True
    # 🔵 CLI 経由で渡された ai_config が config 値そのもの
    assert instance.ai_config == original.ai
    assert instance.config_path == cfg_path
    # 🔵 agent も生成されている (None でない)
    assert instance.agent is not None


def test_integration_tui_cli_cli_override_takes_precedence_over_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """🔵 タスク010: --ai-base-url が config 上の base_url より優先されることを
    create_ai_agent の base_url_override 経由で確認する。
    """
    _set_xdg(monkeypatch, tmp_path)
    monkeypatch.setattr(tui_module, "TuiApp", _FakeTuiApp)

    save_config(
        AppConfig(
            version=CURRENT_VERSION,
            tree_width=30,
            right_width=40,
            ai=AIConfig(
                provider="local",
                local=AILocalConfig(base_url="http://from-config/v1"),
            ),
        )
    )

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(
        ai_config: AIConfig | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        captured["ai_config"] = ai_config
        captured["provider_override"] = provider_override
        captured["base_url_override"] = base_url_override
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(
        app,
        [
            "tui",
            "--ai-base-url",
            "http://override:1/v1",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0, result.stdout
    # 🔵 ai_config 自体は config 由来の値、override は別引数で渡る
    assert captured["ai_config"] is not None
    assert captured["ai_config"].local.base_url == "http://from-config/v1"
    assert captured["base_url_override"] == "http://override:1/v1"
    assert captured["enabled"] is True
