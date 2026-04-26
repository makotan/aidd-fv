---
id: "005"
title: "DiffRenderer.render_side_by_side 実装"
status: done
priority: 2
dependencies: ["002", "003", "004"]
estimated_complexity: high
---

# Task: DiffRenderer.render_side_by_side 実装

## Goal

`DiffHunk` のリストを **side-by-side 形式** (左旧 / 右新の 2 カラム) でレンダする。modified ペアは同一行に左右並列表示し、word-level 強調を付与する。`width` 引数で各カラム幅を計算する。

## Interfaces

```python
# 🔵 PRD §FR-04 / §5.4
class DiffRenderer:
    def render_side_by_side(
        self,
        hunks: list[DiffHunk],
        width: int,                  # 🔵 利用可能総幅 (col)
    ) -> RenderableType: ...
```

### Side-by-side レンダ仕様

レイアウト:

```
<old_no | sign | old_text>  │  <new_no | sign | new_text>
```

- カラム幅: `text_width = (width - lineno_w*2 - sign_w*2 - sep_w) // 2`
  - `lineno_w = max_lineno_digit_count + 1`
  - `sign_w = 2` (sign + space)
  - `sep_w = 3` (` │ `)
- 行種別ごと:
  - `context`: 両側に同テキスト、背景なし
  - `added` (`left=None`): 左側カラム空白、右側に `+` + text + `added_bg`
  - `removed` (`right=None`): 左側に `-` + text + `removed_bg`、右側は空白 (背景透明 ← 確定事項)
  - `modified` (両側非 None): 左側 `-` + word_removed span、右側 `+` + word_added span、両側に行背景
- hunk header は Table の上に Group で 1 行差し込む (header style)

## Test Strategy

- [ ] modified ペア 1 件: 同一 row に left.text と right.text が並ぶ (Console キャプチャで両方含まれる)
- [ ] added 行 (left=None): 左側カラムが空白埋め、右側に `+ ...` + `added_bg`
- [ ] removed 行 (right=None): 左に `- ...` + `removed_bg`、右側は空白で背景なし
- [ ] context: 両側に同テキスト、背景 Style なし
- [ ] modified: word_diff 結果の span が左 Text に word_removed、右 Text に word_added で適用
- [ ] hunk header が render 結果の先頭に header style で出力 (Group 構造)
- [ ] `width=120` のとき text col 幅は概ね `(120 - 余り) // 2` (実際の値はテストで `Console` capture して col 数を assert)
- [ ] `width=60` のように極小でも例外を出さない (Task 008 で fallback するが、本タスク単体でも安全に縮退する)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py` の Strip 系処理 (cell width 計算の参考)
- 実装のヒント:
  - `rich.table.Table(show_header=False, box=None, padding=0, expand=False, show_edge=False)` で固定幅カラム
  - `Column(width=lineno_w)`, `Column(width=sign_w)`, `Column(width=text_width)`, `Column(width=sep_w)`, ... の 7 列で組む (lineno|sign|text|sep|lineno|sign|text)
  - text col は `overflow="ellipsis"` か `overflow="crop"` で切り詰め
  - 行背景は Text に `style=removed_bg/added_bg` を設定し、テーブルセル全体に乗せる (Rich の Table は Cell 単位で style 反映可能)
  - empty side のセルは `Text(" " * inner_width)` で塗る (背景なし)
  - hunk ごとに 1 つの Table を作り、`Group([header_text, table, header_text2, table2])` で結合
- 注意事項:
  - `width` が極端に小さい (< lineno_w*2 + sign_w*2 + sep_w) 場合は `text_width = 1` の最小値で続行 (Task 008 で fallback すべきケースだが、本タスクでも例外を出さない)
  - rich.Table の `Column.width` は固定幅扱いだが、内部で content が長いと折り返される可能性がある。`no_wrap=True` を指定する

## Files

- 変更: `src/aidd_fv/commands/widgets/diff_renderer.py` (`render_side_by_side` を追加)
- テスト: `tests/test_diff_renderer_side_by_side.py`
