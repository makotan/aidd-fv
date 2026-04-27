# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 05:05:00

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv の TUI 右上ペイン（`GitInfoPanel`）は現在、
`git_info.get_status()` が返す `branch` と `git status -s` の出力を
そのまま `Static.update()` で 1 つの `Text` として描画しているだけ。

これを次のように強化する：

1. **スクロール対応**: 行数や 1 行の長さに応じて縦横スクロール可能にする。
2. **worktree 識別**: ブランチ名の隣に `🌴`（linked worktree）/ `🌿`（main worktree）の絵文字マーカーを併記。アイコン選択は固定（差し替え可能な定数）。
3. **更新ファイル一覧（クリック可）**: branch 行の下に、リポジトリの更新ファイルをステータス記号 + 相対パス形式で 1 ファイル 1 行ずつ列挙。各行クリックで:
   - 中央 `FileViewPane` に該当ファイルを表示する
   - 左 `_ExplorerTree`（DirectoryTree）でそのファイルまでのディレクトリを自動展開し、ノードを選択状態にする

---

## ユーザーストーリー

### As a aidd-fv 利用者
I want to 右上に表示された更新ファイル一覧から、変更ファイルを直接クリックして開けるようにしたい。さらに現在地が main worktree なのか linked worktree なのかを一目で分かるようにしたい
So that 変更中のファイルを Tree から探さずに即座に開け、複数 worktree 環境でも自分の現在地を間違えにくくなる

---

## 要件定義

### 機能要件
1. **スクロール対応の右上ペイン**
   - 説明: ファイル数が多い／パスが長い場合でも全件確認可能。縦は overflow:auto、横は折り返さず overflow:auto。
   - 優先度: 高
   - 実現方法: `VerticalScroll` + 各行の `text-wrap: nowrap;`、もしくは `OptionList`（元々 ScrollView）で行管理。

2. **worktree アイコン表示**
   - 説明: ヘッダ行に `<icon> <branch>` を表示。main: 🌿 / linked: 🌴 / 非 git: アイコン無し。
   - 優先度: 高
   - 実現方法: `git rev-parse --git-dir` と `--git-common-dir` の出力（絶対パス化後）が等しければ main、異なれば linked。

3. **更新ファイル一覧（status 記号 + 相対パス）**
   - 説明: `get_status_map()` の結果から、StatusCode → 1 文字記号（M/A/D/R/?/U）に変換し、`{root}` からの相対パスを表示。
   - 優先度: 高
   - 実現方法: 既存 `get_status_map` を流用し、新たに「相対パス + 表示記号 + 絶対 Path」のレコード列を返す純粋関数を services 層に追加。

4. **行クリックで FileViewPane に表示 + Tree 展開**
   - 説明: 一覧の行クリックで該当ファイルを中央ペインに開き、左 DirectoryTree も対象ファイルまで自動展開・選択する。
   - 優先度: 高
   - 実現方法: 行クリック時に `Message`（例: `GitInfoPanel.FileChosen(path: Path)`）を post。`TuiApp` がこれを受けて `current_path` 更新（既存 `watch_current_path` で FileViewPane に伝播）+ `_ExplorerTree.reveal_path(path)` を呼び出す。

5. **更新トリガ**
   - 説明: 既存の `Ctrl+G` / `FileViewPane.Saved` 受信時に、ヘッダと一覧の両方を更新する。
   - 優先度: 中
   - 実現方法: `refresh_status()` を一覧再構築まで含む形に拡張。

### 非機能要件
- **パフォーマンス**: 一覧再描画は `get_status_map` 呼び出しを含むが、既存の Ctrl+G / Saved 経路に乗るため新規負荷増は最小。
- **セキュリティ**: 既存の git 実行は shell=False / argv 渡し維持（NFR-S1）。worktree 判定でも同方針。
- **テスト容易性**: services 層は純粋関数 + DI 維持。Widget は `FakeGitInfo` で差し替え可能とする。
- **保守性**: 行長 88 / Ruff 準拠 / `tui_app.py` 250 行制限を守る（新規 Widget は `commands/widgets/` に切り出し）。

---

## 技術的考慮事項

### 既存システムとの統合
- `services/git_info.py`: 純粋関数として `get_worktree_kind(cwd)` と `list_changed_files(cwd, root)` を追加
- `commands/widgets/git_info_panel.py`: `Static` 単体から「ヘッダ Static + スクロール可能なリスト」へリファクタ。テスト互換のため Widget API（`refresh_status`、コンストラクタ DI）は維持
- `commands/tui_app.py`: 新規 Message ハンドラで Tree 展開を実行
- `commands/widgets/explorer_tree.py`: 任意のパスまでノードを展開・選択する `reveal_path(path)` を追加

### 技術スタック
- **Frontend (TUI)**: Textual `Widget`, `VerticalScroll`, `OptionList`, `Static`, `Message`
- **Git ラッパ**: 既存 `_run_git()`（shell=False / argv）
- **Test**: pytest + Textual の `Pilot`（既存テスト方針踏襲）

### 制約条件
- `tui_app.py` を 250 行以内に保つ（split-tui-app plan）
- 全関数・メソッドに型ヒント必須
- Ruff format / ruff check が pass すること

---

## ユーザーインターフェース

### レイアウト案

```
┌── #git (Vertical, scrollable inner) ─────────────┐
│ 🌿 main                                          │  ← ヘッダ Static
│ ──────────────────────────────────────────────── │
│ M  src/aidd_fv/commands/widgets/git_info_panel.py│  ← OptionList 行
│ A  tests/test_git_info_panel.py                  │
│ ?? notes/scratch.md                              │
│ ...                                              │
└──────────────────────────────────────────────────┘
```

非 git ディレクトリ:
```
┌── #git ──────────────┐
│ (not a git repo)     │
└──────────────────────┘
```

### データフロー
```
[Ctrl+G / FileViewPane.Saved]
  → GitInfoPanel.refresh_status()
    → git.get_status() / get_worktree_kind() / list_changed_files()
    → ヘッダ更新 + OptionList 再構築
[OptionList 行クリック]
  → GitInfoPanel.FileChosen Message post
    → TuiApp.on_git_info_panel_file_chosen
      → self.current_path = path （FileViewPane 更新）
      → _ExplorerTree.reveal_path(path)（Tree 自動展開・選択）
```

---

## 疑問点・未解決事項

- [x] クリック挙動 → FileViewPane + Tree 展開 両方
- [x] worktree 表示 → 🌴 / 🌿 アイコン
- [x] 表示粒度 → ステータス記号 + 相対パス
- [ ] OptionList vs VerticalScroll+各行 Static の選択は実装時判断（OptionList を第一候補）
- [ ] DirectoryTree の遅延ロードノードに対する `reveal_path` 実装方針（祖先順 `expand_to(path)` ループ）

---

*このコンテキストは対話を通じて継続的に更新されています。*
