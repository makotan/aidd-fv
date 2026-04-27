# ラバーダックセッション - インデックス

**開始日時**: 2026-04-27 11:35:52
**最終更新**: 2026-04-27 11:35:52
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
TUI のブランチ名表示位置に worktree を選択できるプルダウンを追加する。
プルダウンで切り替えたら Tree とファイルをリロードする。

### カテゴリ
新機能の追加 / 既存機能（GitInfoPanel）の拡張

### 優先度
中

### 現在のステータス
- **イテレーション**: 1/10
- **フェーズ**: PRD作成完了
- **進捗**: ヒアリング完了 → PRD出力まで一括実施

---

## セッションファイル一覧

- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)
- [PRD](./prd.md)

---

## クイックサマリー

### 主要な要件
1. `GitInfoPanel` のヘッダ Static を `Select` ベースのプルダウンに置換し worktree 一覧から選択可能にする
2. worktree 切替時、未保存ファイルがあれば確認ダイアログを出す
3. 切替後は `root_path` を新 worktree に差し替え、Tree / FileView / GitInfoPanel をリロード（FileView は閉じる）
4. worktree が 1 つだけでもプルダウン UI は表示する

### 技術的な考慮事項
- `services/git_info.py` に `list_worktrees(cwd)` を新設（`git worktree list --porcelain` をパース）
- `TuiApp.root_path` を mutable にし、各子ウィジェットの `_cwd` / `path` を差し替える
- `FileViewPane.dirty` を起点にした確認モーダルが必要

### 次のステップ
- PRD レビュー → タスク分解 → 実装
