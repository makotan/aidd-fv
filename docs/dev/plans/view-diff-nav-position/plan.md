# Plan: view-diff-nav-position

## Requirements Summary

`FileViewPane` の履歴ナビゲーションボタン (◀ `#history-back` / ▶ `#history-forward`) が
View/Diff タブの **上の行** に表示されている。これを以下のいずれかに変更する。

- **第1案 (推奨)**: View/Diff タブ行の **右端** に同じ行で配置する。
- **第2案 (フォールバック)**: 第1案が視覚的に難しい場合、View/Diff タブの上の行に
  **現在のファイル名** を表示し、その **右端** に履歴ボタンを置く。

ボタン ID (`#history-back` / `#history-forward`) と既存の `Button.Pressed` ハンドラ配線は
**不変**。レイアウト・CSS の変更が中心で、構造変更は第2案を採る場合のみ最小限に行う。

### 現状分析

`src/aidd_fv/commands/widgets/file_view_pane.py:80-108` の `compose()`:

```python
with Horizontal(id="file-view-header"):
    with TabbedContent(initial="view-tab", id="tabs"):
        with TabPane("View", id="view-tab"): ...
        with TabPane("Diff", id="diff-tab"): ...
    with Container(id="history-buttons"):
        yield Button("◀", id="history-back", disabled=True)
        yield Button("▶", id="history-forward", disabled=True)
```

`src/aidd_fv/commands/tui_app.tcss:31-46`:

```css
#history-buttons {
    width: auto;
    height: 3;
    layout: horizontal;
    align: right middle;
    padding: 0 1;
    dock: top;          /* ← これが原因で View/Diff の "上の行" に押し上がる */
}
```

`Horizontal` 内の子に `dock: top` が指定されているため、`#history-buttons` が
親 `Horizontal#file-view-header` の上端へ docking され、`TabbedContent` の上に
別行として浮いた状態になっている。

## Design Overview

### 第1案: タブ行右端に同じ行で配置 (CSS のみ変更)

`#history-buttons` の `dock: top` を削除すれば、`Horizontal` のレイアウトフローに戻り
`TabbedContent` (width: 1fr) の右側に `width: auto` の Container が並ぶ。`Horizontal` の
子は既定で上揃えのため、ボタン群はタブラベルと同じ行 (上端) に表示される。

```
┌─ FileViewPane ──────────────────────────────────────────┐
│  [ View ] [ Diff ]                              [◀] [▶] │  ← 同じ行
│  ─────────────────────────────────────────────          │
│  TextArea / DiffView 領域                               │
└─────────────────────────────────────────────────────────┘
```

CSS 変更要点 (🔵):

- `#history-buttons` から `dock: top` を **削除**
- `align: right top` に変更してボタンをタブラベル行の高さに揃える
- `height` は Textual `TabbedContent` のタブヘッダ高さに合わせて調整 (既定 3 → 必要なら 1〜3)
- `#file-view-header` を `layout: horizontal` で `height: 1fr`、子 `TabbedContent` を `width: 1fr` のまま維持

トレードオフ:
- 🟡 ボタン下 (4 行目以降) の右側カラムが空白になる。`TextArea` がボタン領域の
  下に伸びないため、右端に細い縦の余白が発生する。許容できる範囲 (Terminal UI として
  通常)。完全に避けたい場合は Textual `layer` でオーバーレイする手法もあるが、
  複雑度が上がるため第1案ではシンプルに採用しない。

### 第2案: ファイル名ヘッダ行 + 右端ボタン (構造追加)

第1案の見栄えが許容できない場合のフォールバック。`FileViewPane` の compose 構造を
2 行ヘッダに変更する。

```
┌─ FileViewPane ──────────────────────────────────────────┐
│  src/aidd_fv/commands/tui_app.py                [◀] [▶] │  ← 新規 ヘッダ行
│  [ View ] [ Diff ]                                      │
│  ─────────────────────────────────────────────          │
│  TextArea / DiffView 領域                               │
└─────────────────────────────────────────────────────────┘
```

構造変更:
- `Vertical#file-view-header` の中に
  - `Horizontal#file-view-titlebar` (新規): `Static#current-file-name` (1fr) + `Container#history-buttons` (auto)
  - `TabbedContent#tabs` (height: 1fr)
- `load_file()` / `clear()` で `#current-file-name` の `update()` を呼ぶ

トレードオフ:
- 🟡 1 行縦に消費する。
- 🟡 `load_file` / `clear` でのファイル名更新フックが追加される (副作用注意)。
- 🔴 ファイル名表示は本要件で初出のため、絶対パスにするか相対パスにするか確定が必要。
  → cwd からの相対パスを既定とする (TuiApp の cwd 基準)。

### 採用ルール

- **第1案を先に実装**して動作確認する。タブ行とボタンが視覚的に揃い、許容できれば終了。
- 揃わない・違和感がある場合のみ、**第2案に切り替えて再実装**する。第1案の CSS は
  ロールバックする。両案の同居はしない。

## Task Dependency Graph

```
001-relocate-history-buttons-css   (第1案, CSS 修正)
        │
        └─ (視覚確認 NG の場合のみ)
              │
              ▼
        002-fallback-filename-header-row   (第2案, 構造変更)
        │
        ▼
003-layout-tests-and-doc-update    (テスト追記・docs/dev/context.md 反映)
```

## Cross-Plan Dependencies

- 既存 Plan `view-diff-history-nav` で導入された `#history-back` / `#history-forward`
  ボタンと `Button.Pressed` ハンドラに **依存**するが、ID とハンドラは不変なので
  ロジック改変は不要。レイアウトのみ調整する。
- `auto-search-on-select` 等の他 Plan が `FileViewPane` を継承・配置している場合
  も影響なし (compose 構造の外側からは ID クエリのみ使用)。
