---
id: "003"
title: "tui_app.tcss を Horizontal 構成向けに書き換え"
status: done
priority: 1
dependencies: ["002"]
estimated_complexity: medium
---

# Task: tui_app.tcss を Horizontal 構成向けに書き換え

## Goal

`#file-view-header` 周辺の CSS から `layers: base nav` / `dock: top` / `align: right top` などの overlay 用ルールを撤去し、Horizontal 兄弟レイアウトに合わせて TabbedContent (1fr) + `#history-buttons` (auto) の横並びとして再構成する。タブ見出しが履歴ボタンと描画上重ならないようにする。

## Interfaces

```css
/* src/aidd_fv/commands/tui_app.tcss
   🔵 view-diff-tab-restore: layers + dock オーバーレイを撤去し
   Horizontal 兄弟レイアウトでタブと履歴ボタンを並べる。 */

#file-view-header {                               /* 🔵 layers 削除 */
    height: 1fr;
    width: 100%;
    layout: horizontal;
}

#file-view-header > TabbedContent {               /* 🔵 layer 削除 / 1fr で残り幅占有 */
    width: 1fr;
    height: 100%;
}

#history-buttons {                                /* 🔵 dock / align / layer 削除 */
    width: auto;
    height: 100%;
    layout: horizontal;
    padding: 0 1;
    background: transparent;
}

#history-buttons > Button {                       /* 🔵 既存通り */
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}
```

## Test Strategy

- [ ] `Tabs` widget (TabbedContent 内部) の `region.width` が `#view.size.width - history_buttons.region.width - 数セル` 程度を確保する (≥8 セル)
- [ ] `#history-buttons.region.width` が約 6〜10 セル (Button 2 個 + margin/padding) の範囲に収まる
- [ ] `#history-back.region.y == #tabs (Tabs widget).region.y` (同じ行に並ぶ。`view-diff-nav-position` 要件維持)
- [ ] `#history-forward.region.x + region.width` が `#file-view-header.region.x + region.width` から ≤ 4 セル以内 (右端アライメント)
- [ ] Task 001 の `test_tabs_and_history_do_not_overlap` が **Green** に転じる
- [ ] 既存 `tests/test_file_view_pane_layout.py::test_history_buttons_aligned_with_or_above_tabs` / `::test_history_buttons_right_aligned` が pass のまま
- [ ] エッジケース: ターミナル幅が 40 セルなど狭い場合でも Tabs の region.width が 0 にならない (履歴ボタン分を引いた残りが負にならない)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss:19-53` (現状の `#file-view-header` 系ルール)
  - 旧 commit (auto-search-on-select 直前) に近い `view-diff-full-width` プラン適用時の CSS が参考。ただし「タブ部分の全幅」ポリシーは案 A では一部後退するため、CSS コメントに `Plan: view-diff-tab-restore で Plan: view-diff-full-width の "100%" ポリシーを部分的に上書き` 旨を記す。
- 実装のヒント:
  - 既存ファイル `tui_app.tcss` の該当ブロック (line 19-53 周辺) を一括書き換え。コメントの `view-diff-full-width TASK-001` プレフィクスは削除し、本プラン名に差し替える。
  - `align: right top` を撤去しても、Horizontal 内で `#history-buttons` が右端に来るかは要検証。来ない場合は `#file-view-header { content-align: right top }` ではなく、TabbedContent を `width: 1fr` で先に伸ばすことで自動的に history-buttons が右端に押し出される (Textual の box layout 仕様)。
- 注意事項:
  - **Task 002 と同 commit / 同 dev-impl サイクルで完結させる**。CSS だけ先に変更すると `Container(id="file-view-header")` のままだと layout: horizontal が反映されないこともあるため、ペアで実装すること。
  - `view-diff-full-width` プランの旧ドキュメント (`docs/dev/plans/view-diff-full-width/`) は更新不要。本プラン plan.md の Cross-Plan Dependencies に上書き旨を明記済み。

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- テスト: 既存の `tests/test_file_view_pane_layout.py`、`tests/test_file_view_pane_history_buttons.py`、Task 001 の新規ファイル
