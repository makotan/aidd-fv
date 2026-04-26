---
id: "004"
title: "services/ai_agent を実装（hermes ラッパ + ファクトリ）"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: services/ai_agent を実装（hermes ラッパ + ファクトリ）

## Goal

`hermes-agent` を強制パラメータでラップし、`AIAgent` Protocol と `create_ai_agent` ファクトリを提供する。API キー未設定 / `--no-ai` / hermes-agent インポート失敗時はファクトリが `None` を返し、UI 側で AI 機能のみ無効化できるようにする。

## Interfaces

```python
# src/agent_tsumiki/services/ai_agent.py
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Protocol


DEFAULT_MODEL: str = "anthropic/claude-sonnet-4"          # 🔵 FR-302
FORCED_SAVE_TRAJECTORIES: bool = False                    # 🔵 FR-402, NFR-102
FORCED_DISABLED_TOOLSETS: tuple[str, ...] = ("terminal",) # 🔵 FR-404, NFR-102
FORCED_SKIP_MEMORY: bool = True                           # 🔵 CON-009
FORCED_SKIP_CONTEXT_FILES: bool = True                    # 🔵 CON-009

API_KEY_ENV_VARS: tuple[str, ...] = (                     # 🔵 NFR-101
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
)


class AIAgentError(Exception):                            # 🔵
    """Base."""


class AIUnavailableError(AIAgentError):                   # 🔵
    """No API key, --no-ai, or hermes-agent import failure."""


class AICallError(AIAgentError):                          # 🔵
    """Wraps any failure during chat()."""


@dataclass
class FileContext:                                        # 🟡
    path: str
    content_excerpt: str  # 先頭 N 行など。N は呼び出し側で決定


@dataclass
class ChatTurn:                                           # 🔵 FR-203
    role: str            # "user" | "assistant"
    text: str


class AIAgent(Protocol):                                  # 🔵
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


def detect_api_key_present() -> bool:                     # 🔵
    return any(os.environ.get(k) for k in API_KEY_ENV_VARS)


def create_ai_agent(
    model: str | None = None,
    *,
    enabled: bool = True,
) -> AIAgent | None:                                      # 🔵
    """Returns None when:
    - enabled=False (--no-ai)
    - no API key in API_KEY_ENV_VARS
    - hermes-agent import fails
    Never raises for the missing-key path."""
```

### 実装方針（強制パラメータの取り扱い）

- `_HermesAdapter`（内部クラス）で hermes-agent の `Agent` クラスをラップする。コンストラクタで `save_trajectories=False`, `disabled_toolsets=("terminal",)`, `skip_memory=True`, `skip_context_files=True` を**ハードコード渡し**にし、外部から上書きできない構造にする。
- `chat()` 内でユーザーメッセージと `file_context` / `diff_context` を組み立てて hermes に渡し、レスポンス本文を返す。`history` は `ChatTurn` のリストで内部に保持し、`@property` で参照を返す（読み取り専用）。
- ファクトリは `try: import hermes_agent` で失敗したら `None` を返す。

## Test Strategy

- [ ] API キー未設定 + `enabled=True` で `create_ai_agent()` が `None`
- [ ] `enabled=False` なら API キーがあっても `None`
- [ ] `monkeypatch.setenv("ANTHROPIC_API_KEY", "...")` 等で `detect_api_key_present()` が True
- [ ] hermes を mock してインスタンス化時に `save_trajectories=False`, `disabled_toolsets=("terminal",)`, `skip_memory=True`, `skip_context_files=True` が**全て**渡されることを検証
- [ ] `create_ai_agent(model="openai/gpt-4o-mini")` でモデル文字列が hermes コンストラクタに伝搬
- [ ] `chat()` 後に `history` が `ChatTurn(role="user", ...)` と `ChatTurn(role="assistant", ...)` を含む
- [ ] 連続 `chat()` で履歴が成長する（同一 agent インスタンス内）
- [ ] hermes インポート失敗を simulate（`sys.modules["hermes_agent"] = None`）で `create_ai_agent()` が `None`
- [ ] `chat()` 内部例外で `AICallError` がラップされる

## Implementation Notes

- hermes-agent の API は import 時に確定する。実装では薄ラッパを介し、テストでは `monkeypatch.setattr(ai_agent, "_create_hermes", fake_factory)` のような注入ポイントを設ける。
- `file_context.content_excerpt` の長さ調整（先頭何行か）はサービス層では決定しない。呼び出し元（`AIChatPanel` / `AICommandPalette`）が決める。
- セキュリティ: API キーは環境変数からのみ参照、ログや trajectory ファイルへ書き出さない（FR-401, NFR-101, AC-021）。`save_trajectories=False` の strict 遵守を mock テストで保証する。
- AC-023 の `disabled_toolsets=("terminal",)` 遵守も mock テストで保証する。

## Files

- 新規: `src/agent_tsumiki/services/ai_agent.py`
- 新規: `tests/test_ai_agent_service.py`

## 関連要件

- FR-108, FR-202, FR-203, FR-205, FR-302, FR-303, FR-401, FR-402, FR-404
- NFR-101, NFR-102, NFR-201
- CON-008, CON-009
- AC-008, AC-017, AC-020, AC-021, AC-023
