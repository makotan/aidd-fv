# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 14:40

[← インデックスに戻る](./index.md)

---

## アイデアの概要

`agent-tsumiki tui` で起動する Textual ベースの TUI ファイルエクスプローラーにおいて、左ペインの DirectoryTree のファイル名／ディレクトリ名を git の作業状態（untracked / modified / staged / deleted / renamed / conflict）に応じて色分けし、変更箇所を一目で把握できるようにする。ディレクトリは配下に何らかの変更が含まれていれば一律ハイライト色で表示する。

---

## ユーザーストーリー

### As a 開発者（agent-tsumiki TUI ユーザー）
I want to DirectoryTree 上で git の変更状態を色で識別する
So that 変更箇所を高速に発見し、必要なファイルへ即座に移動できる

---

## 要件定義

### 機能要件
1. **ファイルへの git ステータス色付け**
   - 説明: tree の各ファイルラベルに、git status に基づく色を適用する
   - 対象ステータス: untracked, modified, staged(=index に変更あり), deleted, renamed, conflict（VS Code/GitHub 風セット）
   - 優先度: 高
   - 実現方法: `DirectoryTree.render_label` を override し、`DirEntry.path` で status マップを参照して `Text.stylize` する

2. **ディレクトリへの集約色付け**
   - 説明: 配下に上記いずれかの変更を含むディレクトリは一律のハイライト色で表示
   - 優先度: 高
   - 実現方法: status マップの全パスについて親ディレクトリ集合を計算し、render_label でディレクトリノードならその集合に含まれるかで色を決める

3. **既存リフレッシュ経路への乗り入れ**
   - 説明: Ctrl+G および FileViewPane の Saved 受信時に、tree の status マップを再構築 → 再描画
   - 優先度: 高
   - 実現方法: `GitInfoPanel.refresh_status` と並行して `_ExplorerTree.refresh_git_status()` 的な公開メソッドを呼ぶ

4. **テーマ／カラー定義**
   - 説明: 色は CSS（`tui_app.tcss`）で component class として定義し、ハードコードしない
   - 優先度: 中
   - 実現方法: `directory-tree--git-modified` 等の component class を `_ExplorerTree.COMPONENT_CLASSES` に追加

### 非機能要件
- **パフォーマンス**: status マップ再構築は `git status --porcelain` 1 回のみ。tree が 1 万ノードでも 1 秒以内に再描画完了
- **保守性**: 色は CSS、ステータスコード解析は services レイヤに切り出して単体テスト可能にする
- **既存挙動**: 色付け以外（フィルタ・選択・展開）は完全に現行と同一動作を維持する

---

## 技術的考慮事項

### 既存システムとの統合
- `services/git_info.py`: 新規関数 `get_status_map(cwd) -> dict[Path, str]` を追加。`git status --porcelain` を解析してパス→ステータスコード辞書を返す
- `commands/tui_app.py::_ExplorerTree`: `render_label` を override、status マップを保持、`refresh_git_status()` 公開
- `commands/tui_app.py::TuiApp`: `action_refresh_git` および `on_file_view_pane_saved` で tree のリフレッシュも呼ぶ
- `commands/tui_app.tcss`: 色 component class の追加

### 技術スタック
- Python 3.12, Typer, Textual（DirectoryTree / Tree）, Rich（Text styling）
- subprocess で git CLI 呼び出し（既存路線踏襲）

### 制約条件
- Textual の DirectoryTree が遅延ロード（worker による `_load_directory`）であること。未展開ディレクトリのノードは存在しないため、色付けは「現在 tree に存在するノードのみ」が対象。展開時の新規ノードにも色を適用するため、status マップは展開時にも参照される必要がある（render_label が毎回呼ばれるので問題なし）
- `git status --porcelain` のパスは cwd からの相対。`DirEntry.path` は絶対 Path。比較時に揃える必要がある

---

## ユーザーインターフェース

### 画面・機能一覧
1. DirectoryTree（左ペイン） - 既存。色付けが追加されるのみ

### データフロー
```
[Ctrl+G / save 完了]
    ↓
TuiApp.action_refresh_git / on_file_view_pane_saved
    ├→ GitInfoPanel.refresh_status     (既存)
    └→ _ExplorerTree.refresh_git_status (新規)
            ↓
        services.git_info.get_status_map(cwd)
            ↓ dict[Path, StatusCode]
        _ExplorerTree._status_map / _dirty_dirs を更新 → self.refresh()
            ↓
        render_label(node) が status_map を参照して色適用
```

---

## 疑問点・未解決事項

- [x] 対象ステータスの範囲 → GitHub/VS Code 風セットで合意
- [x] ディレクトリ色付けロジック → 一律ハイライト
- [x] 更新タイミング → Ctrl+G + 保存後リフレッシュ
- [ ] 具体的な色（カラーコード）の決定 → PRD で提案、レビューで確定
- [ ] ignored ファイル（`.gitignore` 対象）の扱い → 色付け対象外でよいか
- [ ] サブモジュール内ファイルの扱い → 当面は色付け対象外（MVP）

---

*このコンテキストは対話を通じて継続的に更新されています。*
