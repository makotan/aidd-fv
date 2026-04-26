# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27 04:25

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 BINDINGS と `?` キーの利用状況

**実施日時**: 2026-04-27 04:22
**目的**: ヘルプオーバーレイで列挙すべき BINDINGS と、新規 `?` バインドの衝突確認

### 調査方法
- `grep -rn "BINDINGS\|Binding(" src/`
- `grep -rn "\"?\"" src/`

### 調査結果

#### グローバル BINDINGS — `TuiApp` (`src/aidd_fv/commands/tui_app.py:66-74`)

| キー       | アクション             | 説明         |
|----------|----------------------|--------------|
| ctrl+s   | save                 | Save         |
| ctrl+r   | reload               | Reload       |
| ctrl+g   | refresh_git          | Git refresh  |
| e        | external_editor      | Editor       |
| ctrl+a   | ai_palette           | AI palette   |
| ctrl+q   | quit                 | Quit         |
| ctrl+b   | toggle_right_pane    | Right pane   |

#### `#view` ペイン内 — `DiffView` (`src/aidd_fv/commands/widgets/diff_view.py:140-145`)

| キー  | アクション                     | 説明              | show |
|-----|----------------------------|-----------------|------|
| s   | toggle_mode                | side/inline     | False |
| i   | set_inline                 | inline          | False |
| 1   | set_scope('unstaged')      | unstaged        | False |
| 2   | set_scope('staged')        | staged          | False |
| 3   | set_scope('head')          | head            | False |

> 全て `show=False` のため、Textual 標準の Footer には現れない。
> ヘルプ画面で初めて発見できる「隠れた便利キー」。これがヘルプの主目的の一つ。

#### モーダル — `AICommandPalette` (`src/aidd_fv/commands/widgets/ai_command_palette.py:41`)

| キー     | アクション   | 説明     |
|--------|-----------|----------|
| escape | dismiss   | Cancel   |

> 既に `ModalScreen` を継承し `escape` で閉じる実装が存在。
> **新規 HelpScreen のリファレンス実装として参考になる。**

#### 他のウィジェットの BINDINGS

| Widget          | BINDINGS の有無 |
|-----------------|---------------|
| `_ExplorerTree` | なし（DirectoryTree 標準のみ） |
| `FileViewPane`  | なし（自前定義なし） |
| `AIChatPanel`   | なし（self.BINDINGS の独自定義は無し） |
| `GitInfoPanel`  | なし |
| `AppHeader`     | なし |
| `Splitter`      | なし |

#### `?` キーの利用状況

- 既存コードに `"?"` のキーバインド記述は **無し**。
- DirectoryTree 等の Textual 標準ウィジェットでも `?` はデフォルト未割当。
- **衝突なし**。グローバル `?` バインドを安全に追加可能。

### 関連ファイル
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)
- [src/aidd_fv/commands/tui_layout.py](../../src/aidd_fv/commands/tui_layout.py)
- [src/aidd_fv/commands/widgets/ai_command_palette.py](../../src/aidd_fv/commands/widgets/ai_command_palette.py)
- [src/aidd_fv/commands/widgets/diff_view.py](../../src/aidd_fv/commands/widgets/diff_view.py)

### 結論
- 新規 `?` バインドの追加は安全。
- ヘルプの真価は `show=False` の隠れバインドの可視化にある（DiffView の `s/i/1/2/3`）。
- `AICommandPalette` の実装パターン（`ModalScreen` + `escape`/`dismiss`）をそのまま流用できる。

---

## 調査2: 3ペインと widget の対応関係

**実施日時**: 2026-04-27 04:24
**目的**: 「ペイン単位で BINDINGS を集約」する際の所属判定ロジックを確定する

### 調査結果（`src/aidd_fv/commands/tui_layout.py`）

```
TuiApp
└── Horizontal
    ├── #tree (=_ExplorerTree)         ← tree ペイン
    ├── #splitter-left
    ├── #view (=FileViewPane)          ← view ペイン
    │   └── DiffView 等の子 widget     ← view ペインの BINDINGS として扱う
    ├── #splitter-right
    └── #right (=Vertical)             ← right ペイン
        ├── #git (=GitInfoPanel)
        └── #ai  (=AIChatPanel)
```

### ペイン判定アルゴリズム
1. App.focused から DOM ツリーを親に向かって辿る
2. 最初に id ∈ {"tree", "view", "right"} のノードに到達したら、それが現在のペイン
3. そのノード以下の全 widget の `BINDINGS` を「現在ペインのショートカット」として集約
4. 残り 2 ペインの BINDINGS は「その他」セクションへ

### 結論
- `id` ベースの単純な祖先探索で実装可能。
- Splitter にフォーカスがある場合（#splitter-left/right）はどのペインにも属さないため、「現在ペイン: なし → グローバル + その他」のフォールバック表示にする必要がある。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**: 既に `ModalScreen` のリファレンス実装（AICommandPalette）が同リポにあり、新規 `?` キーとの衝突もない。BINDINGS は Python class attribute として簡単に列挙できる。

### リスク
1. **タブ拡張の方式選択** — 今 `TabbedContent` を採用するか、後でリファクタするか。
   - 対策: タブ1個でも `TabbedContent` を初手から使えば後の差し替え不要。コストは小さい。
2. **Footer / 現状の表示との二重表示** — Footer に出ている bind は既に見えている。ヘルプで全部出すと冗長。
   - 対策: 「全部出す」を採用しつつ、ヘルプ内では `show=False` のものに小さなバッジ（例: 「隠し」）を付けるなどで明確化。
3. **`escape` の伝播** — モーダル内の `escape` がうっかり親に伝わるとアプリ終了等の挙動につながる。
   - 対策: `AICommandPalette` と同じく `ModalScreen` の `escape→dismiss` パターンに従えば自然に閉じ込められる。

### 推奨アプローチ
1. `commands/widgets/help_screen.py` を新設し `HelpScreen(ModalScreen[None])` を定義。
2. `compose()` でセクション3つ（Global / Current pane / Other）を縦並びで描画。タブ化に備えて `TabbedContent` を採用しタブは "Shortcuts" 一個から開始。
3. CSS で 80% サイズのオーバーレイを実現（`tui_app.tcss` に `HelpScreen` 用ルールを追加、または新規 `help_screen.tcss`）。
4. `TuiApp.BINDINGS` に `Binding("?", "show_help", "Help")` を追加し、`action_show_help()` で `self.push_screen(HelpScreen())`。
5. `HelpScreen.BINDINGS` に `("escape", "dismiss", "Close")`。

---

*調査結果は時系列順に記録されています。*
