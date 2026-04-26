---
id: "003"
title: "TuiApp トグルアクション・キーバインド・起動時復元"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: TuiApp トグルアクション・キーバインド・起動時復元

## Goal

`TuiApp` に `action_toggle_right_pane` を実装し、`Ctrl+B` キーバインド・Header ボタンクリック・起動時の `cfg.right_visible` 復元・フォーカス退避を組み合わせて動作させる。

## Interfaces

```python
# commands/tui_app.py 追加箇所

# 🔵 BINDINGS 末尾に追加
Binding("ctrl+b", "toggle_right_pane", "Right pane")

# 🔵 __init__ で初期化
self._last_right_width: int | None = None
self._right_visible: bool = True

# 🔵 on_mount 拡張（既存の幅初期化処理の後に挿入）
self._right_visible = cfg.right_visible
if not cfg.right_visible:
    self.query_one("#right").display = False
    self.query_one("#splitter-right").display = False
self._update_header_button_label()

# 🔵 アクション本体
def action_toggle_right_pane(self) -> None:
    self._safely_blur_right_pane()  # フォーカス退避
    right = self.query_one("#right")
    splitter = self.query_one("#splitter-right")
    if self._right_visible:
        self._last_right_width = right.size.width
        right.display = False
        splitter.display = False
        self._right_visible = False
    else:
        right.display = True
        splitter.display = True
        terminal_w = self.size.width
        tree_w = self.query_one("#tree").size.width
        restore = self._last_right_width or self._initial_right_width or 0
        _, restore = clamp_widths(tree_w, restore, terminal_w)
        right.styles.width = restore
        self._right_visible = True
    self._update_header_button_label()
    self._schedule_save_pane_state()  # T004 で実装、T003 ではスタブ可

# 🟡 フォーカス退避（AIChatPanel Input の Ctrl+B クラッシュ防止）
def _safely_blur_right_pane(self) -> None:
    focused = self.focused
    if focused is None:
        return
    right = self.query_one("#right")
    if right in focused.ancestors_with_self:
        self.set_focus(None)  # 🟡 view へ移すより安全

# 🔵 ボタンラベル更新
def _update_header_button_label(self) -> None:
    btn = self.query_one("#toggle-right", Button)
    btn.label = "▶" if self._right_visible else "◀"

# 🔵 ボタン押下ハンドラ
def on_button_pressed(self, event: Button.Pressed) -> None:
    if event.button.id == "toggle-right":
        self.action_toggle_right_pane()
```

## Test Strategy

`tests/test_tui_app_pane_size.py` に追加（Pilot 使用）:

- [ ] 起動時 `cfg.right_visible=True` で `#right.display==True`、ボタンラベル `"▶"`
- [ ] 起動時 `cfg.right_visible=False` で `#right.display==False`、`#splitter-right.display==False`、ボタンラベル `"◀"`
- [ ] `await pilot.press("ctrl+b")` で `#right.display` が反転
- [ ] Ctrl+B トグルでボタンラベルが `"▶"` ⇄ `"◀"` 切替
- [ ] 表示中→非表示→再表示で `#right.styles.width` が元の値に戻る（30 桁→閉→開→30 桁）
- [ ] AIChatPanel の Input にフォーカスを当てた状態で Ctrl+B を押してもクラッシュしない（フォーカスが App ルートに退避）
- [ ] Header の Button#toggle-right を `await pilot.click("#toggle-right")` で押下するとトグル発動

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` の `BINDINGS`, `on_mount`, 既存 `action_*`, `compute_initial_widths` 呼び出し箇所
  - `src/aidd_fv/services/config.py` の `clamp_widths`
  - `tests/test_tui_app_pane_size.py` の Pilot テストパターン
- 実装のヒント:
  - `_initial_right_width` は `compute_initial_widths` で算出済みの値を `__init__` または `on_mount` で保持
  - `_schedule_save_pane_state` は T004 で本実装。T003 では空スタブ or 既存 `_schedule_save_config` を流用してテスト通過
  - `Button` import を `from textual.widgets import Button` で追加
- 注意事項:
  - フォーカス退避は `set_focus(None)` で App ルートへ。`FileViewPane` 内部の delegation が複雑なため安全側に倒す
  - `right.styles.width = restore` は数値（int）で渡す。`clamp_widths` の戻り値が int であることを確認

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_pane_size.py` (追加ケース) または `tests/test_tui_app_toggle.py` (新規)
