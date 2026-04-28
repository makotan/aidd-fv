---
id: "002"
title: "AppConfig に git_height / git_collapsed / ai_collapsed フィールドを追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AppConfig に git_height / git_collapsed / ai_collapsed フィールドを追加

## Goal

`services/config.py` の `AppConfig` (frozen dataclass) に永続化対象の新フィールド 3 つをデフォルト値付きで追加する。後方互換のため全フィールドに既定値を持つ。

## Interfaces

```python
@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None
    ai: AIConfig | None = None
    # 🔵 NEW (PRD §5.2)
    git_height: int | None = None        # None = 未保存 (1fr 等分)
    git_collapsed: bool = False
    ai_collapsed: bool = False
```

> 信号機: 全 🔵（PRD §5.2 で確定）

## Test Strategy

- [ ] `AppConfig(version=1, tree_width=None, right_width=None)` で全 NEW フィールドが既定値 (None / False / False) になる
- [ ] `AppConfig(..., git_height=12)` で git_height が保持される
- [ ] `AppConfig(..., git_collapsed=True)` で git_collapsed が保持される
- [ ] `AppConfig(..., ai_collapsed=True)` で ai_collapsed が保持される
- [ ] `dataclasses.replace(cfg, git_height=20)` で他フィールドを保ったまま更新できる
- [ ] frozen=True により直接代入 `cfg.git_height = 5` は FrozenInstanceError

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/config.py:65-79` (現 AppConfig 定義)
- 実装のヒント:
  - 既存の `right_visible: bool = True` / `theme: str | None = None` の追加パターンを踏襲
  - 既存テスト fixture を壊さないようすべて既定値付きで追加
- 注意事項: 既存のテストがコンストラクタを位置引数で呼んでいる場合は新フィールド追加で破綻しないことを確認

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py` (拡張)
