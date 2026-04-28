---
id: 001
name: css-layer-overlay
title: 履歴ボタンを CSS layer で overlay 化し TabbedContent を全幅化
plan: view-diff-full-width
depends_on: []
complexity: low
files:
  - src/aidd_fv/commands/tui_app.tcss
  - src/aidd_fv/commands/widgets/file_view_pane.py
status: done
---

# TASK-001: CSS layer overlay で TabbedContent を全幅化

## 目的 / Why

🔵 `FileViewPane` の `#file-view-header` 内で TabbedContent が
`#history-buttons` と Horizontal に並んでおり、TabbedContent が `1fr`
として `auto` 幅のボタン分だけ横方向に縮む。結果、TextArea/DiffView の
右端が切れる。layers を使ってボタンを overlay 化し、TabbedContent を
ペイン全幅 (100%) にする。

## 仕様 / What

### CSS 変更 (`src/aidd_fv/commands/tui_app.tcss`)

🔵 `#file-view-header` セクション (現行 23-48 行付近) を以下に置換する。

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

🟡 既存の `layout: horizontal;` は削除する (layers 構成では不要)。

### `FileViewPane.compose()` (`src/aidd_fv/commands/widgets/file_view_pane.py`)

🟡 まずは現状の `with Horizontal(id="file-view-header"):` のままで動作
確認を行う。Textual の layers は親の layout 種別を問わず動作する想定。

🔴 動作確認で layer 指定が効かない / dock の挙動が不安定な場合に
限り、`Horizontal` を `Container` に変更する。その場合は import 文
(`from textual.containers import Container, Horizontal, VerticalScroll`)
の参照整合性に注意し、未使用 import を Ruff `F401` で残さない。

### 振る舞いの変更点

- TabbedContent (View/Diff タブ + 配下の TextArea/DiffView) が
  `#view` ペインの内側全幅を使う。
- 履歴ボタンはタブ行の右上に重なって表示される (位置は今までと同じ)。
- ボタン押下・disabled 制御 (`set_history_buttons_enabled`) は変更なし。

## テスト方針 / How to verify

### 通すテスト (既存)

- 🔵 `tests/test_file_view_pane_history_buttons.py`
  — id `#history-back` / `#history-forward` のマウント、disabled 制御、
  View/Diff の表示が壊れていないこと。
- 🔵 `tests/test_tui_history_navigation_unit.py`
  — Button.Pressed のハンドラ配線が壊れていないこと。
- 🔵 `tests/test_tui_app_layout.py` 系 (もし存在すれば)
  — レイアウト関連の non-regression。

### 回帰の観点

- TabbedContent の `region.width` が `#view` の inner width と等しい
  こと (= ボタン幅分の縮みがゼロ)。Pilot で
  `app.query_one("#tabs").region.width` と
  `app.query_one("#view").size.width - 2`  (border 1 セル × 2)
  を突き合わせるアサーションを追加するのが望ましい。
- ボタンが overlay でクリック可能 (Pilot の `await pilot.click("#history-back")`
  が成立) であること。

### 手動確認

- `uv run aidd-fv tui` で長い行を含むファイルを開き、ペインを十分広く
  したときに行が右端まで描画されること。
- 履歴を進める / 戻ることで右端のボタンが今まで通り操作できること。

## 完了条件 / Done

- [ ] `tui_app.tcss` の overlay 反映
- [ ] 必要なら `file_view_pane.py` のコンテナ種別調整 (最小変更)
- [ ] `uv run pytest -n auto --dist=loadgroup -p no:cacheprovider` グリーン
- [ ] `uv run ruff check .` / `uv run ruff format --check .` パス
- [ ] 手動 TUI で右端切れが解消されたことを確認

## 信号機 / Confidence

- 🔵 TabbedContent / history-buttons の id 構造を維持する点
- 🔵 既存公開 API (`set_history_buttons_enabled`) 不変の方針
- 🟡 CSS の `layers` + `dock: top` + `align: right top` の組合せ
- 🔴 Textual バージョンによる layers / dock 相互作用の挙動差
  (フォールバックとして `offset` 指定を用意)
