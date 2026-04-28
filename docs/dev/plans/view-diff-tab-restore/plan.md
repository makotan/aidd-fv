# Plan: view-diff-tab-restore

## Requirements Summary

中央ペイン (`FileViewPane`) の **View / Diff タブが画面に表示されなくなっている** バグの修正。

直近の `auto-search-on-select` プランで `FileViewPane.compose` に `Container(id="file-view-header")` ラッパを追加し、CSS で `layers: base nav` 構成にして履歴ボタン (◀/▶) を nav レイヤーで `dock: top + align: right top` のオーバーレイとして配置するように変更したことが退行の入口。

スコープ:
- やる: タブ行 (`Tabs` widget) を可視に戻す。履歴ボタンの右上配置は維持する。`#tabs` / `#view-tab` / `#diff-tab` / `#history-back` / `#history-forward` の id・公開 API は維持する。
- やらない: 履歴ボタンのキーバインドや動作変更、DiffView 自体の表示、auto-search 機能の挙動変更。

## Root Cause

🔴 主因: `#history-buttons { layer: nav; dock: top; width: 100%; ... }` が **base レイヤー (TabbedContent) のタブヘッダ行 (Y=0) と物理的に重なる**。Textual の `dock: top` は layers 宣言に関わらず親コンテナの先頭 1 行を分割消費するわけではないが、`width: 100%` + `align: right top` の Container は同じ Y=0 の行を覆う形で nav レイヤーに描画され、内部の `Button` が不透明背景 (`$panel`) を持つため右側数セルのタブを上書きする。さらに TabbedContent の `Tabs` widget が描画する見出し行と nav オーバーレイが Y=0 で完全衝突しており、視覚的に「タブが消えた」状態に見えている。

🟡 補助要因:
- `#file-view-header > TabbedContent { height: 100% }` の高さ計算が dock 領域を含んだ結果、タブ見出しの相対位置が overlay と完全一致する。
- `#history-buttons > Button` に背景未指定のため Textual 既定 (`$panel` 系) が効き、tab ラベル文字を上書きする。

🔵 既存テストが捉えられていない理由:
- `tests/test_file_view_pane_layout.py:28-55` の `test_history_buttons_aligned_with_or_above_tabs` は **Y 座標の一致** を OK 条件にしている。視覚的に重なって見えなくなるケースを検出できない。
- `Tabs` widget の region.width / 描画ラベルを assert するテストが無い。

## Design Overview

採用案: **案 A — `#file-view-header` を Horizontal 兄弟レイアウトに戻す。layers / dock を撤去。**

理由: 「兄弟は重ならない」レイアウト原則で再発を物理的に防げる。トレードオフは「タブ行下の ContentSwitcher (本文 = TextArea / DiffView) の幅が ~8 セル縮む」ことだが、元から history-buttons が full-width で被さっていた状態と比べれば本文の見え方はむしろ改善する。タブラベル幅 (View + Diff = 十数セル) には十分余裕がある。

### compose 構造の変化

```
[Before]
FileViewPane (#view)
└─ Container(id="file-view-header")              # layers: base nav
   ├─ TabbedContent(id="tabs")                    # layer: base, width 100%, height 100%
   │   ├─ TabPane(id="view-tab") ─ AnnotatedTextArea(#text-area)
   │   └─ TabPane(id="diff-tab") ─ VerticalScroll(#diff-scroll) ─ DiffView(#diff-view)
   └─ Container(id="history-buttons")             # layer: nav, dock: top, width: 100%
       ├─ Button(#history-back)
       └─ Button(#history-forward)

[After (案 A)]
FileViewPane (#view)
└─ Horizontal(id="file-view-header")              # layout: horizontal
   ├─ TabbedContent(id="tabs")                    # width: 1fr, height: 100%
   │   └─ ... (View / Diff tab pane は変更なし)
   └─ Container(id="history-buttons")             # width: auto
       ├─ Button(#history-back)
       └─ Button(#history-forward)
```

### CSS の変化

| セレクタ | Before | After |
|----------|--------|-------|
| `#file-view-header` | `height: 1fr; width: 100%; layers: base nav` | `height: 1fr; width: 100%; layout: horizontal` |
| `#file-view-header > TabbedContent` | `layer: base; width: 100%; height: 100%` | `width: 1fr; height: 100%` (layer 削除) |
| `#history-buttons` | `layer: nav; dock: top; layout: horizontal; width: 100%; height: 1; align: right top; padding: 0 1; background: transparent` | `width: auto; height: 100%; layout: horizontal; padding: 0 1; background: transparent` |
| `#history-buttons > Button` | `min-width: 3; width: 3; height: 1; margin: 0 0 0 1; border: none` | 変更なし (top に上揃えされるため `align-vertical: top` を必要なら追加) |

### 公開 API 変更

無し。`FileViewPane.set_history_buttons_enabled(*, back: bool, forward: bool) -> None` を含むメソッド・id 体系はすべて維持する。

### 信号機

- 🔵 案 A の構造 (Horizontal 兄弟): Textual の素直なレイアウト原則。Plan: view-diff-full-width 以前に近い構造への巻き戻しに相当。
- 🟡 `#history-buttons { width: auto }`: Textual の Container がボタン群の合計幅 (約 8 セル) を `auto` で算出することに依存。実測で確認する必要あり。
- 🟡 `align-vertical: top` の要否: 履歴ボタンを Tabs と同じ Y 行に揃えるための調整。CSS 当て方は実装時に決定。

## Task Dependency Graph

```
001 (Red: 可視性テスト)
  └→ 002 (compose を Horizontal に)
       └→ 003 (CSS を Horizontal 構成に書き換え)
            ├→ 004 (既存 layout テスト追従)
            └→ 005 (full_view_pane_width テスト緩和)
```

001 は実装前に Red を確認するためのテスト先行タスク。002 と 003 は片方だけだとレイアウトが破綻するため連続して実装し、両方完了で 001 が Green になる。004 / 005 は 003 まで完了後に並列で進められる。

## Cross-Plan Dependencies

- Plan: `view-diff-full-width` の `#file-view-header > TabbedContent { width: 100% }` ルールを上書きする形で書き換える。当該プランの目的「タブ部分の長い行を right edge まで描画」は **本プランで一部後退** する (履歴ボタン分の ~8 セル分タブ本文が縮む)。互換性ノートを `tui_app.tcss` のコメントに残す。
- Plan: `view-diff-nav-position` の「履歴ボタンを View/Diff タブ行と同じ行に配置」要件は維持される。
- Plan: `auto-search-on-select` で導入された SearchResultPanel 切り替えとは独立 (右ペインのみが対象)。

## Files

- 変更:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` (compose 構造)
  - `src/aidd_fv/commands/tui_app.tcss` (#file-view-header / #history-buttons / TabbedContent)
  - `tests/test_file_view_pane_layout.py` (assertion を Horizontal 構成向けに更新)
  - `tests/test_file_view_pane_history_buttons.py` (`test_tabbed_content_uses_full_view_pane_width` を緩和)
- 新規:
  - `tests/test_file_view_pane_tabs_visible.py` (Red ガードのための可視性テスト)
