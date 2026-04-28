---
id: "002"
title: "Splitter 内のボタンを ▲/▼ 固定 ID に置き換え"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: Splitter 内のボタンを ▲/▼ 固定 ID に置き換え

## Goal

`#splitter-vertical-right` 内の Button を新 ID `#pane-arrow-up` / `#pane-arrow-down`
に置き換え、左 dock=▲、右 dock=▼ で固定する。Splitter のドラッグ抑止 ID も同期させる。

## Interfaces

```python
# src/aidd_fv/commands/tui_layout.py — build_main_layout 内

with Splitter(
    target_id="git",
    min_width=MIN_GIT_HEIGHT,
    max_width_fn=max_git_h_fn,
    axis="y",
    sign=+1,
    id="splitter-vertical-right",
):
    yield Button("▲", id="pane-arrow-up")     # 左 dock
    yield Button("▼", id="pane-arrow-down")   # 右 dock
```

```python
# src/aidd_fv/commands/widgets/splitter.py — on_mouse_down

if widget is not None and getattr(widget, "id", None) in (
    "pane-arrow-up",
    "pane-arrow-down",
):
    return
```

## Test Strategy

- [ ] `tui_layout.py` で yield されたボタンの id が `pane-arrow-up` / `pane-arrow-down`
      になっている
- [ ] Splitter 上のドラッグで矢印ボタン上の MouseDown が ID マッチで早期 return される
      （既存 `tests/test_splitter_axis.py` の collapse-* マッチを置換）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui_layout.py:73-82`,
  `src/aidd_fv/commands/widgets/splitter.py:99-114`
- ボタン順は `▲` (左) → `▼` (右) を yield する。CSS は dock で配置するため yield 順
  自体には依存しないが、ソース可読性のため左→右の自然順にする
- 旧 `#collapse-git` / `#collapse-ai` の参照は **このタスク内で全て** 置換する
  （`tcss`、`splitter.py`、テスト）

## Files

- 変更: `src/aidd_fv/commands/tui_layout.py`
- 変更: `src/aidd_fv/commands/widgets/splitter.py`
- 変更: `tests/test_splitter_axis.py` （ID 文字列の更新）
