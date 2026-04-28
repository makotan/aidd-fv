---
id: "009"
title: "make_pending_config に新フィールド3つを追加し全 save トリガを更新"
status: done
priority: 2
dependencies: ["003", "008"]
estimated_complexity: medium
---

# Task: make_pending_config に新フィールド3つを追加し全 save トリガを更新

## Goal

`make_pending_config` の引数に `git_height` / `git_collapsed` / `ai_collapsed` を追加し、すべての save トリガ (splitter resize / theme change / right toggle / pane collapse) が本ヘルパを通る既存パターンを維持する。

## Interfaces

```python
def make_pending_config(
    app: TuiApp,
    *,
    tree_width: int | None,
    right_width: int | None,
    right_visible: bool,
    git_height: int | None,        # 🔵 NEW
    git_collapsed: bool,            # 🔵 NEW
    ai_collapsed: bool,             # 🔵 NEW
) -> AppConfig:
    """🔵 全 save トリガー共通の AppConfig 構築ヘルパ (拡張)。"""
    return AppConfig(
        version=CURRENT_VERSION,
        tree_width=tree_width,
        right_width=right_width,
        right_visible=right_visible,
        theme=app.theme,
        ai=app._loaded_cfg.ai if app._loaded_cfg else None,
        git_height=git_height,
        git_collapsed=git_collapsed,
        ai_collapsed=ai_collapsed,
    )


def schedule_save_pane_state(app: TuiApp) -> None:
    """🔵 既存実装を拡張。
    base = _pending_config or _loaded_cfg。新フィールドは
    base.git_height / base.git_collapsed / base.ai_collapsed を維持しつつ
    app から取得した最新値で replace する。
    """


def handle_splitter_resized(app: TuiApp, event: Splitter.Resized) -> None:
    """🔵 既存に Y 軸 Splitter 対応追加。
    event.target_id == "git" の場合は git_height を event.new_width で更新、
    それ以外 (tree/right) は既存通り。
    """
```

> 信号機: 全 🔵

## Test Strategy

- [ ] `make_pending_config(app, ...)` で全フィールドが AppConfig に反映される
- [ ] Splitter ドラッグ (axis="y", target_id="git") 後、500ms debounce 内に `cfg.git_height` が新値で保存される
- [ ] Splitter ドラッグ (axis="x", target_id="tree") の既存挙動に回帰なし (git_height 等は base から維持)
- [ ] `schedule_save_pane_state` が collapsed フラグの最新値を反映する
- [ ] save 失敗時 (OSError) でも例外は捕捉され `_notify_error` で通知される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_pane_state.py:41-59` (`make_pending_config`)
  - `src/aidd_fv/commands/tui_pane_state.py:96-115` (`handle_splitter_resized`)
  - `src/aidd_fv/commands/tui_pane_state.py:118-138` (`handle_theme_changed`)
  - `src/aidd_fv/commands/tui_pane_state.py:191-211` (`schedule_save_pane_state`)
- 実装のヒント:
  - 既存呼び出し箇所をすべて grep し、新引数を漏れなく追加
  - `app._git_collapsed` / `app._ai_collapsed` のような状態保持属性を `TuiApp` に持たせる、または `#git.has_class("collapsed")` をその場で判定する選択
  - `_loaded_cfg.ai` を維持する保険を入れる (theme と同パターン)
- 注意事項: Task 008 の `schedule_save_pane_state(app)` 呼出は本タスクで完成する

## Files

- 変更: `src/aidd_fv/commands/tui_pane_state.py`
- 変更: `src/aidd_fv/commands/tui_app.py` (state 属性の初期化、既存呼び出し箇所の引数更新)
- テスト: `tests/test_pane_collapse_state.py` (拡張) + 既存 `tests/test_tui_app_pane_persistence.py` の回帰確認
