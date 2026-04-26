---
id: "002"
title: "config データ型と幅計算ヘルパを実装"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: config データ型と幅計算ヘルパを実装

## Goal

`services/config.py` に `AppConfig` dataclass、定数、`compute_initial_widths`、`clamp_widths` を実装する。純粋関数とデータ型のみで I/O を含まないため、後続タスクのテスト基盤としても機能する。

## Interfaces

```python
# src/agent_tsumiki/services/config.py
from __future__ import annotations

from dataclasses import dataclass

# 信号機: 全 🔵（PRD §5.3 で具体仕様確定）
MIN_TREE_WIDTH: int = 15            # 🔵
MIN_VIEW_WIDTH: int = 20            # 🔵
MIN_RIGHT_WIDTH: int = 10           # 🔵
DEFAULT_RATIO: tuple[int, int, int] = (2, 4, 1)  # 🔵
CURRENT_VERSION: int = 1            # 🔵


@dataclass(frozen=True)             # 🔵
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None


def compute_initial_widths(         # 🔵
    terminal_width: int,
    ratio: tuple[int, int, int] = DEFAULT_RATIO,
) -> tuple[int, int, int]:
    """端末幅と比率から (tree, view, right) を返す。下限値クランプ込み。"""


def clamp_widths(                   # 🔵
    tree_w: int,
    right_w: int,
    terminal_width: int,
) -> tuple[int, int]:
    """tree/right を下限と端末幅制約に対してクランプし (tree, right) を返す。

    保証:
      tree_w  >= MIN_TREE_WIDTH
      right_w >= MIN_RIGHT_WIDTH
      terminal_width - tree_w - right_w >= MIN_VIEW_WIDTH
    """
```

## Test Strategy

`tests/test_config_service.py` を新規作成。

- [ ] `compute_initial_widths(70)` → `(20, 40, 10)`（2:4:1 で割り切れ）
- [ ] `compute_initial_widths(100)` → tree=floor(100*2/7)=28, right=floor(100*1/7)=14, view=58 を返す
- [ ] `compute_initial_widths(35)` で view が 20 を下回らないようクランプされる（tree=15, right=10, view=20 等の下限優先割り当て）
- [ ] `compute_initial_widths(7)` のような極端に狭い端末でも 3 値合計が `MIN_TREE_WIDTH + MIN_VIEW_WIDTH + MIN_RIGHT_WIDTH` 以上を返す（または下限を維持して合計が端末幅を超える許容仕様であることを明示）
- [ ] `compute_initial_widths(W, ratio)` の戻り値合計は `W` または下限維持時のみそれを超える
- [ ] `clamp_widths(10, 5, 100)` → `(15, 10)`（下限値クランプ）
- [ ] `clamp_widths(80, 80, 100)` → view が下限 20 を維持するようスケールダウンされる（例: tree+right ≤ 80）
- [ ] `clamp_widths(30, 40, 100)` → `(30, 40)`（変更なし、view=30 は下限超過）
- [ ] `AppConfig(version=1, tree_width=None, right_width=None)` がインスタンス化でき frozen である（再代入で `FrozenInstanceError`）

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/services/file_io.py`（dataclass + 純粋関数の既存パターン）
  - PRD §5.3（API 仕様）
- 実装のヒント:
  - `compute_initial_widths`: `total_ratio = sum(ratio)` で計算 → `floor(W * r / total_ratio)` で各幅算出 → 下限値クランプ → view = W - tree - right で残余決定。view が `MIN_VIEW_WIDTH` を下回る場合は `tree=MIN_TREE_WIDTH`, `right=MIN_RIGHT_WIDTH`, `view=max(W - tree - right, MIN_VIEW_WIDTH)` のフォールバック
  - `clamp_widths`: まず `max(MIN_*, ...)` で下限保証 → `tree+right > W - MIN_VIEW_WIDTH` の場合は超過分を `right` から優先削減（必要なら `tree` からも削減）→ それでも下限割れする極端なケースは下限値ペアを返す
- 注意事項:
  - I/O はこのタスクで触らない。`load_config`/`save_config` は 003 で実装
  - 全関数を純粋関数として実装し perf テストの土台とする

## Files

- 新規: `src/agent_tsumiki/services/config.py`
- テスト: `tests/test_config_service.py`（compute/clamp 関連のケースのみ。load/save は 003 で追加）
