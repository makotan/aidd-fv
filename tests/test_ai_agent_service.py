"""ai_agent service のテスト (hermes 実呼び出し無し)."""

from __future__ import annotations

from typing import Any

import pytest

from aidd_fv.services import ai_agent
from aidd_fv.services.ai_agent import (
    AIAgent,
    AICallError,
    AIErrorInfo,
    ChatTurn,
    DEFAULT_MODEL,
    FileContext,
    create_ai_agent,
    detect_api_key_present,
)
from aidd_fv.services.config import AIConfig, AICloudConfig, AILocalConfig


def _clear_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ai_agent.API_KEY_ENV_VARS:
        monkeypatch.delenv(key, raising=False)


class _FakeHermes:
    """hermes-agent.Agent のスタンドイン. 受け取った kwargs を保持する."""

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.calls: list[str] = []
        self.responses: list[str] = []

    def chat(self, prompt: str) -> str:
        self.calls.append(prompt)
        if self.responses:
            return self.responses.pop(0)
        return f"echo: {prompt}"


def _install_fake_hermes(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Any]:
    """`_create_hermes` を差し替え、生成された fake 参照を holder に格納する."""
    holder: dict[str, Any] = {
        "fake": None,
        "model": None,
        "base_url": None,
        "api_key": None,
    }

    def fake_factory(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> _FakeHermes:
        fake = _FakeHermes(
            model=model,
            save_trajectories=ai_agent.FORCED_SAVE_TRAJECTORIES,
            disabled_toolsets=ai_agent.FORCED_DISABLED_TOOLSETS,
            skip_memory=ai_agent.FORCED_SKIP_MEMORY,
            skip_context_files=ai_agent.FORCED_SKIP_CONTEXT_FILES,
            base_url=base_url,
            api_key=api_key,
        )
        holder["fake"] = fake
        holder["model"] = model
        holder["base_url"] = base_url
        holder["api_key"] = api_key
        return fake

    monkeypatch.setattr(ai_agent, "_create_hermes", fake_factory)
    return holder


# 🔵 Intent: cloud 経路を取りたい既存テスト用の AIConfig を返すヘルパ。
def _cloud_config() -> AIConfig:
    return AIConfig(provider="cloud", local=AILocalConfig(), cloud=AICloudConfig())


def test_no_api_key_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    # 🔵 Intent: タスク005 後の cloud 経路で env キー未設定なら None。
    _clear_api_keys(monkeypatch)
    assert create_ai_agent(_cloud_config()) is None


def test_disabled_returns_none_even_with_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    _install_fake_hermes(monkeypatch)
    assert create_ai_agent(_cloud_config(), enabled=False) is None


def test_detect_api_key_present_with_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    assert detect_api_key_present() is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert detect_api_key_present() is True


def test_forced_parameters_are_passed_to_hermes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: cloud 経路で強制パラメータが hermes に渡る。
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config())
    assert agent is not None

    fake = holder["fake"]
    assert isinstance(fake, _FakeHermes)
    kwargs = fake.kwargs
    assert kwargs["save_trajectories"] is False
    assert kwargs["disabled_toolsets"] == ("terminal",)
    assert kwargs["skip_memory"] is True
    assert kwargs["skip_context_files"] is True
    assert kwargs["model"] == DEFAULT_MODEL


def test_custom_model_is_propagated(monkeypatch: pytest.MonkeyPatch) -> None:
    # 🔵 Intent: model_override が cloud 経路で hermes へ伝播する。
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config(), model_override="openai/gpt-4o-mini")
    assert agent is not None
    assert agent.model == "openai/gpt-4o-mini"

    fake = holder["fake"]
    assert isinstance(fake, _FakeHermes)
    assert fake.kwargs["model"] == "openai/gpt-4o-mini"


def test_chat_records_user_and_assistant_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config())
    assert agent is not None

    fake = holder["fake"]
    assert isinstance(fake, _FakeHermes)
    fake.responses = ["hello back"]

    response = agent.chat(
        "hello",
        file_context=FileContext(path="a.py", content_excerpt="x = 1"),
    )
    assert response == "hello back"
    assert agent.history == [
        ChatTurn(role="user", text="hello"),
        ChatTurn(role="assistant", text="hello back"),
    ]
    # file_context がプロンプトに含まれていること
    assert "a.py" in fake.calls[0]
    assert "x = 1" in fake.calls[0]


def test_history_grows_across_consecutive_chats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config())
    assert agent is not None
    fake = holder["fake"]
    assert isinstance(fake, _FakeHermes)
    fake.responses = ["r1", "r2"]

    agent.chat("first")
    agent.chat("second")

    assert len(agent.history) == 4
    assert agent.history[0] == ChatTurn(role="user", text="first")
    assert agent.history[1] == ChatTurn(role="assistant", text="r1")
    assert agent.history[2] == ChatTurn(role="user", text="second")
    assert agent.history[3] == ChatTurn(role="assistant", text="r2")


def test_hermes_import_failure_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    def raise_import_error(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> Any:
        raise ImportError("hermes-agent unavailable")

    monkeypatch.setattr(ai_agent, "_create_hermes", raise_import_error)
    assert create_ai_agent(_cloud_config()) is None


def test_chat_internal_exception_wraps_in_ai_call_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    class _BoomHermes:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def chat(self, _prompt: str) -> str:
            raise RuntimeError("boom")

    def factory(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> _BoomHermes:
        return _BoomHermes(model=model)

    monkeypatch.setattr(ai_agent, "_create_hermes", factory)
    agent = create_ai_agent(_cloud_config())
    assert agent is not None

    with pytest.raises(AICallError):
        agent.chat("hi")


# 🔵 実 hermes-agent パッケージからの import が成功することを担保するスモーク。
# `_create_hermes` を monkeypatch せず、本物の import 経路を一度も通さないと
# パッケージ構造変化（例: `hermes_agent` namespace 想定の取り違え）を検知できない。
def test_real_hermes_module_is_importable() -> None:
    from run_agent import AIAgent as HermesAIAgent

    assert callable(HermesAIAgent)


# 🔵 production の `_create_hermes` が強制パラメータを実 hermes クラスへ正しく
# 渡すかを、`run_agent.AIAgent` クラス自体を spy に差し替えて検証する。
# fake_factory 経由のテストでは production 側の `list(...)` 変換等を素通りしてしまう。
def test_create_hermes_passes_forced_params_to_real_class(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import run_agent

    captured: dict[str, Any] = {}

    class _SpyAgent:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(run_agent, "AIAgent", _SpyAgent)

    instance = ai_agent._create_hermes("anthropic/claude-sonnet-4")

    assert isinstance(instance, _SpyAgent)
    assert captured["model"] == "anthropic/claude-sonnet-4"
    assert captured["save_trajectories"] is False
    assert captured["disabled_toolsets"] == ["terminal"]
    assert captured["skip_memory"] is True
    assert captured["skip_context_files"] is True
    # 🔵 Intent: TUI 上で hermes-agent の初期化ログ(print)が画面汚染しないよう
    # quiet_mode=True が強制的に渡ること (FORCED_QUIET_MODE)。
    assert captured["quiet_mode"] is True


# 🔵 Intent: AIErrorInfo がフィールド値を保持し、dataclass 等価比較が成立する。
def test_ai_error_info_holds_fields() -> None:
    info = AIErrorInfo(message="x", timestamp="2026-04-27T13:42:15")
    assert info.message == "x"
    assert info.timestamp == "2026-04-27T13:42:15"


def test_ai_error_info_equality() -> None:
    a = AIErrorInfo(message="x", timestamp="2026-04-27T13:42:15")
    b = AIErrorInfo(message="x", timestamp="2026-04-27T13:42:15")
    c = AIErrorInfo(message="y", timestamp="2026-04-27T13:42:15")
    assert a == b
    assert a != c


# 🔵 Intent: AIErrorInfo は frozen ではないので属性再代入できる（次タスク 004 用途）。
def test_ai_error_info_is_mutable() -> None:
    info = AIErrorInfo(message="x", timestamp="2026-04-27T13:42:15")
    info.message = "y"
    assert info.message == "y"


# 🔵 Intent: AIAgent Protocol に provider/base_url/last_error が定義されている。
def test_ai_agent_protocol_has_new_properties() -> None:
    assert hasattr(AIAgent, "provider")
    assert hasattr(AIAgent, "base_url")
    assert hasattr(AIAgent, "last_error")


# 🔵 Intent: _HermesAdapter のデフォルトは cloud / None / None。
def test_hermes_adapter_defaults() -> None:
    fake = _FakeHermes()
    adapter = ai_agent._HermesAdapter(_model="m", _hermes=fake)
    assert adapter.provider == "cloud"
    assert adapter.base_url is None
    assert adapter.last_error is None


# 🔵 Intent: _provider="local", _base_url="http://x" を渡すと property で取得できる。
def test_hermes_adapter_local_provider_and_base_url() -> None:
    fake = _FakeHermes()
    adapter = ai_agent._HermesAdapter(
        _model="m",
        _hermes=fake,
        _provider="local",
        _base_url="http://x",
    )
    assert adapter.provider == "local"
    assert adapter.base_url == "http://x"


# 🔵 Intent: chat() 成功時 last_error は None のまま。
def test_chat_success_keeps_last_error_none() -> None:
    fake = _FakeHermes()
    fake.responses = ["ok"]
    adapter = ai_agent._HermesAdapter(_model="m", _hermes=fake)
    assert adapter.chat("hi") == "ok"
    assert adapter.last_error is None


# 🔵 Intent: chat() で例外発生時、AICallError raise + last_error が記録される。
def test_chat_failure_records_last_error() -> None:
    class _BoomHermes:
        def chat(self, _prompt: str) -> str:
            raise RuntimeError("boom")

    adapter = ai_agent._HermesAdapter(_model="m", _hermes=_BoomHermes())
    with pytest.raises(AICallError):
        adapter.chat("hi")
    assert adapter.last_error is not None
    assert adapter.last_error.message == "boom"
    # ISO 8601: 例 "2026-04-27T13:42:15.123456+00:00"
    assert "T" in adapter.last_error.timestamp
    # datetime.fromisoformat でパースできる
    from datetime import datetime as _dt

    parsed = _dt.fromisoformat(adapter.last_error.timestamp)
    assert parsed is not None


# 🔵 Intent: 連続失敗で last_error は最新で上書きされる。
def test_chat_consecutive_failures_overwrite_last_error() -> None:
    class _SeqBoomHermes:
        def __init__(self) -> None:
            self.count = 0

        def chat(self, _prompt: str) -> str:
            self.count += 1
            raise RuntimeError(f"boom-{self.count}")

    adapter = ai_agent._HermesAdapter(_model="m", _hermes=_SeqBoomHermes())
    with pytest.raises(AICallError):
        adapter.chat("hi")
    first_ts = adapter.last_error.timestamp if adapter.last_error else None
    assert adapter.last_error is not None
    assert adapter.last_error.message == "boom-1"

    with pytest.raises(AICallError):
        adapter.chat("hi")
    assert adapter.last_error is not None
    assert adapter.last_error.message == "boom-2"
    # timestamp は文字列上書きされている (内容が変わっている可能性)
    assert first_ts is not None


# 🔵 Intent: chat() 成功後も last_error はクリアされない (PRD仕様)。
def test_chat_success_after_failure_does_not_clear_last_error() -> None:
    class _FlakyHermes:
        def __init__(self) -> None:
            self.calls = 0

        def chat(self, _prompt: str) -> str:
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("first-failure")
            return "ok"

    adapter = ai_agent._HermesAdapter(_model="m", _hermes=_FlakyHermes())
    with pytest.raises(AICallError):
        adapter.chat("hi")
    assert adapter.last_error is not None
    assert adapter.last_error.message == "first-failure"

    # 2回目は成功するが last_error はクリアされない
    assert adapter.chat("hi") == "ok"
    assert adapter.last_error is not None
    assert adapter.last_error.message == "first-failure"


# ---------------------------------------------------------------------------
# 🔵 Intent: タスク005 — create_ai_agent 拡張シグネチャの挙動を保証する。
# ---------------------------------------------------------------------------


def test_create_ai_agent_disabled_returns_none_new_signature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: enabled=False なら ai_config に関わらず None。
    _clear_api_keys(monkeypatch)
    _install_fake_hermes(monkeypatch)
    assert create_ai_agent(AIConfig(), enabled=False) is None


def test_create_ai_agent_local_skips_api_key_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: provider="local" なら env API キー無しでも _HermesAdapter 生成。
    _clear_api_keys(monkeypatch)
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(AIConfig())  # provider 既定 "local"
    assert agent is not None
    assert agent.provider == "local"
    assert agent.base_url == "http://localhost:1234/v1"
    assert agent.model == AILocalConfig().model

    # 🔵 base_url / api_key が _create_hermes へ渡っていること。
    # api_key 空文字は hermes-agent の制約 (`if api_key and base_url:`) で
    # 直接接続経路に入れないため、placeholder "lm-studio" に置換される。
    assert holder["base_url"] == "http://localhost:1234/v1"
    assert holder["api_key"] == "lm-studio"


def test_create_ai_agent_local_explicit_api_key_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: 明示的に api_key を設定した場合は placeholder で上書きしない。
    _clear_api_keys(monkeypatch)
    holder = _install_fake_hermes(monkeypatch)

    cfg = AIConfig(
        provider="local",
        local=AILocalConfig(api_key="my-real-key"),
    )
    agent = create_ai_agent(cfg)
    assert agent is not None
    assert holder["api_key"] == "my-real-key"


def test_create_ai_agent_local_base_url_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: base_url_override が AIConfig.local.base_url を上書きする。
    _clear_api_keys(monkeypatch)
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(
        AIConfig(),
        base_url_override="http://other:8000/v1",
    )
    assert agent is not None
    assert agent.base_url == "http://other:8000/v1"
    assert holder["base_url"] == "http://other:8000/v1"


def test_create_ai_agent_cloud_with_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: provider="cloud" + env キーあり → _provider="cloud", _base_url=None。
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config())
    assert agent is not None
    assert agent.provider == "cloud"
    assert agent.base_url is None
    # 🔵 cloud 経路では base_url/api_key を hermes に渡さない (None)。
    assert holder["base_url"] is None
    assert holder["api_key"] is None


def test_create_ai_agent_cloud_without_api_key_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: provider="cloud" + env キー無し → None。
    _clear_api_keys(monkeypatch)
    _install_fake_hermes(monkeypatch)
    assert create_ai_agent(_cloud_config()) is None


def test_create_ai_agent_provider_override_to_cloud(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: provider_override="cloud" が ai_config.provider="local" を上書き。
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(AIConfig(), provider_override="cloud")
    assert agent is not None
    assert agent.provider == "cloud"
    assert agent.base_url is None


def test_create_ai_agent_model_override_local(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: model_override が local 経路の model を上書きする。
    _clear_api_keys(monkeypatch)
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(AIConfig(), model_override="custom/model")
    assert agent is not None
    assert agent.model == "custom/model"
    assert holder["model"] == "custom/model"


def test_create_ai_agent_model_override_cloud(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: model_override が cloud 経路の model を上書きする。
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(_cloud_config(), model_override="custom/cloud-model")
    assert agent is not None
    assert agent.model == "custom/cloud-model"
    assert holder["model"] == "custom/cloud-model"


def test_create_ai_agent_ai_config_none_uses_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: ai_config=None でも既定 AIConfig() で動く (provider="local")。
    _clear_api_keys(monkeypatch)
    _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(None)
    assert agent is not None
    assert agent.provider == "local"
    assert agent.base_url == "http://localhost:1234/v1"


def test_create_ai_agent_local_import_error_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: hermes-agent ImportError → None (local 経路でも適用)。
    _clear_api_keys(monkeypatch)

    def raise_import(
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> Any:
        raise ImportError("missing")

    monkeypatch.setattr(ai_agent, "_create_hermes", raise_import)
    assert create_ai_agent(AIConfig()) is None


def test_create_ai_agent_unknown_provider_falls_back_to_cloud(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: 未知 provider は cloud にフォールバック (一貫性のある実装)。
    _clear_api_keys(monkeypatch)
    _install_fake_hermes(monkeypatch)
    # env キー無しなので cloud フォールバックは None
    cfg = AIConfig(provider="local")
    assert create_ai_agent(cfg, provider_override="bogus") is None

    # env キーありなら cloud として _HermesAdapter 生成 (_base_url=None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    agent = create_ai_agent(cfg, provider_override="bogus")
    assert agent is not None
    assert agent.provider == "cloud"
    assert agent.base_url is None


def test_create_hermes_passes_base_url_and_api_key_kwargs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: _create_hermes が base_url/api_key を kwargs として hermes に渡す。
    import run_agent

    captured: dict[str, Any] = {}

    class _SpyAgent:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(run_agent, "AIAgent", _SpyAgent)

    ai_agent._create_hermes(
        "openai/gpt-4o-mini",
        base_url="http://localhost:1234/v1",
        api_key="",
    )

    assert captured["base_url"] == "http://localhost:1234/v1"
    assert captured["api_key"] == ""


def test_create_hermes_omits_base_url_and_api_key_when_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: None 指定なら kwargs に積まない (受け取らない hermes 互換)。
    import run_agent

    captured: dict[str, Any] = {}

    class _SpyAgent:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(run_agent, "AIAgent", _SpyAgent)

    ai_agent._create_hermes("anthropic/claude-sonnet-4")

    assert "base_url" not in captured
    assert "api_key" not in captured
