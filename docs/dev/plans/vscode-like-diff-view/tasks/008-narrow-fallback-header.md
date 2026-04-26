---
id: "008"
title: "狭幅 fallback と on_resize、ヘッダ生成"
status: done
priority: 2
dependencies: ["006"]
estimated_complexity: medium
---

# Task: 狭幅 fallback と on_resize、ヘッダ生成

## Goal

描画時に `self.size.width < NARROW_THRESHOLD` なら強制 inline render する。`mode` reactive 自体は変更しない (PRD §FR-09)。`on_resize` で再評価。ヘッダ `[Side-by-side*] [HEAD] path/to/file.py` を render 結果の先頭に出す (`*` は強制 inline 中フラグ)。

## Interfaces

```python
# 🔵 PRD §FR-09 / §FR-11
class DiffView(Static):
    NARROW_THRESHOLD: ClassVar[int] = 100

    def _effective_mode(self, width: int) -> DiffMode: ...
    # 🔵 width < NARROW_THRESHOLD なら "inline"、そうでなければ self.mode

    def _build_header(self, effective: DiffMode, forced: bool) -> Text: ...
    # 🔵 例: "[Side-by-side*] [HEAD] src/aidd_fv/cli.py"
    # 🔵 forced=True のときだけ "*" を付ける

    def on_resize(self, event: events.Resize) -> None: ...
    # 🔵 self.refresh_diff() を呼んで再評価

    def _render_renderable(self, hunks: list[DiffHunk], width: int) -> RenderableType: ...
    # 🔵 ヘッダ Text + renderer.render_*(hunks, [width]) を Group で結合
```

## Test Strategy

- [ ] `width=120, mode="side_by_side"` → `_effective_mode` = `"side_by_side"`、`render_side_by_side` が呼ばれる
- [ ] `width=80, mode="side_by_side"` → `_effective_mode` = `"inline"`、`render_inline` が呼ばれる、ヘッダに `*` 付き
- [ ] `width=80, mode="inline"` → `render_inline` が呼ばれる、ヘッダに `*` なし (元から inline)
- [ ] `_build_header` 出力例: `mode="side_by_side"`, `scope="head"`, `path=Path("/repo/foo.py")`, `cwd=Path("/repo")` → `"[Side-by-side] [HEAD] foo.py"`
- [ ] path が cwd の外側 → 絶対 path をそのまま表示
- [ ] `on_resize` イベント発火で `refresh_diff` が呼ばれる (Pilot で size 変更後 render の call count が増える)
- [ ] forced flag: `mode="side_by_side"` && `width < 100` で `forced=True` がヘッダに反映

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/splitter.py` 等の `on_resize` 実装
- 実装のヒント:
  - `self.size.width` は Resize 後に正しい値が入る。`__init__` 直後はゼロのことがあるため `width = self.size.width or self.NARROW_THRESHOLD` でフォールバック
  - `_build_header` の path 表記:
    ```python
    try:
        rel = path.relative_to(self._cwd)
        path_str = str(rel)
    except ValueError:
        path_str = str(path)
    ```
  - mode label: `"side_by_side"` → `"Side-by-side"`, `"inline"` → `"Inline"`
  - scope label: `"unstaged"` → `"Unstaged"`, `"staged"` → `"Staged"`, `"head"` → `"HEAD"`
  - ヘッダ Text に `header` Style を適用 (`stylize(self._styles.header)`)
  - `_render_renderable` を経由する形に Task 006 の `refresh_diff` をリファクタする (テスト容易性向上)
- 注意事項:
  - `on_resize` の頻発を避けるため、最後に渡した width を private 属性で保持し、変化がなければ再 render しない最適化を**入れても良い**が、本タスクでは MVP 単純化のため毎回呼ぶ
  - `mode` reactive 自体は変えないので、ユーザーがリサイズで広げたら自動的に side_by_side に戻る挙動が成立する (PRD §5.4)

## Files

- 変更: `src/aidd_fv/commands/widgets/diff_view.py` (`NARROW_THRESHOLD`, `_effective_mode`, `_build_header`, `on_resize`, `_render_renderable` を追加。`refresh_diff` をこれら経由にリファクタ)
- テスト: `tests/test_diff_view_narrow_fallback.py`
