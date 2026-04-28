# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-28 06:09

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv のTUIアプリ右ペインにある view/diff パネル（`TabbedContent`）の上部、タブの右端に「前のファイルへ戻る (◀)」「次のファイルへ進む (▶)」ボタンを追加する。直近最大50件のファイル閲覧履歴を保持し、ファイルパス・表示モード(view/diff)・カーソル行を記録する。戻る/進む操作で該当ファイルを当時の状態で再表示する。永続化はしない（プロセス終了で消失してよい）。

---

## ユーザーストーリー

### As a aidd-fv の利用者（ファイルを行き来して読むエンジニア）
I want to view/diff パネル上部のボタンまたはキーバインド（Ctrl+[ / Ctrl+]）で直前に見ていたファイルに即座に戻り、また進める
So that 関連ファイルを行き来する閲覧作業の中断やパス再選択のコストをなくし、コンテキストを保ったまま読み解きを続けられる

---

## 要件定義

### 機能要件

1. **履歴ナビゲーションUI（◀ ▶ ボタン）**
   - 説明: `FileViewPane` の `TabbedContent` ヘッダ右端に2つのアイコンボタン（◀ / ▶）を配置
   - 優先度: 高
   - 実現方法: TabbedContent をラップする Horizontal/Container を追加し、Tab領域とボタン領域を共存させる
   - 受け入れ基準: タブと同一行右端に表示／無効時はグレーアウト／クリックで戻る・進む実行

2. **キーバインド**
   - 説明: `Ctrl+[` で戻る、`Ctrl+]` で進む
   - 優先度: 高
   - 実現方法: TuiApp の `BINDINGS` に追加
   - 受け入れ基準: フォーカスがTUI内のどこにあっても発火（テキスト入力中の競合は確認）

3. **履歴データモデル**
   - 説明: `(file_path: Path, mode: Literal["view","diff"], cursor_line: int)` のタプルを順序付きスタックで保持
   - 優先度: 高
   - 実現方法: 新規 `src/aidd_fv/commands/tui_file_history.py` モジュール
   - 受け入れ基準: dataclass or NamedTuple で型付け／最大50件／ファイル単位で上書き

4. **履歴記録ロジック**
   - 説明: ファイル選択イベントまたはタブ切替の直前に、現在のファイル状態を履歴に積む
   - 優先度: 高
   - 実現方法: `watch_current_path` の前処理 or `on_tabbed_content_tab_activated` で記録
   - 受け入れ基準:
     - 同一ファイル(view/diff切替)は最後のエントリを上書き
     - 50件超えたら最古を削除（FIFO）
     - 「戻る」操作中は履歴に積まない（ナビゲーション中フラグで抑制）
     - 「戻った」状態で新規ファイルを開いたら forward 履歴を破棄

5. **状態復元**
   - 説明: 戻る/進む実行時、ファイルを開き直し、表示モード(view/diff)を切替、カーソル位置(行)を復元
   - 優先度: 高
   - 実現方法: `FileViewPane.load_file()` + tab activation + `AnnotatedTextArea.cursor_location = (line, 0)`
   - 受け入れ基準: 行復元はビューポート内に表示されるよう自動スクロール

6. **worktree切替時の履歴クリア**
   - 説明: `tui_worktree_switch` のリロード時に履歴をリセット
   - 優先度: 中
   - 実現方法: 既存リロードフックから history.clear() を呼ぶ
   - 受け入れ基準: 切替直後は戻る/進むともに無効化

### 非機能要件
- **パフォーマンス**: 50件オーダーのスタック操作のためインメモリで O(1)〜O(n)、知覚遅延なし
- **セキュリティ**: 永続化なし、外部送信なし。考慮不要
- **可用性**: 履歴がない場合・端に到達した場合はボタン無効化、エラー出さず無操作
- **保守性**: 履歴ロジックを単一モジュールに分離し単体テスト可能。型ヒント完備、Ruffに準拠

---

## 技術的考慮事項

### 既存システムとの統合
- `FileViewPane` (src/aidd_fv/commands/widgets/file_view_pane.py): UI追加先
- `tui_app.py`: `current_path` reactive・キーバインド・worktreeリロードのオーケストレーション
- `tui_jump_navigation.py`: カーソル復元APIのリファレンス

### 技術スタック
- **Frontend (TUI)**: Textual（TabbedContent / Button / Container）
- **Backend**: Python 3.x、`dataclass` / `collections.deque(maxlen=50)`
- **Database**: なし（永続化不要）
- **その他**: pytest, Ruff

### 制約条件
- 既存の `FileViewPane` レイアウト（TabbedContent）を壊さない
- worktree切替・ファイルツリー再読込との競合を起こさない
- 既存テスト（tests/）を全て通す

---

## ユーザーインターフェース

### 画面・機能一覧
1. **FileViewPane ヘッダ右端ボタン群** - ◀ ▶ 2つのアイコンボタン、無効時はグレーアウト
2. **キーバインド** - Ctrl+[ (back) / Ctrl+] (forward)

### データフロー
```
ユーザーがDirectoryTreeでファイル選択
  → TuiApp.watch_current_path 発火
    → [Pre] 現在のFileViewPaneの状態(path, mode, cursor_line)を history.push()
    → FileViewPane.load_file(new_path)
    → 履歴ボタンの enabled/disabled 更新

ユーザーが ◀ ボタン or Ctrl+[ 押下
  → history.go_back() → HistoryEntry を返す
  → ナビゲーションフラグON
  → FileViewPane.load_file(entry.path)
  → タブを entry.mode に切替
  → cursor_location = (entry.cursor_line, 0)
  → ナビゲーションフラグOFF
```

---

## 疑問点・未解決事項

- [x] View/Diff切替の履歴扱い → 同ファイルは上書き
- [x] 戻った状態での新規ファイル選択 → forward履歴破棄（ブラウザ風）
- [x] キーバインド有無・キー → Ctrl+[ / Ctrl+]
- [x] worktree切替時の挙動 → クリア
- [x] ボタン見た目 → ◀ ▶
- [x] 上限到達時 → FIFOで古いものを削除
- [ ] テキスト入力モード中のキーバインド競合（実装時に確認）
- [ ] DiffView 側のスクロール位置復元はカーソル相当機能がないため、行ジャンプ可能か実装時に検証

---

*このコンテキストは対話を通じて継続的に更新されています。*
