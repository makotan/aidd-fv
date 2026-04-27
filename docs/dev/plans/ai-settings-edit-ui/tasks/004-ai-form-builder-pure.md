---
id: "004"
title: "フォーム値→AIConfig 純関数とバリデーション"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: フォーム値→AIConfig 純関数とバリデーション

## Goal

UI から切り離してテスト容易性を上げるため、フォーム値タプルから `AIConfig` を構築する純関数とバリデーション関数を新設する (PRD F1 / F3 / F8 / §7 単体テスト)。後続のフォーム UI (タスク 005) と Test/Save ハンドラ (タスク 006/007) はこの純関数群を呼ぶだけになるよう責務を切り出す。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen_ai_form.py (新規モジュール)
from __future__ import annotations
from dataclasses import dataclass
from aidd_fv.services.config import AIConfig, AILocalConfig, AICloudConfig

@dataclass(frozen=True)
class AIFormValues:
    """🔵 AI タブフォームの編集値スナップショット (UI 非依存)。"""
    provider: str            # "local" | "cloud"
    local_base_url: str
    local_model: str
    local_api_key: str       # フォームの値そのまま (空文字許容)
    save_api_key: bool       # Checkbox: True なら YAML に api_key を残す
    cloud_model: str         # 表示のみ。AIConfig 構築時はそのまま使う


def build_ai_config_for_runtime(values: AIFormValues) -> AIConfig:
    """🔵 ランタイム agent 再生成や Test 用に、フォーム値そのままで AIConfig を構築。
    api_key はチェック OFF でも保持する (セッション中のみ反映)。"""

def build_ai_config_for_save(values: AIFormValues) -> AIConfig:
    """🔵 save_config() 渡し用に AIConfig を構築。
    save_api_key=False のときは local.api_key を空文字に置換し、
    save_config() 既存仕様で YAML から api_key キーを省略させる。"""

def validate_ai_form(values: AIFormValues) -> str | None:
    """🔵 PRD F8: フォーム値の最低限バリデーション。
    OK のとき None、NG のとき短いステータス文字列を返す。
    - base_url 空文字 → "base_url is empty"
    - base_url が http(s):// 始まりでない → "base_url must start with http(s)://"
    - model (provider に応じて local.model / cloud_model のいずれか) 空文字 → "model is empty"
    """
```

> 信号機: すべて 🔵 (PRD F8 で文言・分岐を明示)。

## Test Strategy

- [ ] `build_ai_config_for_runtime` で provider=local の値を渡すと `AIConfig(provider="local", local=AILocalConfig(base_url, model, api_key), cloud=AICloudConfig(model=cloud_model))` が返る
- [ ] `build_ai_config_for_save` で `save_api_key=True` のとき、`api_key` がフォーム入力値そのまま保持される
- [ ] `build_ai_config_for_save` で `save_api_key=False` のとき、`api_key` が空文字に置換される (フォーム入力が非空でも)
- [ ] `validate_ai_form` で `local_base_url=""` → `"base_url is empty"` を返す
- [ ] `validate_ai_form` で `local_base_url="ftp://example/"` → `"base_url must start with http(s)://"` を返す
- [ ] `validate_ai_form` で provider=local かつ `local_model=""` → `"model is empty"` を返す
- [ ] `validate_ai_form` で provider=cloud かつ `cloud_model=""` → `"model is empty"` を返す (provider に応じて参照モデルが切り替わる)
- [ ] `validate_ai_form` で全て妥当な値 → `None`
- [ ] エッジケース: `local_api_key=""` は OK (LM Studio 互換 / PRD F8)
- [ ] エッジケース: `local_base_url="https://localhost:1234/v1"` は OK (https スキーム)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:30-61` (`AILocalConfig` / `AICloudConfig` / `AIConfig` 既定値)
  - `src/aidd_fv/services/config.py:423-436` (`save_config` の `api_key 空省略` 仕様)
- 実装のヒント:
  - `dataclasses.frozen=True` で `AIFormValues` を不変に。`tuple` 化することで `_test_ok_for_values` 比較に使える
  - バリデーションは `if not values.local_base_url:` / `if not values.local_base_url.startswith(("http://", "https://")):` の素朴 if で十分
  - provider が `"local" | "cloud"` 以外のときは validator は `None` を返してよい (UI 側 RadioSet で値域が制約されるため到達しない)
- 注意事項:
  - `AILocalConfig` / `AICloudConfig` は frozen dataclass。`replace()` 不要で直接構築する
  - `cloud_model` は表示のみだが、`build_ai_config_for_save` でも YAML に出力する必要があるため `AICloudConfig(model=values.cloud_model)` で構築する (現状値を YAML 上に保持する意図 / PRD §3.1 F1)

## Files

- 新規: `src/aidd_fv/commands/widgets/help_screen_ai_form.py`
- 変更: なし (本タスク内では UI 統合しない)
- テスト: `tests/test_help_screen_ai_form.py` (新規)
