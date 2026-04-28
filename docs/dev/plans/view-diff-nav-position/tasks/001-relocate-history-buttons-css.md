---
id: "001"
title: "履歴ボタンを View/Diff タブ行の右端に配置 (CSS 修正)"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: 履歴ボタンを View/Diff タブ行の右端に配置 (CSS 修正)

## Goal

`#history-buttons` の `dock: top` を解除し、`Horizontal#file-view-header` の
レイアウトフローに戻すことで、◀ / ▶ を View/Diff タブと同じ行の右端に表示する。
ID と Python 側 compose 構造は変更せず、CSS 変更のみで解決する。

## Interfaces

CSS 変更 (`src/aidd_fv/commands/tui_app.tcss`):

```css
/* 🔵 view-diff-nav-position TASK-001:
   View/Diff タブ行の右端に履歴ボタンを配置する。dock を外し
   Horizontal#file-view-header のフローに戻す。 */
#file-view-header {
    height: 1fr;
    width: 100%;
    layout: horizontal;          /* 🔵 既存の Horizontal Widget の暗黙挙動を明示 */
}

#file-view-header > TabbedContent {
    width: 1fr;
    height: 100%;
}

#history-buttons {
    width: auto;
    height: 3;                   /* 🟡 Textual TabbedContent タブヘッダ高さに合わせて調整 */
    layout: horizontal;
    align: right top;            /* 🔵 タブラベルと垂直位置を揃える (旧: right middle) */
    padding: 0 1;
    /* 🔵 dock: top を削除する。これが上の行に押し上げていた原因。 */
}

#history-buttons > Button {
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}
```

> 信号機:
> - `#history-buttons` から `dock: top` を削除: 🔵
> - `align: right top` への変更: 🔵 (View/Diff タブの上端に揃える意図)
> - `height: 3` の数値: 🟡 (Textual の `Tabs` 行が実測 3 行のはず。実機で要確認)

## Test Strategy

- [ ] `tests/test_file_view_pane_layout.py` (新規 or 既存ファイル拡張): `Pilot` で
      アプリ起動後、`#history-back` と `#tabs` のスクリーン上 Y 座標がほぼ同じ
      (差 ≤ 2) ことを assert する
      (例: `back_btn.region.y` と `tabs.region.y` を比較)。
- [ ] `#history-back.region.x + region.width` ≒ `#file-view-header.region.x + region.width`
      (右端配置確認、許容差 ≤ 2)。
- [ ] 既存テスト `tests/test_file_view_pane_history_buttons.py` が引き続き通る
      (ID 変更なし)。
- [ ] 既存テスト `tests/test_tui_history_navigation_unit.py` の click 系
      (`pilot.click("#history-back")`) が引き続き通る (位置変更で当たり判定が
      変わっても問題ないこと)。
- [ ] エッジケース: 右ペイン非表示 (`Ctrl+B` 後) でも履歴ボタンが View/Diff タブと
      同じ行に残ること (TextArea 拡張時の追従)。

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss:14-46` (現状の `#view`, `#file-view-header`,
    `#history-buttons`)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:80-108` (compose, 変更不要)
- 実装のヒント:
  - CSS のみ変更。Python 側は触らない。
  - `dock: top` を削除するだけで `Horizontal` 直下の 2 つ目の子として
    自然に右側に並ぶ (TabbedContent が `1fr`, 履歴ボタンが `auto`)。
  - `align: right top` でタブラベル行に揃える。`height: 3` は実機確認して
    必要なら `height: 1` に詰める。
- 注意事項:
  - ボタン下 (4 行目以降) の右側カラムが空白になる。要件上「右端に出せれば
    OK」なので許容。完全に潰したい場合は第2案 (`002-...`) に切り替える。
  - 既存テスト群がボタンの **存在と ID** に依存しているだけで配置に依存していない
    ことを `grep` で確認済み (`tests/test_file_view_pane_history_buttons.py` 等)。
  - `uv run aidd-fv tui` で TUI を起動して目視確認することがゴール判定の必須条件。

## Files

- 新規: `tests/test_file_view_pane_layout.py` (任意。既存ファイル拡張でも可)
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- テスト: `tests/test_file_view_pane_history_buttons.py` (既存 — 通過確認のみ),
          `tests/test_tui_history_navigation_unit.py` (既存 — 通過確認のみ)
