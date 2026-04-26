---
id: "007"
title: "AnnotatedTextArea.render_line で gutter マーカーと行背景を描画"
status: done
priority: 2
dependencies: ["004"]
estimated_complexity: high
---

# Task: AnnotatedTextArea.render_line で gutter マーカーと行背景を描画

## Goal

タスク 004 で骨組みを作った `AnnotatedTextArea` に `render_line(y)` の override を実装し、
`changed_lines` に登録された行に対して gutter 末尾 1 セルにマーカー記号 (added=▎ /
modified=▎ / deleted=◢) を描画し、行のテキスト部分に COMPONENT_CLASSES のスタイルを
適用する。textual 公式 API の `Strip` と `Segment` のみを使う (PRD NFR-006)。

## Interfaces

```python
# annotated_text_area.py の差分追加
from rich.segment import Segment
from rich.style import Style
from textual.strip import Strip


_MARKER_BY_KIND: dict[ChangeKind, str] = {                        # 🔵 PRD §5.4
    "added":    "▎",
    "modified": "▎",
    "deleted":  "◢",
}

_COMPONENT_BY_KIND: dict[ChangeKind, str] = {                     # 🔵 PRD §5.3
    "added":    "text-area--added-line",
    "modified": "text-area--modified-line",
    "deleted":  "text-area--deleted-line",
}


class AnnotatedTextArea(TextArea):
    # ... 既存 (タスク 004) ...

    def render_line(self, y: int) -> Strip:                       # 🔵 PRD FR-5
        """super().render_line(y) で得た Strip を加工し、変更行に
        gutter マーカーと行背景を適用する。

        - line_num = y + 1 (1-based)。`changed_lines.get(line_num)` で kind を取得
        - kind が None → super の Strip をそのまま返す (現行の TextArea と同一挙動)
        - kind がある:
            1. component class を `get_component_rich_style(name)` で取得
            2. base Strip の text segments を Segment.apply_style で塗る
               (deleted は色のみ、added/modified は背景込み)
            3. gutter 末尾 1 セルに marker 記号を Style 付きで挿入
        - 結果として返す Strip は cell width を維持する (textual 制約)
        """
```

> 信号機:
> - 🔵 マーカー記号と component class: PRD §5.3 / §5.4 で明示
> - 🔴 gutter の「末尾 1 セル」位置の取得方法は textual のレンダリング詳細に依存。
>   `text_area.gutter_width` 等の API で位置を計算する必要がある。実装中に要検証

## Test Strategy

- [ ] 変更行が無いファイル (`changed_lines = {}`) では super().render_line と
      cell-by-cell で完全に一致する (回帰: 編集動作を壊していない)
- [ ] `changed_lines = {2: "modified"}` のとき、y=1 (line_num=2) の Strip に
      `text-area--modified-line` の Style が含まれる Segment が出現する
- [ ] `changed_lines = {3: "added"}` のとき、y=2 の Strip の gutter 部分に "▎" 記号
      (緑相当の Style) が含まれる
- [ ] `changed_lines = {5: "deleted"}` のとき、y=4 の gutter に "◢" 記号が含まれ、
      行背景は変化しない (PRD §5.4: deleted は色のみ)
- [ ] cell width が super().render_line と同じ (0 でも len 違いでもない) → ターミナル
      レイアウトを壊さない
- [ ] `changed_lines` を更新すると `watch_changed_lines` が refresh をトリガし、
      次回 render_line で新しい状態が反映される (Pilot 経由)
- [ ] 編集中に行が増減しても、行番号ベース (1-based) のマッピングが破綻しない
      (変更マーカーは load_file 時のスナップショットで OK / PRD §3.1 FR-6)

## Implementation Notes

- 参照すべき既存コード:
  - textual `TextArea.render_line` のソース (公開 API: `Strip` 型を返す)
  - `Strip.adjust_cell_length`, `Segment` の apply_style
  - tcss `tui_app.tcss` (タスク 008 で追記される component class スタイル定義)
- 実装のヒント:
  - 最初は **super().render_line を呼んだ後で Strip を後加工** する形が安全
  - gutter 末尾 1 セルの位置は textual バージョンで `gutter_width` プロパティから
    取得できる場合が多い。取れない場合は Strip 内の最初の `Segment` の cell length を
    見て手動算出
  - Style 取得は `self.get_component_rich_style("text-area--modified-line")` が公式 API
  - deleted の場合だけ「直前の new-side 行」にマーカーを置く挙動は `_parse_diff_hunks`
    側で吸収済み (PRD FR-4 §5.3)
- 注意事項:
  - `_render_line` (アンダースコア付き) や private API には触らない (PRD NFR-006)
  - textual 8.x の `TextArea.render_line` は Strip を返す。8.x → 9.x で破壊的変更があれば
    `textual<9` の上限を維持しつつ要再評価 (PRD §8.1)
  - 編集による行ずれ (insert/delete) を完全に追跡しない方針 (PRD §3.1 FR-6 注釈):
    save 時の `_recompute_changed_lines` で再計算する設計

## Files

- 新規: なし (タスク 004 で作ったファイルに追記)
- 変更: `src/aidd_fv/commands/widgets/annotated_text_area.py`
- テスト: `tests/test_annotated_text_area_render_line.py` (新規、Pilot ベースの統合テスト
  または Strip の content を直接 assert する小テスト)
