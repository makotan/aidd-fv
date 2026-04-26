"""hermes-agent のラッパと AIAgent ファクトリ."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Protocol

# 🔵 タスク指示準拠: 既定モデル / 強制パラメータ / API キー env 一覧。
DEFAULT_MODEL: str = "anthropic/claude-sonnet-4"
FORCED_SAVE_TRAJECTORIES: bool = False
FORCED_DISABLED_TOOLSETS: tuple[str, ...] = ("terminal",)
FORCED_SKIP_MEMORY: bool = True
FORCED_SKIP_CONTEXT_FILES: bool = True

API_KEY_ENV_VARS: tuple[str, ...] = (
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
)


class AIAgentError(Exception):
    """Base."""


class AIUnavailableError(AIAgentError):
    """No API key, --no-ai, or hermes-agent import failure."""


class AICallError(AIAgentError):
    """Wraps any failure during chat()."""


@dataclass
class FileContext:
    """UI 層から渡されるファイルコンテキスト."""

    path: str
    content_excerpt: str


@dataclass
class ChatTurn:
    """会話履歴 1 ターン."""

    role: str  # "user" | "assistant"
    text: str


class AIAgent(Protocol):
    """UI から呼ばれる AI エージェントの公開インターフェース."""

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def history(self) -> list[ChatTurn]: ...


def detect_api_key_present() -> bool:
    # 🔵 タスク指示準拠: API_KEY_ENV_VARS のいずれかが非空なら True。
    return any(os.environ.get(k) for k in API_KEY_ENV_VARS)


def _create_hermes(model: str) -> Any:
    """hermes-agent の Agent インスタンスを生成する内部ファクトリ.

    🟡 推測: テスト時は monkeypatch でこの関数自体を差し替える注入ポイント。
    強制パラメータはここで**ハードコード**渡しにし、外部から上書きできない構造を担保する。
    """
    # 🔵 タスク指示準拠: import 失敗時は ImportError を伝搬し、
    # create_ai_agent が None を返す経路に分岐する。
    # 🟡 hermes-agent v0.11 はフラット構造で `run_agent.AIAgent` が本体。
    # disabled_toolsets は List[str] 期待のため tuple→list 変換する。
    from run_agent import AIAgent as HermesAIAgent  # type: ignore[import-not-found]

    return HermesAIAgent(
        model=model,
        save_trajectories=FORCED_SAVE_TRAJECTORIES,
        disabled_toolsets=list(FORCED_DISABLED_TOOLSETS),
        skip_memory=FORCED_SKIP_MEMORY,
        skip_context_files=FORCED_SKIP_CONTEXT_FILES,
    )


def _build_prompt(
    message: str,
    file_context: FileContext | None,
    diff_context: str | None,
) -> str:
    # 🟡 推測: file_context / diff_context をプロンプトに添付する素朴な整形。
    parts: list[str] = []
    if file_context is not None:
        parts.append(f"[file: {file_context.path}]\n{file_context.content_excerpt}")
    if diff_context is not None:
        parts.append(f"[diff]\n{diff_context}")
    parts.append(message)
    return "\n\n".join(parts)


def _extract_response_text(response: Any) -> str:
    # 🟡 推測: hermes のレスポンス型が確定しないため、文字列なら直接、
    # オブジェクトなら .text/.content/.message を順に試す。
    if isinstance(response, str):
        return response
    for attr in ("text", "content", "message"):
        value = getattr(response, attr, None)
        if isinstance(value, str):
            return value
    return str(response)


@dataclass
class _HermesAdapter:
    """hermes-agent の Agent をラップし AIAgent Protocol を満たす内部実装."""

    _model: str
    _hermes: Any
    _history: list[ChatTurn] = field(default_factory=list)

    @property
    def model(self) -> str:
        return self._model

    @property
    def history(self) -> list[ChatTurn]:
        # 🟡 推測: 読み取り目的で内部リストの参照を返す（コピーは呼び出し側責務）。
        return self._history

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str:
        # 🔵 タスク指示準拠: hermes 呼び出し失敗を AICallError にラップする。
        prompt = _build_prompt(message, file_context, diff_context)
        try:
            response = self._hermes.chat(prompt)
        except Exception as exc:  # noqa: BLE001
            raise AICallError(str(exc)) from exc
        text = _extract_response_text(response)
        self._history.append(ChatTurn(role="user", text=message))
        self._history.append(ChatTurn(role="assistant", text=text))
        return text


def create_ai_agent(
    model: str | None = None,
    *,
    enabled: bool = True,
) -> AIAgent | None:
    """AIAgent を生成するファクトリ.

    🔵 タスク指示準拠:
    - enabled=False
    - API キー未設定
    - hermes-agent import 失敗
    のいずれかで None を返す。missing-key 経路では決して raise しない。
    """
    if not enabled:
        return None
    if not detect_api_key_present():
        return None
    resolved_model = model if model is not None else DEFAULT_MODEL
    try:
        hermes = _create_hermes(resolved_model)
    except ImportError:
        return None
    return _HermesAdapter(_model=resolved_model, _hermes=hermes)
