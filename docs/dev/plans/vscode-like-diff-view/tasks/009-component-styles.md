---
id: "009"
title: "diff-view--* component class とテーマ CSS"
status: done
priority: 2
dependencies: ["006"]
estimated_complexity: low
---

# Task: diff-view--* component class とテーマ CSS

## Goal

`DiffView` の `COMPONENT_CLASSES` を宣言し、`DEFAULT_CSS` で 7 種の Style (`added_bg` / `removed_bg` / `word_added` / `word_removed` / `gutter` / `lineno` / `header`) を定義。`get_component_rich_style` で `DiffStyles` を組み立てて `DiffRenderer` に渡す `_build_styles` メソッドを実装する。

## Interfaces

```python
# 🔵 PRD §FR-12 / §5.3 / §5.4
class DiffView(Static):
    COMPONENT_CLASSES: ClassVar[set[str]] = {
        "diff-view--added-bg",
        "diff-view--removed-bg",
        "diff-view--word-added",
        "diff-view--word-removed",
        "diff-view--gutter",
        "diff-view--lineno",
        "diff-view--header",
    }

    DEFAULT_CSS = """
    DiffView {
        ...
    }
    DiffView > .diff-view--added-bg { background: #16331a; }
    DiffView > .diff-view--removed-bg { background: #3a1a1f; }
    DiffView > .diff-view--word-added { background: #1f6e2c; color: white; }
    DiffView > .diff-view--word-removed { background: #7a2e36; color: white; }
    DiffView > .diff-view--gutter { color: $text-muted; }
    DiffView > .diff-view--lineno { color: $text-muted; }
    DiffView > .diff-view--header { color: $accent; text-style: bold; }
    """

    def _build_styles(self) -> DiffStyles: ...
    # 🔵 各 component class について get_component_rich_style を呼んで DiffStyles を返す
```

## Test Strategy

- [ ] `query_one(DiffView).get_component_rich_style("diff-view--added-bg")` が non-null `Style` を返す
- [ ] 同様に他 6 種の component class も Style を返す
- [ ] `_build_styles()` が `DiffStyles` インスタンスを返し、各フィールドに `Style` が入っている
- [ ] DEFAULT_CSS パースエラーが起きずに App が起動できる (Pilot で起動して exception が出ないこと)
- [ ] テーマ切替 (App.theme 変更) 後に `_build_styles()` を再呼出すると更新された Style が返る (App context が必要なので Pilot 内で実施)
- [ ] `_build_styles()` の結果を `DiffRenderer` に渡してエラーなく `render_inline([])` が呼べる (smoke)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py` の `COMPONENT_CLASSES` / `DEFAULT_CSS` / `get_component_rich_style` 利用パターン
- 実装のヒント:
  - 色値は VS Code の Dark+ theme を参考: dim added `#16331a`, dim removed `#3a1a1f`, vivid added `#1f6e2c`, vivid removed `#7a2e36` (要見直し可)
  - Textual CSS の `$text-muted` / `$accent` は theme variable。テーマ追従するためにこちらを使う
  - `_build_styles` 内で各 component class の Style を取得し、null fallback (`Style.null()`) を許容する
  - Task 006 で `__init__` 時に暫定で `DiffStyles(*[Style()]*7)` を渡している箇所を `self._build_styles()` に置換する
- 注意事項:
  - DEFAULT_CSS の構文エラーは Widget マウント時に raise される。Pilot 起動 smoke test で必ず確認
  - 色値は手元での視認性で調整する余地がある。テストでは色の値そのものではなく Style が non-null であることだけを assert する
  - `get_component_rich_style` は Widget マウント後でないと意味のある Style を返さない場合があるため、`_build_styles` の呼出は `__init__` ではなく `on_mount` か `refresh_diff` の最初のタイミングで行う

## Files

- 変更: `src/aidd_fv/commands/widgets/diff_view.py` (`COMPONENT_CLASSES`, `DEFAULT_CSS`, `_build_styles`, `on_mount` を追加)
- テスト: `tests/test_diff_view_component_styles.py`
