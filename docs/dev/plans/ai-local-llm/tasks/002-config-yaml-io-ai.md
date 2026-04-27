---
id: "002"
title: "load_config / save_config を ai セクション対応"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: load_config / save_config を ai セクション対応

## Goal

`load_config` で YAML の `ai` セクションを読み込み `AIConfig` を構築し、`save_config` で書き出す。型不正は警告 + 既定値フォールバック、欠落時は `AppConfig.ai = None`（既存 YAML 互換）。

## Interfaces

```python
# 警告メッセージ追加
_WARN_AI_INVALID: str = "config.yaml の ai セクションが不正、既定値で起動"  # 🔵

# load_config の追加挙動 (戻り型は既存通り):
def load_config() -> tuple[AppConfig, list[str]]:
    """
    ai セクション処理:
      キー欠落                 → ai=None, 警告なし
      ai が dict 以外           → ai=None, [_WARN_AI_INVALID]
      provider が "local"|"cloud" 以外  → 既定 AIConfig, [_WARN_AI_INVALID]  # 🔵
      local/cloud が dict 以外   → 各既定 dataclass + [_WARN_AI_INVALID]      # 🔵
      local.base_url / model / api_key の型不正 → 既定値 + [_WARN_AI_INVALID]
      cloud.model の型不正        → 既定値 + [_WARN_AI_INVALID]
    """

# save_config の追加挙動:
def save_config(cfg: AppConfig) -> None:
    """
    payload に追加:
      cfg.ai is None              → "ai" キーを書かない                       # 🔵
      cfg.ai is not None          → "ai" セクションを書き出す                  # 🔵
        local.api_key が空文字     → "api_key" キーを省略してよい               # 🟡 PRD §5.2
    """
```

YAML スキーマ:

```yaml
ai:
  provider: "local"
  local:
    base_url: "http://localhost:1234/v1"
    model: "lmstudio-community/Llama-3.2-3B-Instruct"
    api_key: ""              # 空なら出力時に省略可
  cloud:
    model: "anthropic/claude-sonnet-4"
```

## Test Strategy

- [ ] `ai` セクションを含む YAML を `load_config` で読むと、`AppConfig.ai` が期待値の `AIConfig` になる
- [ ] `ai` セクション欠落の旧 YAML を読むと `AppConfig.ai is None`、警告なし（後方互換）
- [ ] `ai` の値が文字列等で dict でない場合 → `ai=None` + `[_WARN_AI_INVALID]`
- [ ] `ai.provider` が `"invalid"` の場合 → 既定 AIConfig + `[_WARN_AI_INVALID]`
- [ ] `ai.local.base_url` が int の場合 → 既定値 + `[_WARN_AI_INVALID]`
- [ ] `ai.cloud.model` が None の場合 → 既定値 + `[_WARN_AI_INVALID]`
- [ ] `save_config(cfg=AppConfig(..., ai=None))` → 出力 YAML に `ai:` キーが含まれない
- [ ] `save_config(cfg=AppConfig(..., ai=AIConfig()))` → 出力 YAML を再 `load_config` でラウンドトリップ可能
- [ ] `save_config` 後の `local.api_key=""` ケースで `api_key` キーが省略される（または空文字で残る、いずれかを実装上一貫させ、テストで保証）
- [ ] 既存 `tests/test_config_service.py` が引き続き PASS

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/config.py:180-313`（`load_config` / `save_config` 本体と既存警告パターン）
- 既存 `_WARN_*` の命名規則 (`_WARN_<対象>_INVALID`) に合わせる
- bool 厳格判定は既存 `_is_strict_int` と同じく必要なら `_is_strict_str` などローカルヘルパで実装
- `_read_right_visible` のようにセクション読みヘルパ `_read_ai_section(data: dict, warnings: list[str]) -> AIConfig | None` を切り出すと load_config 本体が肥大化しない
- 不正値検出時は「セクション全体を既定値」ではなく「該当フィールドのみ既定値」でもよいが、PRD §3.1 FR-03 は「警告 + 既定値」と簡潔なので、最初は**該当 dataclass 単位で既定値フォールバック**とするのが実装コストとテスト網羅のバランス良し
- 警告は重複して追加されない（同じセクション内で複数フィールド不正でも `_WARN_AI_INVALID` は一度だけ）
- 行長 88 文字、絶対インポート

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py` または新規 `tests/test_config_ai_io.py`
