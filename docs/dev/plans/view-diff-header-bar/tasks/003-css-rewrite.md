---
id: "003"
title: "tui_app.tcss の #file-view-header 撤廃と #file-view-titlebar 系追加"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: low
---

# Task: tui_app.tcss の #file-view-header 撤廃と #file-view-titlebar 系追加

## Goal

`tui_app.tcss` の `#file-view-header` 系ルールを撤廃し、新しい 2 段構成 (`#file-view-titlebar` + `#tabs` 兄弟) に対応する CSS ルールを追加する。Task 002 (compose 再構築) と同 dev-impl サイクルで完結させる。

## Interfaces

```css
/* 🔵 view-diff-header-bar: タイトル行 (ファイル名 + 履歴ボタン) を tabs の上に配置。
   Plan: view-diff-tab-restore / view-diff-full-width の overlay / Horizontal 兄弟構成は
   本 Plan で 2 段構成に置換した。#file-view-header セレクタは削除済み。 */

#file-view-titlebar {
    height: 1;
    width: 100%;
    layout: horizontal;
}

#file-view-path {
    width: 1fr;
    height: 1;
    padding: 0 1;
    color: $text;
}

#tabs {
    width: 100%;
    height: 1fr;
}

#history-buttons {
    width: auto;
    height: 1;             /* 100% から 1 に変更: titlebar 高さに合わせる */
    layout: horizontal;
    padding: 0 1;
    background: transparent;
}

#history-buttons > Button {
    /* 既存と同一: min-width: 3; width: 3; height: 1; margin: 0 0 0 1; border: none */
}
```

削除されるルール:

```css
/* 削除: #file-view-header (Plan: view-diff-tab-restore で導入) */
#file-view-header { height: 1fr; width: 100%; layout: horizontal; }

/* 削除: #file-view-header > TabbedContent (Plan: view-diff-tab-restore) */
#file-view-header > TabbedContent { width: 1fr; height: 100%; }
```

> 信号機: 全要素 🔵 (Textual の素直なレイアウト原則)。

## Test Strategy

Task 001 で pin した以下のレイアウト invariant が Green になる:

- [ ] `#file-view-titlebar.region.height == 1`
- [ ] `#tabs.region.width >= view.content_region.width - 1` (border のみ控除、履歴ボタン分の控除なし)
- [ ] 履歴ボタンの Y 座標が tabs ヘッダの Y 座標より小さい (titlebar は tabs の上)
- [ ] `#file-view-path` の左 padding 1 セル (内部テキストの x 座標 == path region.x + 1)

非回帰:

- [ ] `tests/test_file_view_pane_history_buttons.py` の `set_history_buttons_enabled` 系・ボタン押下テスト
- [ ] `tests/test_tui_app_*` 全般 (TUI 起動 → 終了が崩れない)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss:19-49` — 現行の `#file-view-header` / `#history-buttons` ルール
- 実装のヒント:
  - 上部のコメントブロックを更新。`view-diff-tab-restore` の説明コメントを削除し、新 Plan 名に置換。
  - `#tabs` セレクタは TUI 全体で一意 (`HelpScreen > TabbedContent` など他 widget の Tabs と衝突しない)。FileViewPane 直下 + 既存テストが `#tabs` で参照しているのでそのまま使う。
  - `#history-buttons > Button` のルールは無変更で良いが、念のため確認。
- 注意事項:
  - **Task 002 と同 commit / 同 dev-impl サイクル** で完結させる。片方だけ適用するとレイアウトが破綻する (Plan: `view-diff-tab-restore` の Task 002+003 と同じ運用方針)。
  - HelpScreen の `HelpScreen > TabbedContent { ... }` ルール (180 行付近) には影響しない (子孫セレクタなので衝突しない) 🔵。

## Files

- 変更: `src/aidd_fv/commands/tui_app.tcss`
