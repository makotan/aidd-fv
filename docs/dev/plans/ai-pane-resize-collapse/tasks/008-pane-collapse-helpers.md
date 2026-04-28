---
id: "008"
title: "tui_pane_state に collapse/expand/toggle ヘルパとボタンラベル更新を追加"
status: done
priority: 2
dependencies: ["003", "004", "006"]
estimated_complexity: medium
---

# Task: tui_pane_state に collapse/expand/toggle ヘルパとボタンラベル更新を追加

## Goal

`tui_pane_state.py` に折りたたみ状態遷移ヘルパを追加する。mutual exclusion (他方が折りたたみ中なら自動で展開) を含む。

## Interfaces

```python
from typing import Literal

def collapse_pane(app: TuiApp, target: Literal["git", "ai"]) -> None:
    """🔵 _last_<target>_height に現在高さを退避し、.collapsed クラスを付与する。"""

def expand_pane(app: TuiApp, target: Literal["git", "ai"]) -> None:
    """🔵 .collapsed クラスを除去し、退避済み高さ or cfg.git_height で復元。
    target == "ai" の場合は 1fr で残余吸収するため高さ復元は不要 (.collapsed 除去のみ)。
    """

def toggle_pane_collapse(app: TuiApp, target: Literal["git", "ai"]) -> None:
    """🔵 mutual exclusion を含む集約ヘルパ。
    1. other が collapsed なら expand_pane(app, other) で先に展開
    2. target が collapsed なら expand_pane(app, target)、そうでなければ collapse_pane(app, target)
    3. ボタンラベル更新 + schedule_save_pane_state(app)
    """

def update_collapse_button_labels(app: TuiApp) -> None:
    """🔵 #collapse-git / #collapse-ai のラベルを現状態に同期。
    - git collapsed → ▲, expanded → ▼
    - ai  collapsed → ▼, expanded → ▲ (PRD §5.4: ai は逆向きが直感的)
    """
```

> 信号機: 全 🔵 (PRD §5.3 API 設計に準拠)

## Test Strategy

- [ ] `collapse_pane(app, "git")` で `#git.has_class("collapsed") == True`、`app._last_git_height` が現在高さに退避
- [ ] `expand_pane(app, "git")` で `.collapsed` が外れ、`#git.styles.height == _last_git_height`
- [ ] `toggle_pane_collapse(app, "git")` を 2 回呼ぶと collapsed → expanded → collapsed と遷移
- [ ] mutual exclusion: `#ai` が collapsed の状態で `toggle_pane_collapse(app, "git")` を呼ぶと、
      最終的に `#ai.collapsed == False` かつ `#git.collapsed == True` になる
- [ ] mutual exclusion 中、両方が `.collapsed` クラスを持つ瞬間が発生しないことを query で検証
- [ ] `update_collapse_button_labels` 呼出後、ボタン label が状態に応じて切り替わる
- [ ] `toggle_pane_collapse` は最後に `schedule_save_pane_state(app)` を呼ぶ (debounce save 起動)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_pane_state.py:141-167` (`toggle_right_pane` の参考パターン)
  - `src/aidd_fv/commands/tui_pane_state.py:191-211` (`schedule_save_pane_state` 流用)
- 実装のヒント:
  - `_last_git_height: int | None` と `_last_ai_height: int | None` を `TuiApp` に追加 (Task 011 で初期化)
  - `clamp_heights` を expand 時の高さ復元に適用
  - mutual exclusion の判定は CSS class の `has_class("collapsed")` で行う (Textual の API)
  - ボタンラベル更新は `app._try_query_id("#collapse-git", Button)` で安全取得
- 注意事項:
  - `#ai` は CSS で `1fr` を維持するため、expand 時に `styles.height` を強制設定しない方が良い
  - ボタンラベルの矢印方向は PRD §5.4 に従う (git: ▼=折りたたむ, ▲=展開済み / ai: ▲=折りたたむ, ▼=展開済み)

## Files

- 変更: `src/aidd_fv/commands/tui_pane_state.py`
- テスト: `tests/test_pane_collapse_state.py` (新規)
