---
id: "003"
title: "矢印ボタンを固定ラベル＋端で disabled にする"
status: pending
priority: 2
dependencies: ["001", "002"]
estimated_complexity: low
---

# Task: 矢印ボタンを固定ラベル＋端で disabled にする

## Goal

`#pane-arrow-up` / `#pane-arrow-down` のラベルを常に `▲` / `▼` 固定とし、
状態が端 (git-collapsed / ai-collapsed) のとき進めない側のボタンを
`disabled = True` にする。CSS で disabled 時を dim 表示する。

## Interfaces

```python
# tui_pane_state.update_arrow_button_state（タスク 001 で追加）の挙動

state = current_pane_state(app)
if up_btn := app._try_query_id("#pane-arrow-up", Button):
    up_btn.label = "▲"
    up_btn.disabled = (state == "git-collapsed")
if down_btn := app._try_query_id("#pane-arrow-down", Button):
    down_btn.label = "▼"
    down_btn.disabled = (state == "ai-collapsed")
```

```css
/* src/aidd_fv/commands/tui_app.tcss — Splitter 内 Button セレクタ更新 */
#splitter-vertical-right Button#pane-arrow-up   { dock: left; }
#splitter-vertical-right Button#pane-arrow-down { dock: right; }
#splitter-vertical-right Button:disabled {
    color: $text-muted;
}
```

## Test Strategy

- [ ] default 状態でボタンラベルが `▲` / `▼`、両方 `disabled=False`
- [ ] git-collapsed 状態で `▲` が `disabled=True`、`▼` が `disabled=False`
- [ ] ai-collapsed 状態で `▼` が `disabled=True`、`▲` が `disabled=False`
- [ ] 状態遷移後 `update_arrow_button_state` を呼ぶと disabled が同期する

## Implementation Notes

- 参照すべき既存コード: 旧 `update_collapse_button_labels`
  (`src/aidd_fv/commands/tui_pane_state.py:348-363`)
- Textual の `Button.disabled` 設定で押下イベントは抑止される。CSS で `:disabled`
  に色を当てるだけで dim 表示は実現できる（独自クラス不要）
- 旧 tcss セレクタ `#splitter-vertical-right Button#collapse-git` / `#collapse-ai` は
  完全に新 ID に置換する

## Files

- 変更: `src/aidd_fv/commands/tui_app.tcss`
- 変更: `src/aidd_fv/commands/tui_pane_state.py` (タスク 001 で追加した関数の本体)
- テスト: `tests/test_arrow_button_state.py` (新規) — ラベル＋disabled の単体テスト
