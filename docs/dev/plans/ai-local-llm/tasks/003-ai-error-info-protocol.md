---
id: "003"
title: "AIErrorInfo dataclass と AIAgent Protocol 拡張"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AIErrorInfo dataclass と AIAgent Protocol 拡張

## Goal

`services/ai_agent.py` に `AIErrorInfo` dataclass を追加し、`AIAgent` Protocol に `provider`, `base_url`, `last_error` の3 property を追加する。既存実装が壊れないよう Protocol への追加は property のみとする。

## Interfaces

```python
@dataclass
class AIErrorInfo:                                     # 🔵 PRD §5.3
    """直近の通信エラー情報。"""
    message: str                                       # 例外メッセージ
    timestamp: str                                     # ISO 8601 文字列 (datetime.isoformat())

class AIAgent(Protocol):
    def chat(self, message: str, *, ...) -> str: ...   # 既存
    @property
    def model(self) -> str: ...                        # 既存
    @property
    def history(self) -> list[ChatTurn]: ...           # 既存
    @property
    def provider(self) -> str: ...                     # 🔵 新規 "local" | "cloud"
    @property
    def base_url(self) -> str | None: ...              # 🔵 新規 local 時に非 None 想定
    @property
    def last_error(self) -> AIErrorInfo | None: ...    # 🔵 新規
```

## Test Strategy

- [ ] `AIErrorInfo(message="x", timestamp="2026-04-27T13:42:15")` がフィールド値を保持する
- [ ] `AIErrorInfo` が dataclass であり、等価比較が成立する
- [ ] Protocol に `provider`, `base_url`, `last_error` property が定義されている（`hasattr` で確認）
- [ ] エッジケース: `AIErrorInfo` の timestamp は文字列のみ（datetime 型は受けない）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/ai_agent.py:51-67`（既存 Protocol）
- `AIErrorInfo` は frozen にしなくてよい（`_HermesAdapter` で再代入する用途のため、シンプルな dataclass）
- timestamp は `datetime.now(UTC).isoformat()` 等で生成する想定（生成は次タスク 004 の責務）
- Protocol への property 追加は既存実装 `_HermesAdapter` の structural typing を満たさなくなるが、本タスクでは Protocol 定義のみで OK（実装は 004 で対応）
- 行長 88 文字

## Files

- 変更: `src/aidd_fv/services/ai_agent.py`
- テスト: `tests/test_ai_agent.py`（既存ファイルに追加） または `tests/test_ai_agent_protocol.py`
