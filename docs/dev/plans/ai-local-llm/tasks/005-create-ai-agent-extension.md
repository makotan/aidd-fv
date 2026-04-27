---
id: "005"
title: "create_ai_agent の引数拡張と LM Studio 経路追加"
status: done
priority: 1
dependencies: ["001", "004"]
estimated_complexity: medium
---

# Task: create_ai_agent の引数拡張と LM Studio 経路追加

## Goal

`create_ai_agent` を `(ai_config, *, enabled, provider_override, base_url_override, model_override)` シグネチャに拡張し、provider=local 時に env API キー検出をスキップして LM Studio (空 API キー可) 経路で生成できるようにする。

## Interfaces

```python
def create_ai_agent(
    ai_config: AIConfig | None = None,                    # 🔵
    *,
    enabled: bool = True,                                  # 🔵 既存互換
    provider_override: str | None = None,                  # 🔵 CLI --ai-provider
    base_url_override: str | None = None,                  # 🔵 CLI --ai-base-url
    model_override: str | None = None,                     # 🔵 CLI --model 互換
) -> AIAgent | None:
    """
    挙動:
      enabled=False                                  → None
      ai_config is None                              → AIConfig() を使用
      provider 解決: provider_override or ai_config.provider
      provider == "local":
        env API キー検出をスキップ
        base_url = base_url_override or ai_config.local.base_url
        api_key  = ai_config.local.api_key  (空文字許容)
        model    = model_override or ai_config.local.model
        _provider="local", _base_url=base_url で _HermesAdapter を生成
      provider == "cloud":
        detect_api_key_present() == False → None
        base_url = None
        api_key  = None  (env から hermes-agent が拾う前提)
        model    = model_override or ai_config.cloud.model
        _provider="cloud", _base_url=None で _HermesAdapter を生成
      hermes-agent ImportError → None
    """

def _create_hermes(
    model: str,
    *,
    base_url: str | None = None,                           # 🔵 拡張
    api_key: str | None = None,                            # 🔵 拡張
) -> Any: ...
```

## Test Strategy

- [ ] `enabled=False` → `None`
- [ ] `provider="local"`, env API キー無し → `_HermesAdapter` が生成される（`_provider == "local"`, `_base_url == "http://localhost:1234/v1"`, `_model == ai_config.local.model`）
- [ ] `provider="local"`, `base_url_override="http://other:8000/v1"` → `_base_url` が override 値
- [ ] `provider="cloud"`, env API キーあり → `_HermesAdapter`（`_provider == "cloud"`, `_base_url is None`）
- [ ] `provider="cloud"`, env API キー無し → `None`
- [ ] `provider_override="cloud"` で ai_config.provider="local" を上書きできる
- [ ] `model_override="custom/model"` で local/cloud 双方の model を上書きできる
- [ ] `ai_config is None` でも既定 `AIConfig()` で動作する（provider="local"）
- [ ] hermes-agent `ImportError` → `None`（既存挙動維持）
- [ ] エッジケース: `provider` が `"local"`/`"cloud"` 以外（例: 未知の値）→ ValueError あるいは fallback to "local"（実装で一貫させテストで保証）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/ai_agent.py:74-92`（`_create_hermes`）, `158-180`（既存 `create_ai_agent`）
- `_create_hermes` の hermes 呼び出しに `base_url=base_url` と `api_key=api_key` を kwargs で**条件付き**追加（None のときは渡さない、または None を許容するかは hermes-agent の API 仕様確認後に決める）
  - 🟡 hermes-agent の `run_agent.AIAgent` が `base_url`/`api_key` を kwargs で受けるかは実装時に確認。受けない場合は環境変数 `OPENAI_API_BASE` / `OPENAI_API_KEY` 経由のセットアップを検討
- 既存テスト互換: `create_ai_agent(model="...", enabled=...)` の呼び出し形は破壊するため、`tui.py`（タスク 007）を必ず同 PR 内で更新する
- `_HermesAdapter` 生成時に `_provider` / `_base_url` を渡す
- 行長 88 文字、絶対インポート

## Files

- 変更: `src/aidd_fv/services/ai_agent.py`
- テスト: `tests/test_ai_agent.py`
