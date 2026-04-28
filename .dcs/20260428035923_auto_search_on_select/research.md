# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-28 04:01:07

[← インデックスに戻る](./index.md)

---

## 調査1: aidd-fv のレイアウト構造

**実施日時**: 2026-04-28 04:01:07
**目的**: 右上GitInfoPanelの位置と動的差し替え可否を確認

### 調査方法
- Explore エージェントで `src/aidd_fv/` 配下を構造調査
- `pyproject.toml` の依存ライブラリ確認

### 調査結果
- TUIフレームワーク: **Textual 8.2** (`textual[syntax]>=8.2,<9`)
- レイアウト定義: `src/aidd_fv/commands/tui_layout.py` L28-60 `build_main_layout()`
- 構造:
  ```
  Header
  ├─ ExplorerTree (#tree)
  ├─ Splitter
  ├─ FileViewPane (#view) ← View/Diffタブ
  ├─ Splitter
  └─ Vertical (#right)
     ├─ GitInfoPanel (#git) ← 右上
     └─ AIChatPanel (#ai)
  ```
- `#right` Vertical 内で children を `mount` / `remove` すれば差し替え可能
- 右ペイン状態管理: `src/aidd_fv/commands/tui_pane_state.py` L141-167 `toggle_right_pane()`

### 関連ファイル
- `src/aidd_fv/commands/tui_layout.py`
- `src/aidd_fv/commands/tui_pane_state.py`
- `src/aidd_fv/commands/widgets/`
- `pyproject.toml`

### 結論
右上Pane差し替えは技術的に可能。`#right` 内 children の先頭を SearchResultPanel と GitInfoPanel で切替える設計が適切。

---

## 調査2: テキスト選択機構の現状

**実施日時**: 2026-04-28 04:01:07
**目的**: view/diffで選択イベントをどう取得するか

### 調査方法
- `widgets/` 配下のソース確認

### 調査結果
- **AnnotatedTextArea** (`widgets/annotated_text_area.py`): TextArea派生。Textual TextArea標準の `selection` reactive を持つため、`watch_selection` で選択変更検知可能
- **DiffView** (`widgets/diff_view.py`): Static派生でRich Renderableを描画。標準では選択機構なし、read-only
- **FileViewPane**: View/Diffの2タブで切替

### 結論
- view側はTextArea標準の選択APIで対応可能
- **diff側は選択機構の追加実装が必要** ← 設計判断のキーポイント
  - 案A: DiffViewをTextArea派生に移行（read-only TextArea）
  - 案B: マウス/キーボードイベント独自ハンドリング
  - 案C: 当面viewのみ対応し、diffは後フェーズ

---

## 調査3: 既存検索機能と依存ライブラリ

**実施日時**: 2026-04-28 04:01:07
**目的**: 検索実装の出発点と必要な追加依存を確認

### 調査方法
- `services/` ディレクトリ確認
- `pyproject.toml` 依存リスト確認

### 調査結果
- 既存検索機能: **なし**（grep/ファイル検索の実装は未着手）
- 既存サービス: GitInfoService, FileIOService, DiffParser等
- 現依存: rich, textual[syntax], tree-sitter-ruby/typescript, typer
- gitignore解釈: 標準依存にはなし → `pathspec` 追加が候補

### 結論
- 検索サービスは新規追加（例: `services/search_service.py`）
- ripgrep存在確認 → あれば優先、なければPython実装でfallback
- `pathspec` を `uv add` で追加するのが現実的

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - Textualの選択APIとwidget mount/removeで実装パスが明確
  - 既存レイアウトを大きく崩さずに統合可能
  - 検索は独立サービスとして切り出せる

### リスク
1. **DiffViewの選択対応** - 対策: 段階実装（フェーズ1: viewのみ、フェーズ2: diff対応）
2. **大規模リポジトリでのパフォーマンス** - 対策: ripgrep優先 + 結果上限 + ワーカーcancel
3. **選択イベントの過剰発火** - 対策: 250msデバウンス + キーワード制約（2文字・空白なし）

### 推奨アプローチ
1. **フェーズ1（MVP）**: AnnotatedTextArea(view)選択検出 + .gitignore準拠ファイル列挙 + ripgrep優先grep + SearchResultPanel差し替え
2. **フェーズ2**: DiffView選択対応（TextArea化 or 独自ハンドリング）、結果からのジャンプ機能、キャッシュ
3. **フェーズ3**: 結果ハイライト、検索履歴、追加フィルタ（拡張子、case sensitive）

---

*調査結果は時系列順に記録されています。*
