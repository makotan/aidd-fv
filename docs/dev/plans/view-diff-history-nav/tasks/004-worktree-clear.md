---
id: "004"
title: "worktree 切替時の履歴クリア"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: worktree 切替時の履歴クリア

## Goal

worktree 切替で TUI の root が差し替わったタイミングで `FileHistory` を空にし、◀ / ▶ ボタンを両方とも disabled に戻す。新 root に存在しないファイルへ戻ろうとする事故を防ぐ (PRD US-4)。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py — 公開メソッド追加
class TuiApp(App):
    def reset_history(self) -> None:
        """🔵 PRD US-4: worktree 切替時にフックされ、_file_history.clear() +
        _refresh_history_buttons()。compose 直前の呼出にも備え defensive。"""
        self._file_history.clear()
        self._refresh_history_buttons()
```

```python
# src/aidd_fv/commands/tui_worktree_switch.py — 既存関数の末尾に1行追加
def apply_worktree_switch(app: TuiApp, new_path: Path) -> None:
    # ... 既存処理: app.root_path 差し替え / 子 widget set_cwd / focus 復帰 ...
    # 🔵 PRD US-4: 切替後に閲覧履歴をクリア。新 root に存在しないファイルへの
    # 戻りジャンプを防ぐ。
    app.reset_history()
```

## Test Strategy

`tests/test_tui_history_navigation_worktree.py` (新規) — pilot で worktree 切替シナリオを再現:

- [ ] ファイル A → B 開いた状態で `app._apply_worktree_switch(other_root)` 呼出後、`app._file_history.can_go_back == False`, `can_go_forward == False`
- [ ] 切替直後に `◀` `▶` ボタンが両方 disabled になっている
- [ ] 切替直後に `action_history_back()` を呼んでも例外なく no-op
- [ ] 既存 `tests/test_tui_worktree_switch*.py` が引き続き全件 pass する (non-regression)

## Implementation Notes

- `apply_worktree_switch` は既に `app.current_path = None` のリセットを行っている。`reset_history()` はその後（または前）どちらでもよいが、`current_path = None` 後に呼ぶと `_refresh_history_buttons()` 内の処理が単純になる。
- `reset_history` は公開メソッドとして `tui_app.py` に置く。`tui_worktree_switch` から `app._file_history.clear()` を直接触らないことで責務境界を明確にする (`tui_pane_state.py` のパターンに合わせる)。
- worktree 切替が `apply_worktree_switch` 以外の経路 (例: 起動時) で発生するケースは無いため、フックポイントは1箇所で足りる。

## Files

- 変更: `src/aidd_fv/commands/tui_app.py` (`reset_history` メソッド追加)
- 変更: `src/aidd_fv/commands/tui_worktree_switch.py` (`apply_worktree_switch` 末尾に呼出追加)
- 新規テスト: `tests/test_tui_history_navigation_worktree.py`
