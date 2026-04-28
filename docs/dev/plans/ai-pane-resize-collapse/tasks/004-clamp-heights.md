---
id: "004"
title: "MIN_GIT_HEIGHT / MIN_AI_HEIGHT 定数と clamp_heights ヘルパを追加"
status: done
priority: 1
dependencies: ["002"]
estimated_complexity: low
---

# Task: MIN_GIT_HEIGHT / MIN_AI_HEIGHT 定数と clamp_heights ヘルパを追加

## Goal

`services/config.py` に高さの下限定数 2 つと、端末高さに対して `git_height` を下限・上限でクランプする `clamp_heights` 関数を追加する。

## Interfaces

```python
# 🔵 PRD §5.3
MIN_GIT_HEIGHT: int = 4   # border 2 + header 2
MIN_AI_HEIGHT: int = 6    # border 2 + ai-header 1 + ai-input 3


def clamp_heights(git_h: int, terminal_h: int) -> int:
    """🔵 git_h を [MIN_GIT_HEIGHT, terminal_h - MIN_AI_HEIGHT - 1] でクランプ。

    - git_h < MIN_GIT_HEIGHT          → MIN_GIT_HEIGHT
    - git_h > terminal_h - MIN_AI_HEIGHT - 1  → terminal_h - MIN_AI_HEIGHT - 1
    - terminal_h が下限合計 (MIN_GIT_HEIGHT + MIN_AI_HEIGHT + 1) 未満 → MIN_GIT_HEIGHT
    """
```

> 信号機: MIN_GIT_HEIGHT 🔵, MIN_AI_HEIGHT 🟡 (border 2 + ai-header 1 + ai-input 3 = 6 の根拠は実機検証で調整余地あり), clamp_heights 🔵

## Test Strategy

- [ ] `clamp_heights(10, 30) == 10` (中央値はそのまま)
- [ ] `clamp_heights(2, 30) == MIN_GIT_HEIGHT (4)` (下限割れは下限へ)
- [ ] `clamp_heights(100, 30) == 30 - 6 - 1 == 23` (上限超過は上限へ)
- [ ] `clamp_heights(10, 5) == MIN_GIT_HEIGHT (4)` (端末高さが下限合計未満でもクラッシュせず下限を返す)
- [ ] `clamp_heights(MIN_GIT_HEIGHT, MIN_GIT_HEIGHT + MIN_AI_HEIGHT + 1) == MIN_GIT_HEIGHT` (境界値)
- [ ] エッジケース: `terminal_h == 0` でも `MIN_GIT_HEIGHT` が返る

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/config.py:113-157` (`clamp_widths` のパターン)
- 実装のヒント:
  - 既存 `MIN_TREE_WIDTH = 15` 等の宣言箇所 (`config.py:16-19`) の近くに定数を追加
  - 関数は `clamp_widths` の隣に並べる
- 注意事項: PRD では Splitter 1 行を考慮し `terminal_h - MIN_AI_HEIGHT - 1` を上限としている (Splitter 自体の 1 行)

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py` (`clamp_heights` の境界値テスト追加)
