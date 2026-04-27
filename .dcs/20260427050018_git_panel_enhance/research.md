# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27 05:05:00

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 GitInfoPanel と関連経路

**実施日時**: 2026-04-27 05:01
**目的**: 改修対象 Widget の現状把握

### 調査方法
- `src/aidd_fv/commands/widgets/git_info_panel.py` を Read
- `src/aidd_fv/commands/tui_layout.py` / `tui_app.py` を Read
- `src/aidd_fv/services/git_info.py` を Read

### 調査結果
- `GitInfoPanel` は `Static` 1 個。`refresh_status()` で `get_status()` を呼び branch + `git status -s` を `Text` 化。
- `_format` は `branch` を bold、status_short をその下に追加。
- `Ctrl+G` / `FileViewPane.Saved` の両方から `refresh_status()` 呼出済。
- `services/git_info.py` には既に `get_status_map`（`Path → StatusCode`）がある。
- StatusCode は `untracked / modified / staged / deleted / renamed / conflict` の 6 種。

### 関連ファイル
- [src/aidd_fv/commands/widgets/git_info_panel.py](../../src/aidd_fv/commands/widgets/git_info_panel.py)
- [src/aidd_fv/services/git_info.py](../../src/aidd_fv/services/git_info.py)
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)
- [src/aidd_fv/commands/tui_layout.py](../../src/aidd_fv/commands/tui_layout.py)

### 結論
- 一覧表示の元データは `get_status_map` で揃う。サービス層には StatusCode → 表示記号の変換ヘルパと、`(path, code, rel_str)` レコードを返す純粋関数を追加すれば済む。
- Widget は内部構造を「ヘッダ + スクロール可能なリスト」に置き換える必要がある。

---

## 調査2: worktree の判定方法

**実施日時**: 2026-04-27 05:02
**目的**: 🌴 / 🌿 アイコン分岐の実装方法を確定

### 調査方法
- 実際にカレントリポジトリで `git rev-parse --git-dir` / `--git-common-dir` / `git worktree list` を実行

### 調査結果
- 通常の main worktree:
  - `git rev-parse --git-dir` → `.git`
  - `git rev-parse --git-common-dir` → `.git`
  - 両者が等しい
- linked worktree（`git worktree add` で作ったディレクトリ内）:
  - `--git-dir` → `.git/worktrees/<name>` 系のパス
  - `--git-common-dir` → 親リポジトリの `.git`
  - 両者は異なる

### 結論
- 判定アルゴリズム: 両コマンドの出力を `Path.resolve()` 後に比較。
  - 等しい → `"main"`
  - 異なる → `"linked"`
  - 非 git or `git` 未インストール → `None`
- 表記アイコンは固定定数:
  - `WORKTREE_ICON_MAIN = "🌿"`
  - `WORKTREE_ICON_LINKED = "🌴"`
  - `None` 時は無印（branch のみ）

---

## 調査3: Textual 側の API（スクロール / Tree 自動展開）

**実施日時**: 2026-04-27 05:03
**目的**: 一覧スクロール、DirectoryTree の指定パス展開・選択方法を確定

### 調査方法
- `.venv/lib/python3.12/site-packages/textual/containers.py` を grep
- `.venv/lib/python3.12/site-packages/textual/widgets/_tree.py` / `_directory_tree.py` を grep

### 調査結果
- Containers: `VerticalScroll` / `HorizontalScroll` / `ScrollableContainer` がある。
  - 縦横同時に欲しい場合は `ScrollableContainer` 単体 + 子要素 width=auto / nowrap で対応可能。
  - 既に `file_view_pane.py` で `VerticalScroll` を使用中。
- Tree API:
  - `Tree.select_node(node)` あり（`textual/widgets/_tree.py:996`）。
  - `TreeNode.expand()` / `expand_all()` あり（`_tree.py:262, 272`）。
  - `Tree.get_node_at_line(line_no)` あり。
  - `DirectoryTree` は遅延ロードのため、対象パスのノードは初期未生成。祖先方向に `expand()` を順次呼び（必要なら `await self.run_action("...")` 相当のリロード待ち）、最後に `select_node(node)` する戦略が必要。
- Textual の `OptionList` は `ScrollView` ベース（`_option_list.py:108`）で行スクロール内蔵。

### 結論
- 一覧ウィジェットには `OptionList` を採用すると行管理・選択・スクロールが標準提供されて実装が薄くなる。
- 横スクロールは `OptionList` 単体ではサポートが弱いため、長すぎるパスは末尾省略 (`…`) するか、外側に `HorizontalScroll` を被せる。第一候補は省略表示 + ホバーで full path をツールチップ／ステータス表示。
- `DirectoryTree` の自動展開は内部 `_paths_to_nodes` 等の private state ではなく、ルートから順に `_safe_is_dir` を見て `expand()` を呼ぶ実装にする（祖先パスを `Path.parents` から取得）。

---

## 調査4: クリック → FileViewPane 表示の既存経路

**実施日時**: 2026-04-27 05:04
**目的**: 既存の DirectoryTree.FileSelected → load_file の橋渡しを再利用可能か確認

### 調査結果
- `TuiApp.on_directory_tree_file_selected` で `self.current_path = event.path`
- `watch_current_path` で `FileViewPane.load_file(new)`
- → `current_path` reactive を更新するだけで FileViewPane 反映は無料。
- 一方 Tree 側は `select_node` で内部ハイライトのみ。`FileSelected` イベントは emit されない（ユーザ操作由来のみ）。よって TuiApp 側で明示的に両方トリガする実装が必要。

### 結論
- `GitInfoPanel.FileChosen(path)` Message を新設 → `TuiApp` が:
  1. `self.current_path = path`（FileViewPane へ）
  2. `_ExplorerTree.reveal_path(path)`（Tree 展開・選択）
  を実行する形で十分。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**: 既存サービス層 (`get_status_map`) と既存ファイル選択経路 (`current_path` reactive) が再利用でき、新規実装は「Widget 内部構造の差替」「サービス層 2 関数追加」「Tree.reveal_path ヘルパ追加」に収まる。

### リスク
1. **DirectoryTree の遅延ロード**
   - 概要: Textual 内部 API に踏み込みすぎるとバージョン更新で壊れやすい。
   - 対策: `expand()` と公開 API のみで段階展開する素朴実装に留め、失敗時は best-effort（ハイライトのみ）でフォールバック。
2. **worktree 判定での `git` 未インストール**
   - 概要: `_run_git` は `FileNotFoundError` を投げる。
   - 対策: `get_worktree_kind` 内で `try/except FileNotFoundError → None` 返却。既存パターンと整合。
3. **絵文字幅の不揃い**
   - 概要: ターミナルによっては絵文字が 2 セル幅扱いされる。
   - 対策: アイコンは branch の前に半角スペース 1 個挟むだけで吸収。レイアウト崩れは許容。

### 推奨アプローチ
- サービス層: 純粋関数 `get_worktree_kind(cwd) -> Literal["main","linked"] | None` と `list_changed_files(cwd, root) -> list[ChangedFile]` を追加。
- Widget 層: `GitInfoPanel` 内部を `Vertical(Static[ヘッダ], OptionList[一覧])` に変更。`OptionList.OptionSelected` を `FileChosen` Message へ変換。
- Tree 拡張: `_ExplorerTree.reveal_path(path)` を追加し、ルート → 親へと `expand()` を呼んで最終的に `select_node` する。
- App 層: `on_git_info_panel_file_chosen` を `TuiApp` に追加し `current_path` 設定 + `reveal_path` を呼ぶ。

---

*調査結果は時系列順に記録されています。*
