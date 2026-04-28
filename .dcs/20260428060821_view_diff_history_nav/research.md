# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-28 06:09

[← インデックスに戻る](./index.md)

---

## 調査1: view/diffパネルの構造

**実施日時**: 2026-04-28 06:08
**目的**: ボタン配置可能性とファイル表示フローの把握

### 調査方法
- Explore agent による `src/aidd_fv/` 配下の構造調査

### 調査結果
- **FileViewPane** (`src/aidd_fv/commands/widgets/file_view_pane.py`) がメインウィジェット
- **TabbedContent** + **TabPane** の2タブ構成（View/Diff、79-96行目）
- View側は `AnnotatedTextArea`（編集可能）、Diff側は `DiffView`（Static派生）を `VerticalScroll` でラップ
- タブヘッダ右端にボタン配置可能

### 関連ファイル
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)

### 結論
TabbedContent をラップする Container を導入し、タブ列の右端に Button を並べるのが現実的。

---

## 調査2: ファイル選択〜表示フロー

**実施日時**: 2026-04-28 06:08
**目的**: 履歴記録のフックポイント特定

### 調査結果
- `DirectoryTree.FileSelected` → `TuiApp.watch_current_path()` (260-271行目)
- → `FileViewPane.load_file(path)`
- タブ切替時 `on_tabbed_content_tab_activated` (269-286行目) で diff の lazy ロード

### 関連ファイル
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)

### 結論
- 履歴 push のフックは `watch_current_path` の入口（path変更直前の現状を記録）
- view↔diff切替の上書きは `on_tabbed_content_tab_activated` で記録

---

## 調査3: カーソル/行情報の取得・復元

**実施日時**: 2026-04-28 06:08
**目的**: 「表示していた行数」復元の実現性確認

### 調査結果
- `AnnotatedTextArea.cursor_location = (row, col)` で復元可能
- `tui_jump_navigation.py` (57-76行目) で実績あり
- DiffView は Static派生で直接スクロール位置保持はできない → 行ジャンプ用に類似実装が必要

### 関連ファイル
- [src/aidd_fv/commands/tui_jump_navigation.py](../../src/aidd_fv/commands/tui_jump_navigation.py)
- [src/aidd_fv/commands/widgets/annotated_text_area.py](../../src/aidd_fv/commands/widgets/annotated_text_area.py)

### 結論
- View側はカーソル復元で行を再表示可能
- Diff側は MVP では行0復元 or 既存スクロールに任せる、要望次第で行ジャンプ拡張

---

## 調査4: 状態管理パターン

**実施日時**: 2026-04-28 06:08
**目的**: 履歴管理モジュールの設計指針

### 調査結果
- `tui_pane_state.py` (右ペイン状態) のヘルパモジュールパターンが既存
- TuiApp は薄い委譲、ロジックは別モジュールに集約
- `tui_worktree_switch.py` がリロード＋状態リセットを実装済み（履歴クリアのフックポイント候補）

### 関連ファイル
- [src/aidd_fv/commands/tui_pane_state.py](../../src/aidd_fv/commands/tui_pane_state.py)
- [src/aidd_fv/commands/tui_worktree_switch.py](../../src/aidd_fv/commands/tui_worktree_switch.py)

### 結論
新規 `src/aidd_fv/commands/tui_file_history.py` を作成し、履歴管理クラス `FileHistory` を集約。`TuiApp` は薄い呼び出し側に留める。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - TabbedContent ヘッダ右端へのButton配置はTextualで可能
  - カーソル復元APIは既存利用実績あり
  - 既存worktree切替リロードの拡張だけで履歴クリア可能
  - 永続化不要のため設計が単純

### リスク
1. **テキスト入力中のキーバインド競合** - 対策: `AnnotatedTextArea` のキー処理を確認、必要なら `priority=True` または別キー検討
2. **DiffViewの行復元** - 対策: MVPは記録のみ・復元は0行から、Phase2でジャンプ実装
3. **TabbedContent ヘッダのレイアウト崩れ** - 対策: tcss調整で右端固定、テスト追加

### 推奨アプローチ
1. 履歴データモデル (`HistoryEntry` dataclass + `FileHistory` クラス) を新規モジュールで実装、単体テスト
2. `FileViewPane` のレイアウト改修（TabbedContent + ボタン Container）、tcssで右端配置
3. `TuiApp.watch_current_path` の前処理で push、ナビゲーションフラグで二重記録防止
4. キーバインドを `BINDINGS` に追加
5. worktreeリロードフックで `history.clear()`
6. 統合テスト（`pilot` 経由でボタン押下→ファイル切替）

---

*調査結果は時系列順に記録されています。*
