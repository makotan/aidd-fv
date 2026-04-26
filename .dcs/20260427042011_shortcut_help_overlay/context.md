# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 04:25

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv の TUI に「ショートカット一覧オーバーレイ（ヘルプ画面）」を追加する。

- トリガー: `?` キー
- サイズ: 画面の約 80%（オーバーレイ／モーダル）
- 内容: ショートカットの一覧。表示順は上から
  1. **グローバル**で使えるショートカット
  2. **今選択しているところ**（フォーカス中のウィジェット）で使えるショートカット
  3. **それ以外**のショートカット
- 閉じる: `esc`
- 将来拡張（**今回は対象外**）: config 設定をタブで追加。タブUIを意識した構造にしておくと後で楽。

---

## ユーザーストーリー

### As a aidd-fv の利用者
I want to `?` を押してショートカット一覧を一目で確認したい
So that 覚えていない・初見の機能でもキーバインドを発見・参照できる

---

## 要件定義（暫定）

### 機能要件
1. **ヘルプオーバーレイの表示**
   - 説明: `?` キー（グローバル）でショートカット一覧モーダルを開く
   - 優先度: 高
   - 実現方法: Textual の `ModalScreen` を継承した `HelpScreen` を `push_screen` で表示

2. **3セクション構成のショートカット表示**
   - 説明: 上から「グローバル / 現在フォーカス中の領域 / その他」の順で見出し付き表示
   - 優先度: 高
   - 実現方法: 表示時点での `App.BINDINGS` と `App.focused.BINDINGS`（および祖先 widget の BINDINGS）を集約・分類

3. **閉じる**
   - 説明: `esc` でモーダルを閉じる
   - 優先度: 高
   - 実現方法: `ModalScreen.BINDINGS` に `escape` を追加

4. **将来のタブ拡張に備えた構造**
   - 説明: 「ショートカット」タブ単独で開始するが、後で「Config」タブを足せる構造で実装
   - 優先度: 中（今回はスコープ外、ただし設計考慮）

### 非機能要件
- **パフォーマンス**: ヘルプ表示は即時（<50ms 体感）
- **保守性**: BINDINGS が増えても自動的に反映される（手動メンテ不要）
- **ターミナル互換**: 80% 表示はターミナル幅・高さに対する相対計算

---

## 技術的考慮事項

### 既存システムとの統合
- **`TuiApp` の BINDINGS** (`src/aidd_fv/commands/tui_app.py:66-74`):
  - `ctrl+s` Save / `ctrl+r` Reload / `ctrl+g` Git refresh / `e` Editor /
    `ctrl+a` AI palette / `ctrl+q` Quit / `ctrl+b` Right pane
- **`DiffView.BINDINGS`** (`src/aidd_fv/commands/widgets/diff_view.py:140-145`):
  - `s` toggle_mode / `i` set_inline / `1`/`2`/`3` set_scope
- **`AICommandPalette.BINDINGS`** (`src/aidd_fv/commands/widgets/ai_command_palette.py:41`):
  - 詳細未確認（次イテレーションで読み込む）
- 新規 `?` バインドを `TuiApp.BINDINGS` に追加。
- 新規 `HelpScreen(ModalScreen)` を `commands/widgets/help_screen.py` に配置（または `commands/screens/`）。

### 技術スタック
- **Frontend (TUI)**: Textual / Rich
- **言語**: Python 3.12
- 既存の `Splitter` / `AppHeader` のような単独 widget の慣習に倣う

### 制約条件
- 既存 BINDINGS と `?` の競合がないこと（DiffView 等で `?` を使っていないか要確認 → 暫定 OK）
- `escape` をモーダル内のみで処理し、グローバルに伝播させない

---

## ユーザーインターフェース

### 想定レイアウト（テキスト）

```
┌─────────────────── Help (80% overlay) ───────────────────┐
│ ## Global                                                │
│   Ctrl+S    Save                                         │
│   Ctrl+R    Reload                                       │
│   ...                                                    │
│                                                          │
│ ## Current focus: DiffView                               │
│   s         toggle side/inline                           │
│   1/2/3     scope                                        │
│                                                          │
│ ## Other                                                 │
│   (FileViewPane / ExplorerTree / ... の BINDINGS)        │
│                                                          │
│                                       [Esc] to close     │
└──────────────────────────────────────────────────────────┘
```

### データフロー
1. `?` 押下 → `TuiApp.action_show_help()` → `push_screen(HelpScreen(...))`
2. `HelpScreen.compose()` 時に
   - グローバル: `App.BINDINGS`
   - フォーカス中: `App.focused` および ancestor widgets の `BINDINGS`
   - その他: 残りすべての widget クラスの `BINDINGS`
3. `Esc` → `dismiss()`

---

## 確定事項（イテレーション 1〜2）

| 項目 | 決定 |
|------|------|
| カテゴリ | 新機能の追加 |
| 優先度 | 高 - すぐに必要 |
| Textual 理解度 | あまり理解していない → 実装ガイド時に簡単な補足を入れる |
| 「現在選択中」の粒度 | **ペイン単位**（tree / view / right） |
| ペイン判定 | フォーカス widget の祖先を辿り、最初に id ∈ {tree,view,right} のノード配下の全 BINDINGS を集約。Splitter フォーカス時は「ペインなし」フォールバック |
| 「その他」の範囲 | **他ペインのみ**（フォーカス中以外の 2 ペインの BINDINGS） |
| `show=False` バインド | **表示する**。さらに「隠し」バッジで視覚的に区別 |
| タブ構造 | **今から TabbedContent**。「Shortcuts」タブ1つから開始、将来「Config」タブを追加可能 |
| オーバーレイサイズ | **幅 80% / 高さ 80%**、中央配置 |
| トリガーキー | `?`（グローバル） |
| 閉じるキー | `esc` |
| 表示メタ情報 | キー + 説明（+ 隠しバッジ）。アクション名は内部識別のみで非表示 |

## 残課題（PRD 作成時に決める）

- [ ] HelpScreen ファイル配置: `commands/widgets/help_screen.py` か `commands/screens/help_screen.py` か → 既存慣習に合わせて `commands/widgets/` で十分（PRD で確定）
- [ ] CSS 配置: 既存 `tui_app.tcss` に追記 vs 新規 `help_screen.tcss` → PRD で確定
- [ ] テスト戦略: ModalScreen の単体テスト + キーバインド表示の検証

---

*このコンテキストは対話を通じて継続的に更新されています。*
