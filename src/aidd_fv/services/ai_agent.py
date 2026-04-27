"""hermes-agent のラッパと AIAgent ファクトリ."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from aidd_fv.services.config import AIConfig

# 🔵 タスク指示準拠: 既定モデル / 強制パラメータ / API キー env 一覧。
DEFAULT_MODEL: str = "anthropic/claude-sonnet-4"
FORCED_SAVE_TRAJECTORIES: bool = False
FORCED_DISABLED_TOOLSETS: tuple[str, ...] = ("terminal",)
FORCED_SKIP_MEMORY: bool = True
FORCED_SKIP_CONTEXT_FILES: bool = True
# 🔵 Intent: hermes-agent は初期化時に `print()` で大量の情報ログ
# (🤖 AI Agent initialized / 🛠️ Loaded N tools / 📊 Context limit ...) を
# stdout に直接書き込む。Textual TUI 上では画面が崩れたり「エラーログっぽい」
# 文字列として混入して見えるため、TUI からの呼び出し時は quiet_mode=True で
# これらを抑止する。
FORCED_QUIET_MODE: bool = True

API_KEY_ENV_VARS: tuple[str, ...] = (
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
)

# 🔵 Intent: hermes-agent (run_agent.AIAgent) は `if api_key and base_url:` で
# 直接接続経路を選ぶため、空文字だと "No LLM provider configured" で失敗する。
# LM Studio は API キーを検証しないので、空文字時はこの placeholder を渡す。
LOCAL_API_KEY_PLACEHOLDER: str = "lm-studio"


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


# 🔵 Intent: 直近の通信エラー情報を保持する dataclass。
# frozen にしないのは、_HermesAdapter 側でエラー発生時に再代入する用途のため
# (次タスク 004 で実装側が代入する)。
@dataclass
class AIErrorInfo:
    """直近の通信エラー情報."""

    message: str  # 例外メッセージ
    timestamp: str  # ISO 8601 文字列 (datetime.isoformat())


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

    # 🔵 Intent: provider 種別 ("local" | "cloud")。UI 表示と分岐に使用。
    @property
    def provider(self) -> str: ...

    # 🔵 Intent: local 時の接続先 URL。cloud 時は None。
    @property
    def base_url(self) -> str | None: ...

    # 🔵 Intent: 直近の通信エラー情報。未発生時は None。
    @property
    def last_error(self) -> AIErrorInfo | None: ...


def detect_api_key_present() -> bool:
    # 🔵 タスク指示準拠: API_KEY_ENV_VARS のいずれかが非空なら True。
    return any(os.environ.get(k) for k in API_KEY_ENV_VARS)


def _create_hermes(
    model: str,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
) -> Any:
    """hermes-agent の Agent インスタンスを生成する内部ファクトリ.

    🟡 推測: テスト時は monkeypatch でこの関数自体を差し替える注入ポイント。
    強制パラメータはここで**ハードコード**渡しにし、外部から上書きできない構造を担保する。

    🔵 Intent: タスク005 — base_url / api_key は None 以外のときだけ kwargs に
    積んで hermes 側へ渡す。受け取らない hermes バージョンとの互換維持のため。
    """
    # 🔵 タスク指示準拠: import 失敗時は ImportError を伝搬し、
    # create_ai_agent が None を返す経路に分岐する。
    # 🟡 hermes-agent v0.11 はフラット構造で `run_agent.AIAgent` が本体。
    # disabled_toolsets は List[str] 期待のため tuple→list 変換する。
    from run_agent import AIAgent as HermesAIAgent  # type: ignore[import-not-found]

    extra_kwargs: dict[str, Any] = {}
    # 🔵 Intent: None 以外のときのみ kwargs に追加 (タスクファイル推奨)。
    if base_url is not None:
        extra_kwargs["base_url"] = base_url
    if api_key is not None:
        extra_kwargs["api_key"] = api_key

    return HermesAIAgent(
        model=model,
        save_trajectories=FORCED_SAVE_TRAJECTORIES,
        disabled_toolsets=list(FORCED_DISABLED_TOOLSETS),
        skip_memory=FORCED_SKIP_MEMORY,
        skip_context_files=FORCED_SKIP_CONTEXT_FILES,
        # 🔵 Intent: TUI 出力汚染防止のため hermes 側初期化ログを抑止する。
        quiet_mode=FORCED_QUIET_MODE,
        **extra_kwargs,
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
    # 🔵 Intent: provider 種別 ("local" | "cloud")。デフォルトは既存互換のため cloud。
    _provider: str = "cloud"
    # 🔵 Intent: local 時の接続先 URL。cloud 時は None。
    _base_url: str | None = None
    _history: list[ChatTurn] = field(default_factory=list)
    # 🔵 Intent: 直近 chat() 失敗時の AIErrorInfo。成功してもクリアしない。
    _last_error: AIErrorInfo | None = None

    @property
    def model(self) -> str:
        return self._model

    @property
    def history(self) -> list[ChatTurn]:
        # 🟡 推測: 読み取り目的で内部リストの参照を返す（コピーは呼び出し側責務）。
        return self._history

    # 🔵 Intent: AIAgent Protocol の provider プロパティ実装。
    @property
    def provider(self) -> str:
        return self._provider

    # 🔵 Intent: AIAgent Protocol の base_url プロパティ実装。
    @property
    def base_url(self) -> str | None:
        return self._base_url

    # 🔵 Intent: AIAgent Protocol の last_error プロパティ実装。
    @property
    def last_error(self) -> AIErrorInfo | None:
        return self._last_error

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
            # 🔵 Intent: PRD §3.1 FR-04 — raise 前に直近エラー情報を保存する。
            self._last_error = AIErrorInfo(
                message=str(exc),
                timestamp=datetime.now(UTC).isoformat(),
            )
            raise AICallError(str(exc)) from exc
        text = _extract_response_text(response)
        self._history.append(ChatTurn(role="user", text=message))
        self._history.append(ChatTurn(role="assistant", text=text))
        return text


def create_ai_agent(
    ai_config: AIConfig | None = None,
    *,
    enabled: bool = True,
    provider_override: str | None = None,
    base_url_override: str | None = None,
    model_override: str | None = None,
) -> AIAgent | None:
    """AIAgent を生成するファクトリ (タスク005 拡張シグネチャ).

    🔵 タスク指示準拠:
    - enabled=False                                  → None
    - ai_config is None                              → AIConfig() を使用
    - provider 解決: provider_override or ai_config.provider
    - provider == "local":
        env API キー検出をスキップ
        base_url = base_url_override or ai_config.local.base_url
        api_key  = ai_config.local.api_key  (空文字許容)
        model    = model_override or ai_config.local.model
    - provider == "cloud":
        detect_api_key_present() == False → None
        base_url = None / api_key = None (env から hermes が拾う想定)
        model    = model_override or ai_config.cloud.model
    - hermes-agent ImportError                       → None
    - 未知 provider                                  → "cloud" としてフォールバック
    """
    # 🔵 Intent: 明示的に AI 機能無効化された場合は何もせず None。
    if not enabled:
        return None

    # 🔵 Intent: ai_config 未指定なら既定 AIConfig() (provider="local" 想定)。
    effective_config = ai_config if ai_config is not None else AIConfig()

    # 🔵 Intent: provider_override が優先、次に ai_config.provider。
    provider = provider_override or effective_config.provider

    if provider == "local":
        # 🔵 Intent: local 経路は env API キー検出をスキップ。LM Studio は鍵不要。
        base_url = base_url_override or effective_config.local.base_url
        # 🔵 Intent: 空文字 api_key は LM Studio で許容されるが、hermes-agent は
        # `if api_key and base_url:` で直接接続経路を選ぶため空文字だと失敗する。
        # 設定上は空文字許容を維持し、hermes に渡す直前で placeholder に置換する。
        api_key = effective_config.local.api_key or LOCAL_API_KEY_PLACEHOLDER
        resolved_model = model_override or effective_config.local.model
        try:
            hermes = _create_hermes(
                resolved_model,
                base_url=base_url,
                api_key=api_key,
            )
        except ImportError:
            return None
        return _HermesAdapter(
            _model=resolved_model,
            _hermes=hermes,
            _provider="local",
            _base_url=base_url,
        )

    # 🔵 Intent: 未知 provider は cloud にフォールバック (一貫性のある挙動)。
    # cloud 経路: env API キーが無ければ None。base_url/api_key は明示渡ししない。
    if not detect_api_key_present():
        return None
    resolved_model = model_override or effective_config.cloud.model
    try:
        hermes = _create_hermes(resolved_model)
    except ImportError:
        return None
    return _HermesAdapter(
        _model=resolved_model,
        _hermes=hermes,
        _provider="cloud",
        _base_url=None,
    )
