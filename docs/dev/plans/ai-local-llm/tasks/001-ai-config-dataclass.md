---
id: "001"
title: "AIConfig dataclass を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AIConfig dataclass を追加

## Goal

`services/config.py` に `AILocalConfig` / `AICloudConfig` / `AIConfig` の3つの frozen dataclass を追加し、`AppConfig` に末尾フィールド `ai: AIConfig | None = None` を加える。既存テストを破壊しない。

## Interfaces

```python
@dataclass(frozen=True)
class AILocalConfig:
    base_url: str = "http://localhost:1234/v1"   # 🔵 PRD §5.2
    model: str = "lmstudio-community/Llama-3.2-3B-Instruct"  # 🟡 既定値、実用性は再評価
    api_key: str = ""                            # 🔵 LM Studio はデフォルト不要

@dataclass(frozen=True)
class AICloudConfig:
    model: str = "anthropic/claude-sonnet-4"     # 🔵 既存 DEFAULT_MODEL 踏襲

@dataclass(frozen=True)
class AIConfig:
    provider: str = "local"                      # 🔵 "local" | "cloud"
    local: AILocalConfig = AILocalConfig()       # 🔵 frozen 同士なので mutable default 問題なし
    cloud: AICloudConfig = AICloudConfig()

@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None
    ai: AIConfig | None = None                   # 🔵 末尾に追加
```

## Test Strategy

- [ ] `AILocalConfig()` の各フィールドが PRD §5.2 既定値に一致する
- [ ] `AICloudConfig()` の `model` が既存 `DEFAULT_MODEL` (`"anthropic/claude-sonnet-4"`) と一致する
- [ ] `AIConfig()` の `provider == "local"`, `local`/`cloud` がそれぞれ既定 dataclass
- [ ] `AppConfig(version=1, tree_width=None, right_width=None)` が `ai is None` で生成できる（既存コンストラクタ呼び出し互換）
- [ ] `dataclasses.replace(AppConfig(...), ai=AIConfig())` が動作する（frozen 性確認）
- [ ] エッジケース: `AILocalConfig(api_key="")` が空文字許容（バリデーションエラーなし）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/config.py:28-42`（既存 `AppConfig` の構造）
- 既存 `AppConfig` フィールド順を変えない（`right_visible`, `theme` の後に `ai` を追加）
- frozen dataclass のデフォルト値に他 frozen dataclass を直接置くのは安全（hashable ＆ immutable）
- `AICloudConfig` は今後 `provider` 種別追加時の拡張ポイントなので構造体として独立させる
- インポート追加は不要（既に `dataclass` インポート済み）
- 行長 88 文字、型ヒント必須（CLAUDE.md 準拠）

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py`（既存ファイルへ追加） または `tests/test_config_ai.py`（新規）
