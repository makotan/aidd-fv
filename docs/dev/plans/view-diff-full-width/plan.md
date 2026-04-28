# Plan: view-diff-full-width

## Requirements Summary

`FileViewPane` の View/Diff タブ右端にある履歴ナビゲーションボタン
(◀ `#history-back` / ▶ `#history-forward`) を表示すると、TabbedContent
配下の TextArea / DiffView の右端が切れて表示される。原因は
`#file-view-header` が `layout: horizontal` で TabbedContent (`width: 1fr`)
と `#history-buttons` (`width: auto`, 約 8 セル) を同列に並べているため、
TabbedContent がボタン分だけ横方向に縮んでしまうこと。

ユーザー要望: View/Diff のコンテンツ表示エリアはペイン幅を最大限使う。
履歴ボタンは引き続き「View/Diff タブ行の右端・同じ行」に出す
(既存設計 `view-diff-nav-position` の意図を保つ)。

スコープ:

- `tui_app.tcss` のレイアウト変更で TabbedContent の幅を 100% にし、
  履歴ボタンは Textual の `layers` を用いてタブ行の右上に **重ねて表示**
  する。
- 必要に応じて `file_view_pane.py` の `compose()` のコンテナ種別
  (Horizontal → Container 等) を調整する。compose 出力の widget 構成
  (id / 階層) は変更しない。
- 既存テストの非破壊を維持する。

非スコープ:

- 履歴ボタンを別の場所 (AppHeader / Footer) に移動する案は採用しない。
- AppConfig や永続化など状態系の変更はしない。
- DiffView / AnnotatedTextArea の内部レンダリングロジックの変更はしない。

## Design Overview

### 現状 (問題)

```
#file-view-header  (Horizontal, width: 100%)
├── TabbedContent   (width: 1fr)            ← TextArea / DiffView を内包
│                                            ボタン分だけ横幅が縮む
└── #history-buttons (width: auto, ~8 cells, align: right top)
    ├── Button "◀"  #history-back
    └── Button "▶"  #history-forward
```

### 修正後 (overlay)

`#file-view-header` を 2 レイヤー (`base` + `nav`) 構成にし、
TabbedContent は `base` レイヤーで `width: 100%` を占有、
`#history-buttons` は `nav` レイヤーに乗せて `dock: top` +
`align: right top` で **タブ行の右上** に重ねる。レイヤーが分かれて
いるためボタンが TabbedContent の幅を縮めない。

```
#file-view-header  (layers: base nav, width: 100%, height: 1fr)
├── [base layer] TabbedContent  (width: 100%, height: 100%)
│                                ← TextArea / DiffView がフル幅で描画
└── [nav layer]  #history-buttons (layer: nav, dock: top,
                                   align: right top, height: 1)
                 ├── Button "◀" #history-back
                 └── Button "▶" #history-forward
```

### インターフェース契約 (変更しない)

- 🔵 widget id: `#file-view-header` / `#history-buttons` / `#history-back` /
  `#history-forward` を維持。
- 🔵 `FileViewPane.set_history_buttons_enabled(*, back: bool, forward: bool) -> None`
  の挙動は不変。
- 🔵 `Button.Pressed` イベント (`event.button.id == "history-back" |
  "history-forward"`) の発火は不変。
- 🔵 `TuiApp.on_button_pressed` (`tui_app.py:462` 付近) のディスパッチは不変。

### CSS 変更案 (`tui_app.tcss`)

```css
#file-view-header {
    height: 1fr;
    width: 100%;
    layers: base nav;
}

#file-view-header > TabbedContent {
    layer: base;
    width: 100%;
    height: 100%;
}

#history-buttons {
    layer: nav;
    dock: top;
    width: auto;
    height: 1;
    align: right top;
    padding: 0 1;
    background: transparent;
}

#history-buttons > Button {
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}
```

ポイント:

- 🟡 `layers` 指示で TabbedContent と history-buttons を別レイヤー化し、
  history-buttons はフローから外してフル幅 TabbedContent を阻害しない。
- 🟡 `background: transparent` で TabbedContent のタブ行が透けて見える
  ようにする (既存外観を可能な限り維持)。
- 🔴 Textual の `layers` + `dock` 組合せは Textual バージョンによっては
  挙動差があるため、E2E で目視と幅検証を行う。万一 dock とレイヤーが
  併存できない場合は `offset` でタブ行右上 (`offset: <width> 0` 相当)
  に位置決めするフォールバックに切り替える。

### 互換性

- compose 内の Horizontal を Container に変更する案を採るかは
  TASK-001 で実機確認して決定。Horizontal のままでも layers が効けば
  そのまま使えるため、最小変更を優先する。
- 既存テスト (`test_file_view_pane_history_buttons.py` /
  `test_tui_history_navigation_unit.py`) は widget 構造と公開 API を
  検証しており、幅・レイヤー指定には依存しないため非破壊で通る想定。

## Task Dependency Graph

```
001 (CSS overlay 適用 + 必要なら compose 微調整)
  └─ 002 (回帰テスト + ビジュアル確認 + 完了レポート)
```

- 001 → 002: 001 の修正後、既存テストグリーン + 手動 TUI 確認。

## Cross-Plan Dependencies

- `view-diff-nav-position`: 履歴ボタンを「View/Diff タブ行と同じ行の
  右端に置く」設計判断はこちらの Plan で確立済。本 Plan はその UI 配置
  方針を維持しつつ、TabbedContent 幅占有問題のみ解決する。
- `view-diff-history-nav`: 履歴スタックと set_history_buttons_enabled の
  公開 API を追加した Plan。本 Plan はこれらに変更を加えない。
- `pane-size-config` / `right-pane-toggle`: 右ペインの開閉・幅決定は
  TuiApp 側で行う。本 Plan は中央 (`#view`) ペイン内部のレイアウト
  問題のみを扱い、ペイン境界 (`#splitter-*`) には触れない。
