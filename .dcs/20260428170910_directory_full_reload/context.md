# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-28 17:15

[← インデックスに戻る](./index.md)

---

## アイデアの概要

TUI（`aidd-fv tui`）の `Ctrl+R`（Reload）操作で、現在開いているファイルの再読込に加えて、左ペインのディレクトリツリー全体（サブディレクトリ含む）も再列挙してファイルシステムの最新状態に同期する。git ステータスと検索結果パネルもあわせて更新し、`Ctrl+R` を「TUI 全体の状態同期キー」として再定義する。`e`（外部エディタ）復帰後の挙動はスコープ外（変更しない）。

---

## ユーザーストーリー

### As a aidd-fv TUI を使う開発者
I want to `Ctrl+R` 一つでファイル・ディレクトリツリー・git ステータス・検索結果を最新状態に同期したい
So that 外部ツール（git, IDE, スクリプト）でファイルを変更・追加・削除した後も、TUI を再起動せずに即座に同期できる

---

## 確定した要件

### 機能要件
1. **`Ctrl+R` でファイルビュー再読込（既存動作）**
   - 現状の `FileViewPane.reload()` を継続。
2. **`Ctrl+R` でディレクトリツリー再列挙（新規）**
   - `_ExplorerTree.reload()` を呼び、ファイルシステム上の追加・削除・リネームを反映。
3. **`Ctrl+R` で git ステータス更新（新規）**
   - `_ExplorerTree.refresh_git_status()` と `GitInfoPanel.refresh_status()` を呼ぶ（`action_refresh_git` 相当）。
4. **`Ctrl+R` で検索結果パネルをリセット（新規）**
   - 直前の検索結果を消去（`SearchResultPanel.clear()` を新設し呼ぶ、または空の `SearchResult` で update）。
5. **状態保持: できる限り**
   - **展開状態**: リロード前に展開済みノードのパス一覧を取得 → `reload()` 完了後に各パスを再展開する（best-effort）。
   - **選択位置**: `current_path` がある場合は `reveal_path(current_path)` で復元。

### 非機能要件
- **パフォーマンス**: DirectoryTree.reload は非同期。UI スレッドをブロックしない。
- **互換性**: 既存テストが落ちない（特に `tests/` 配下の TUI テスト群）。
- **保守性**: `action_reload` の処理量が増えるため、worktree 切替（`tui_worktree_switch.py`）と同様にヘルパー関数として切り出す方針を検討。

### スコープ外
- 外部エディタ（`e`）復帰後の挙動変更（今回は触らない）
- ファイル監視（watchdog 等）による自動リロード
- 別キーバインド（F5, Ctrl+Shift+R 等）の追加

---

## 技術的考慮事項

### 既存 API の活用
| API | 場所 | 役割 |
|---|---|---|
| `_ExplorerTree.reload()` | `widgets/explorer_tree.py`（DirectoryTree継承） | ツリー再列挙。`AwaitComplete` を返す |
| `_ExplorerTree.refresh_git_status()` | `widgets/explorer_tree.py:97` | git status マップ再取得 + 再描画 |
| `_ExplorerTree.reveal_path(path)` | DirectoryTree 標準 | 指定パスを展開・選択 |
| `GitInfoPanel.refresh_status()` | `widgets/git_info_panel.py` | git パネル更新 |
| `FileViewPane.reload()` | `widgets/file_view_pane.py:290` | 現在ファイルの再読込 |
| `SearchResultPanel.clear()` | **未実装** | 新規追加が必要 |

### Textual `DirectoryTree.reload()` の挙動（検証結果）
- 内部実装（`textual/widgets/_directory_tree.py:206`）: `_load_queue` を破棄し、ルートノードを `reload_node(self.root)` で再構築。子ノードは展開時にオンデマンド読込。
- **展開状態は保持されない**。cursor は `_loader` ワーカ内で限定的に維持されるが、サブツリー再展開後にずれる可能性あり。
- → 展開状態保持は呼び出し側で実装する必要がある（reload 前に expanded path 列挙 → reload 後に reveal_path で再展開）。

### 既存テーブル・先行事例
- `_apply_worktree_switch`（`tui_worktree_switch.py`）が「ルート差替+全体リロード」の参考になる。今回は root 不変なのでより単純。

---

## ユーザーインターフェース

### 画面・機能の変化
- 左ペイン（DirectoryTree）: `Ctrl+R` で外部追加されたファイル/ディレクトリが見えるようになる
- 右ペインの GitInfoPanel: ステータス更新
- 検索結果パネル（表示中の場合）: クリアされる（古い結果が紛れない）
- フッター/ヘッダ: 既存表示維持（Reload ラベルは継続）

### データフロー
```
Ctrl+R 押下
  → action_reload()
      ├─ FileViewPane.reload()                  # 現在ファイル再読
      ├─ expanded_paths = collect_expanded()    # 展開状態退避
      ├─ await _ExplorerTree.reload()           # ツリー再列挙
      ├─ for p in expanded_paths: reveal_path(p)# 再展開
      ├─ _ExplorerTree.refresh_git_status()     # tree git色
      ├─ GitInfoPanel.refresh_status()          # git パネル
      └─ SearchResultPanel.clear()              # 検索結果クリア
```

---

## 疑問点・未解決事項

- [x] ツリーの展開状態は保持すべきか → **できる限り保持**
- [x] git status も同時に更新するか → **更新する**
- [x] 検索結果はリセットすべきか → **クリアする**
- [x] 外部エディタ復帰後（`e` キー）も同様にツリー再読込すべきか → **スコープ外**
- [x] 別キー（F5 / Ctrl+Shift+R）も用意するか → **不要、Ctrl+R で十分**
- [ ] `SearchResultPanel.clear()` の実装方針（新メソッド追加 vs 空 SearchResult の update）→ 実装時に決定（推奨: 新メソッド `clear()` を追加）

---

*このコンテキストは対話を通じて継続的に更新されています。*
