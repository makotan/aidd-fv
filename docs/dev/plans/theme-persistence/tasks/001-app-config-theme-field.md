---
id: "001"
title: "AppConfig に theme フィールドを追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AppConfig に theme フィールドを追加

## Goal

`AppConfig` (frozen dataclass) に `theme: str | None = None` を追加し、`_DEFAULT_CONFIG` も `theme=None` を持つよう更新する。`frozen=True` と既存 4 フィールドの順序を維持する。

## Interfaces

```python
# src/aidd_fv/services/config.py

@dataclass(frozen=True)
class AppConfig:
    version: int                    # 🔵 既存
    tree_width: int | None          # 🔵 既存
    right_width: int | None         # 🔵 既存
    right_visible: bool = True      # 🔵 既存
    theme: str | None = None        # 🔵 新規追加 (None = Textual 既定)


_DEFAULT_CONFIG: AppConfig = AppConfig(
    version=CURRENT_VERSION,
    tree_width=None,
    right_width=None,
    right_visible=True,
    theme=None,                     # 🔵 明示的に None を入れる
)
```

> 信号機: 全 🔵（PRD §5.2 で型・デフォルト値とも確定済み）

## Test Strategy

- [ ] `AppConfig(version=1, tree_width=None, right_width=None)` が `theme=None` で生成できる（既存テスト互換）
- [ ] `AppConfig(version=1, tree_width=None, right_width=None, theme="nord")` が生成でき `cfg.theme == "nord"`
- [ ] `AppConfig(...).theme = "x"` が `dataclasses.FrozenInstanceError` で拒否される（frozen 維持）
- [ ] `_DEFAULT_CONFIG.theme is None`
- [ ] 既存の `tests/test_config_service.py` で `AppConfig` を構築している箇所がすべて pass する（後方互換）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:28-39`（`AppConfig` 定義）
  - `src/aidd_fv/services/config.py:132-137`（`_DEFAULT_CONFIG`）
- 実装のヒント:
  - 既存 `right_visible: bool = True` と同じく、デフォルト値付きで dataclass 末尾に追加するだけ。
  - `_DEFAULT_CONFIG` は `theme=None` を明示しなくても動くが、可読性のため明記する。
- 注意事項:
  - `version` は 1 のまま据え置き（破壊的変更ではないので migration なし）。
  - 既存の load/save は本タスクでは触らない（タスク 002 / 003 で扱う）。

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py`（既存ファイルにケース追加）
