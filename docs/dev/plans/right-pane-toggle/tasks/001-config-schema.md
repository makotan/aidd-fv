---
id: "001"
title: "Config schema に right_visible を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: Config schema に `right_visible` を追加

## Goal

`AppConfig` に `right_visible: bool = True` フィールドを追加し、`load_config` / `save_config` を後方互換を保ちつつ対応させる。型不正値は警告して `True` にフォールバック。

## Interfaces

```python
# services/config.py
@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True   # 🔵 デフォルト値で後方互換維持

# 警告定数（既存 _WARN_* と同じパターン） 🔵
_WARN_RIGHT_VISIBLE_INVALID = "panes.right_visible は bool である必要があります"

# load_config 内ロジック 🔵
def _read_right_visible(panes: dict, warnings: list[str]) -> bool:
    if "right_visible" not in panes:
        return True
    v = panes["right_visible"]
    if isinstance(v, bool):
        return v
    warnings.append(_WARN_RIGHT_VISIBLE_INVALID)
    return True

# save_config の YAML payload 🔵
payload = {
    "version": cfg.version,
    "panes": {
        "tree_width": cfg.tree_width,
        "right_width": cfg.right_width,
        "right_visible": cfg.right_visible,
    },
}
```

## Test Strategy

`tests/test_config_service.py` に追加:

- [ ] `right_visible` キー欠落の `config.yaml` を読むと `cfg.right_visible == True`、警告なし
- [ ] `panes.right_visible: false` を読むと `cfg.right_visible == False`、警告なし
- [ ] `panes.right_visible: "no"`（型不正）を読むと `cfg.right_visible == True`、警告 1 件 (`_WARN_RIGHT_VISIBLE_INVALID`)
- [ ] `panes.right_visible: 1`（int）を読むと型不正扱いで `True` フォールバック + 警告（既存 `_is_strict_int` と一貫した bool 厳格挙動）
- [ ] round-trip: `AppConfig(version=1, tree_width=20, right_width=30, right_visible=False)` を `save_config` → `load_config` で完全一致
- [ ] `_DEFAULT_CONFIG` の `right_visible` が `True` であること

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py` の `AppConfig`, `load_config`, `save_config`, `_WARN_*` 定数, `_is_strict_int`
  - `tests/test_config_service.py` の既存テストパターン（roundtrip / 警告 / 欠落）
- 実装のヒント:
  - `bool` は Python では `int` のサブクラスなので `isinstance(v, bool)` で厳格判定する（`isinstance(v, int)` だと `True/False` も通ってしまう）
  - `_DEFAULT_CONFIG` も忘れず更新
- 注意事項:
  - `frozen=True` のため、TuiApp 側で値を更新する際は `dataclasses.replace(cfg, right_visible=...)` または新規生成
  - 既存の roundtrip テストが新フィールドのデフォルト値で壊れないか確認

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py`
