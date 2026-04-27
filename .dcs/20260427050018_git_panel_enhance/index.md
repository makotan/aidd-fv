# ラバーダックセッション - インデックス

**開始日時**: 2026-04-27 05:00:18
**最終更新**: 2026-04-27 05:05:00
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
右上の `GitInfoPanel`（branch + `git status -s` の Static 表示）を、
スクロール対応・worktree識別・更新ファイル一覧クリック連動に強化する。

### カテゴリ
既存機能の改善

### 優先度
中（UX 向上）

### 現在のステータス
- **イテレーション**: 1/10
- **フェーズ**: PRD作成完了
- **進捗**: 要件確定・技術調査完了・PRD出力済

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document

---

## クイックサマリー

### 主要な要件
1. 右上ペインに縦横スクロール対応のファイル一覧を表示する
2. branch ヘッダに 🌴(linked worktree) / 🌿(main worktree) アイコンを併記する
3. 一覧の行クリックで、中央 FileViewPane に該当ファイルを表示しつつ、左 DirectoryTree もそのファイルまで展開・選択する

### 技術的な考慮事項
- `git rev-parse --git-dir` と `--git-common-dir` の同値比較で worktree 判定
- 既存の `get_status_map` を活用し、StatusCode 付きの相対パス一覧へ変換
- DirectoryTree の自動展開は内部の `_tree_nodes_by_path`（ロード済ノード）を辿るか、未ロード祖先を順次 `expand()` する必要がある（Textual 内部 API）
- スクロールは `VerticalScroll` または `OptionList`（後者は元から ScrollView ベース）

### 次のステップ
- [PRD](./prd.md) のレビュー
- 実装計画の確定（フェーズ分割、Widget分割方針）

---

*セッションの詳細は各ファイルを参照してください。*
