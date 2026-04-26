"""ai_agent service のテスト (hermes 実呼び出し無し)."""

from __future__ import annotations

from typing import Any

import pytest

from agent_tsumiki.services import ai_agent
from agent_tsumiki.services.ai_agent import (
    AICallError,
    ChatTurn,
    DEFAULT_MODEL,
    FileContext,
    create_ai_agent,
    detect_api_key_present,
)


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
) -> dict[str, _FakeHermes | str | None]:
    """`_create_hermes` を差し替え、生成された fake 参照を holder に格納する."""
    holder: dict[str, _FakeHermes | str | None] = {
        "fake": None,
        "model": None,
    }

    def fake_factory(model: str) -> _FakeHermes:
        fake = _FakeHermes(
            model=model,
            save_trajectories=ai_agent.FORCED_SAVE_TRAJECTORIES,
            disabled_toolsets=ai_agent.FORCED_DISABLED_TOOLSETS,
            skip_memory=ai_agent.FORCED_SKIP_MEMORY,
            skip_context_files=ai_agent.FORCED_SKIP_CONTEXT_FILES,
        )
        holder["fake"] = fake
        holder["model"] = model
        return fake

    monkeypatch.setattr(ai_agent, "_create_hermes", fake_factory)
    return holder


def test_no_api_key_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_api_keys(monkeypatch)
    assert create_ai_agent() is None


def test_disabled_returns_none_even_with_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    _install_fake_hermes(monkeypatch)
    assert create_ai_agent(enabled=False) is None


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
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent()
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
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    holder = _install_fake_hermes(monkeypatch)

    agent = create_ai_agent(model="openai/gpt-4o-mini")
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

    agent = create_ai_agent()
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

    agent = create_ai_agent()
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

    def raise_import_error(model: str) -> Any:
        raise ImportError("hermes-agent unavailable")

    monkeypatch.setattr(ai_agent, "_create_hermes", raise_import_error)
    assert create_ai_agent() is None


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

    def factory(model: str) -> _BoomHermes:
        return _BoomHermes(model=model)

    monkeypatch.setattr(ai_agent, "_create_hermes", factory)
    agent = create_ai_agent()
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
