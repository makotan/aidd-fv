---
id: "004"
title: "_HermesAdapter で last_error を保持"
status: done
priority: 1
dependencies: ["003"]
estimated_complexity: medium
---

# Task: _HermesAdapter で last_error を保持

## Goal

`_HermesAdapter` に `_provider` / `_base_url` / `_last_error` フィールドを追加し、`chat()` で `AICallError` 発生時に `_last_error` を保存する。対応する property を実装し Protocol を満たす。

## Interfaces

```python
@dataclass
class _HermesAdapter:
    _model: str
    _hermes: Any
    _provider: str = "cloud"                              # 🔵 デフォルト cloud (互換性維持)
    _base_url: str | None = None                          # 🔵 local 時に値あり
    _history: list[ChatTurn] = field(default_factory=list)
    _last_error: AIErrorInfo | None = None                # 🔵 直近 chat 失敗

    @property
    def model(self) -> str: ...                           # 既存
    @property
    def history(self) -> list[ChatTurn]: ...              # 既存
    @property
    def provider(self) -> str:                            # 🔵 新規
        return self._provider
    @property
    def base_url(self) -> str | None:                     # 🔵 新規
        return self._base_url
    @property
    def last_error(self) -> AIErrorInfo | None:           # 🔵 新規
        return self._last_error

    def chat(self, message: str, *, ...) -> str:
        # 🔵 PRD §3.1 FR-04: AICallError 発生時に raise 前に _last_error を保存
        ...
        try:
            response = self._hermes.chat(prompt)
        except Exception as exc:  # noqa: BLE001
            self._last_error = AIErrorInfo(
                message=str(exc),
                timestamp=datetime.now(UTC).isoformat(),
            )
            raise AICallError(str(exc)) from exc
        ...
```

## Test Strategy

- [ ] `_HermesAdapter` に `_provider="local"`, `_base_url="http://x"` を渡して生成し、property 経由で取得できる
- [ ] `_HermesAdapter` のデフォルトで `provider == "cloud"`, `base_url is None`, `last_error is None`
- [ ] `chat()` 成功時、`last_error` は `None` のまま
- [ ] `chat()` で hermes が例外を投げた場合、`AICallError` が raise される **かつ** `last_error.message == 例外メッセージ`、`timestamp` が ISO 8601 形式の文字列
- [ ] 連続して chat() 失敗した場合、`last_error` は最新の失敗で上書きされる
- [ ] `chat()` 成功後の `last_error` は更新されない（PRD: 「直近のエラー」は失敗時のみ更新する仕様）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/ai_agent.py:122-155`（既存 `_HermesAdapter`）
- `datetime` インポート追加: `from datetime import UTC, datetime`（Python 3.12 で `UTC` 利用可）
- 既存 `chat()` の構造を維持しつつ、`except` ブロックに `self._last_error = ...` を追加するだけの最小差分
- `_provider` のデフォルトを `"cloud"` にする理由: 既存テストが `_HermesAdapter(_model=..., _hermes=...)` で生成している場合の後方互換
- `last_error` を「成功時にクリアするか」は PRD で明示なし → **クリアしない**（PRD §10.1 「直近の通信エラー」は最後に発生した失敗の表示が目的）
- 行長 88 文字

## Files

- 変更: `src/aidd_fv/services/ai_agent.py`
- テスト: `tests/test_ai_agent.py`（既存ファイル）
