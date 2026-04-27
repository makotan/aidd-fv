# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 11:35:52

[← インデックスに戻る](./index.md)

---

## アイデアの概要

TUI 右上 `GitInfoPanel` でブランチ名を表示している部分を、`Select` プルダウンに置換し、現在の worktree と他の worktree を一覧から選択して切り替えられるようにする。切替後はアプリケーションの作業ルートを当該 worktree のパスに変更し、Tree / FileView / GitInfoPanel をすべてリロードする。

---

## ユーザーストーリー

### As a 複数 worktree で開発するユーザー
I want to TUI のヘッダから現在の worktree を選び直したい
So that 別ターミナルを開かずに main / 機能ブランチ / hotfix を行き来して差分を確認できる

---

## 要件定義

### 機能要件

1. **worktree 一覧プルダウンの表示**
   - 説明: `GitInfoPanel` のヘッダ `Static` を `Select` (Textual) に置換し、`(worktree_icon) (branch名)` を選択肢として表示。`prompt` には現在 worktree を表示
   - 優先度: 高
   - 実現方法: `services/git_info.py::list_worktrees(cwd)` を新設し、`Select` の options を構築

2. **worktree 切替実行**
   - 説明: プルダウンで別の worktree を選んだら、TUI の作業ルートを切替先 worktree のパスへ変更し、Tree / FileView / GitInfoPanel をすべて新パスでリロードする
   - 優先度: 高
   - 実現方法: `Select.Changed` を `GitInfoPanel.WorktreeChanged` Message に変換し、`TuiApp` 側で `_apply_worktree_switch(new_path)` を実行

3. **未保存ファイル時の確認ダイアログ**
   - 説明: 切替前に `FileViewPane.dirty == True` なら、確認モーダルを表示し「破棄して切替 / キャンセル / 保存して切替」から選択
   - 優先度: 高
   - 実現方法: `widgets/confirm_dialog.py` (新規) を `push_screen` で開き、結果に応じて `_apply_worktree_switch` を呼び分け。キャンセル時は `Select` の値を旧値に戻す

4. **切替後の FileView クローズ**
   - 説明: 切替後は `FileViewPane` を空にし、`current_path = None` にして Tree のフォーカスをルートへ戻す
   - 優先度: 高
   - 実現方法: `FileViewPane.clear()` 相当 (新設) と `_ExplorerTree.path = str(new_root)` + `reload()`

5. **単一 worktree でもプルダウン表示**
   - 説明: worktree が 1 つしかなくても `Select` UI を表示する（一貫性のため）
   - 優先度: 中
   - 実現方法: `list_worktrees` の戻り値長さに関わらず `Select` を構築

6. **非 git ディレクトリでの非表示**
   - 説明: `not a git repo` 表示時は従来通り `Select` を出さず、ヘッダのみ dim 表示
   - 優先度: 中
   - 実現方法: `refresh_status` 内で `NotAGitRepoError` を catch して `Select.display = False`

### 非機能要件

- **パフォーマンス**: `git worktree list --porcelain` の呼び出しは `refresh_status()` のたびに行うが、典型 10 worktree 以下で 50ms 以下を想定
- **安全性**: subprocess 呼び出しは shell=False / argv 渡しを徹底（NFR-S1 既存方針継続）
- **保守性**: 既存の `get_branch` / `get_worktree_kind` の挙動は変更しない（後方互換）。`Select` UI 部分はテスト可能な純粋関数（`list_worktrees`）と Widget 層に分離
- **テスト**: `list_worktrees` 単体テスト + `GitInfoPanel` での worktree 切替 Message 発火テスト + `TuiApp` での確認ダイアログフロー App テスト

---

## 技術的考慮事項

### 既存システムとの統合

- `GitInfoPanel`: ヘッダの `Static` を `Select` (または Static + Select の Horizontal) に置換
- `TuiApp`:
  - `root_path` を mutable にし、`_apply_worktree_switch(new_path)` ヘルパを追加
  - `_ExplorerTree.path` を更新して `reload()` を呼ぶ
  - `FileViewPane._cwd` を更新し `clear()`
  - `GitInfoPanel._cwd` を更新し `refresh_status()`
  - `current_path = None`

### 技術スタック
- Frontend: Textual (`Select`, `ModalScreen`)
- Backend: 既存 `git` subprocess wrapper を流用
- なし（純粋に既存スタック内）

### 制約条件
- worktree のパスが現在の TUI 作業ディレクトリ外でも遷移可能とする（`pwd` を超えて切替を許す）
- `git worktree list --porcelain` の出力に含まれる `bare` worktree や `detached` HEAD は表示するが選択時のラベルは `(detached: <sha7>)` などで識別可能にする

---

## ユーザーインターフェース

### 画面・機能一覧
1. **GitInfoPanel ヘッダ** — `Select` + (オプションで) prefix Static でアイコン表示
2. **WorktreeSwitchConfirmDialog** (新規 ModalScreen) — dirty 時のみ表示

### データフロー
```
[User] Select でworktreeを選ぶ
  → Select.Changed event
  → GitInfoPanel.on_select_changed
  → post_message(WorktreeChanged(new_path))
  → TuiApp.on_git_info_panel_worktree_changed
    ├ if FileViewPane.dirty:
    │   push_screen(WorktreeSwitchConfirmDialog, callback)
    │     └ on result: discard / cancel(rollback Select) / save+switch
    └ else:
        _apply_worktree_switch(new_path)
          ├ root_path = new_path
          ├ _ExplorerTree.path = str(new_path); .reload()
          ├ FileViewPane._cwd = new_path; .clear()
          ├ GitInfoPanel._cwd = new_path; .refresh_status()
          └ current_path = None
```

---

## 疑問点・未解決事項

- [ ] `Select` のラベルに worktree 用カスタム widget が必要か（icon 描画の都合）→ 第一段階では `Text("🌿 main")` のように prompt 文字列に埋め込みで OK と判断
- [ ] 切替後、worktree のディレクトリ構造を一切知らない場合の Tree 初回表示遅延 → DirectoryTree 標準の lazy load に任せる
- [ ] `bare` repository をどう扱うか → MVP では無視 (list_worktrees の結果から bare を除外)

---

*このコンテキストは対話を通じて作成されました。*
