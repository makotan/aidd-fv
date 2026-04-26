---
id: "004"
title: "DiffRenderer.render_inline 実装"
status: done
priority: 2
dependencies: ["002", "003"]
estimated_complexity: medium
---

# Task: DiffRenderer.render_inline 実装

## Goal

`DiffHunk` のリストを **inline 形式** (旧/新行番号 + sign + 行テキスト) でレンダする純粋メソッドを実装する。modified ペアには Task 003 の `compute_word_diff` を適用して word-level の強調を付与する。

## Interfaces

```python
# 🔵 PRD §FR-03 / §5.3 / §5.4
@dataclass(frozen=True)
class DiffStyles:
    added_bg: Style              # 🔵 追加行の薄背景 (緑系)
    removed_bg: Style            # 🔵 削除行の薄背景 (赤系)
    word_added: Style            # 🔵 行内追加語 (濃緑)
    word_removed: Style          # 🔵 行内削除語 (濃赤)
    gutter: Style                # 🔵 +/-/  ガター列の文字色
    lineno: Style                # 🔵 行番号のディム
    header: Style                # 🔵 hunk header 行

class DiffRenderer:
    def __init__(self, styles: DiffStyles) -> None: ...

    def render_inline(self, hunks: list[DiffHunk]) -> RenderableType: ...
    # 🔵 戻り値は rich.console.Group (Text の列) を想定
```

### Inline レンダ仕様

各行のフォーマット:

```
<old_no | new_no | sign | text>
```

- 桁幅は全 hunks 中の最大行番号桁数 + 1
- `sign` は `+` / `-` / ` ` (1 文字 + 1 スペース padding)
- 行種別ごとの背景・スタイル:
  - `context`: 背景なし、両 lineno 表示
  - `added`: `added_bg` 全行、`old_no` 列は空白
  - `removed`: `removed_bg` 全行、`new_no` 列は空白
  - `modified_old`: `removed_bg` + word_diff の removed span に `word_removed`
  - `modified_new`: `added_bg` + word_diff の added span に `word_added`
- hunk ごとに `header` style で `@@ ... @@` 行を先頭に出す

## Test Strategy

- [ ] 空 `hunks` → 空の Group (or "No changes" を呼び出し側が判定するなら Group 空)
- [ ] context 行 1 件: lineno 両方表示・sign=" "・背景 Style は適用されない
- [ ] added 行 1 件: `old_no` 列が空白文字列・sign=`+`・行全体に `added_bg` Style が乗る
- [ ] removed 行 1 件: `new_no` 列が空白・sign=`-`・行全体に `removed_bg`
- [ ] modified ペア: removed→added の 2 行で展開、word_removed / word_added の span が `Text._spans` に登場
- [ ] 複数 hunk: 各 hunk の前に header style の `@@ ... @@` 行が入る
- [ ] 行番号桁数: 最大 lineno に合わせて zero-padding ではなく space-padding で右寄せ

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py` の `get_component_rich_style` 利用パターン (Style 適用の参考)
- 実装のヒント:
  - 戻り値は `rich.console.Group([Text, Text, ...])` で 1 行 = 1 Text
  - 行構築は `Text.assemble()` で `(lineno_str, lineno_style)`, `(sign, gutter_style)`, `(text, None)` を結合
  - 全行背景は最後に `text.style = added_bg` または `text.stylize(added_bg)` で全体に乗せる (rich の Style はマージされる)
  - word-level 強調: `compute_word_diff` で得た `WordSpan` ごとに `text.stylize(word_added, span.start, span.end)` を呼ぶ。文字 offset は **テキスト本文** (sign や lineno 列を含まない) を基準にしているので、prefix 列の長さを足してから stylize する
  - テストでは `Console(record=True)` でキャプチャして `console.export_text(styles=False)` で文字列 assert、加えて Text オブジェクトを直接取り出して `_spans` を assert
- 注意事項:
  - `RenderableType` は `from rich.console import RenderableType` を使う
  - 空 Style (`Style.null()`) フォールバックを許容するよう、テストでは `DiffStyles` に `Style()` だけ詰めた fixture を用意する

## Files

- 変更: `src/aidd_fv/commands/widgets/diff_renderer.py` (`DiffStyles`, `DiffRenderer.__init__`, `render_inline` を追加)
- テスト: `tests/test_diff_renderer_inline.py`
