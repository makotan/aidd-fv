# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 14:40

[← インデックスに戻る](./index.md)

---

## 調査1: Textual DirectoryTree のラベル描画拡張ポイント

**実施日時**: 2026-04-26 14:39
**目的**: ファイル／ディレクトリラベルに条件付きで色を適用する公式な拡張方法を特定する

### 調査方法
- venv の `textual/widgets/_directory_tree.py` および `_tree.py` を直接読解

### 調査結果
- `DirectoryTree.render_label(node, base_style, style) -> Text` が override 用 API として存在（_directory_tree.py:389）
- ノードは `TreeNode[DirEntry]` で、`node.data.path: Path` から対象パスを取得可能（_directory_tree.py:24-27）
- 既存実装は `node._label.copy()` に対して `directory-tree--folder` / `directory-tree--file` / `directory-tree--extension` の component class スタイルを適用しており、同じ仕組みでカスタム class を追加できる
- 再描画は `Tree.refresh()` で全ノードのラベル再計算を起こせる
- `process_label` は文字列→Text 変換のフックで、こちらは色付けには不向き（個別パスを渡されない）

### 関連ファイル
- `src/agent_tsumiki/commands/tui_app.py:88` - 既存の `_ExplorerTree(DirectoryTree)` 拡張点
- `.venv/.../textual/widgets/_directory_tree.py:389` - render_label 定義

### 結論
`_ExplorerTree.render_label` を override し、`Text.stylize` あるいは component class 経由で色を適用するのが最小侵襲。既存 `filter_paths` override と整合する。

---

## 調査2: git status マップの構築方法

**実施日時**: 2026-04-26 14:40
**目的**: パス → ステータスコードの辞書を効率的に取得する

### 調査方法
- `services/git_info.py` の現状 API 確認、`git status --porcelain=v1 -z` の仕様確認

### 調査結果
- 既存 `get_status_short` は `git status -s` をテキストで返すのみ。マップ化は呼び出し側で行う必要あり
- `--porcelain=v1` のフォーマットは「XY <space> path」（rename は `XY <space> orig -> new`）。X = index 状態、Y = work tree 状態
- `-z` オプションで NUL 区切りになり、空白を含むパスも安全に解析可能
- ステータスコードの主要マッピング:
  - `??` → untracked
  - ` M`, `MM` → modified（work tree）
  - `M ` → staged（modified）
  - `A `, `AM` → added (staged new)
  - ` D`, `D ` → deleted
  - `R ` → renamed
  - `UU`, `AA`, `DD` 等 → conflict

### 関連ファイル
- `src/agent_tsumiki/services/git_info.py:100` - get_status_short の実装

### 結論
新関数 `get_status_map(cwd) -> dict[Path, StatusCode]` を services 層に追加するのが妥当。`-z` でパース、enum/Literal の `StatusCode` 型を導入してテスト容易性を確保する。

---

## 調査3: ディレクトリ「配下に変更あり」集合の計算

**実施日時**: 2026-04-26 14:40
**目的**: ディレクトリラベルを一律色付けする際の判定アルゴリズム

### 調査方法
- アルゴリズム検討（コード調査不要）

### 調査結果
- status マップの各パスについて全祖先（cwd 直下まで）をセットに追加する単純なアプローチで O(N×D) （N=変更ファイル数、D=平均階層）
- 例: `src/foo/bar.py` が modified なら `src/foo`, `src` が dirty 集合に入る
- DirectoryTree の遅延ロードと無関係に集合は一括で構築できる（`git status` 結果のみで決まる）

### 結論
`get_status_map` の結果から `dirty_dirs: set[Path]` を派生させるヘルパを `_ExplorerTree` 側または services 層に置く。services 側に置けば単体テスト容易。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**: Textual の公開 API（`render_label`、component class）と既存 services 層の延長で完結。新規依存ライブラリ不要

### リスク
1. **遅延ロードノードの一貫性** - 対策: render_label が展開時にも呼ばれるため、map を保持していれば自動で適用される（追加処理不要）
2. **大規模リポジトリの porcelain 出力サイズ** - 対策: MVP では制限なし。問題が出たら top-N 制限を入れる
3. **Windows パス区切り** - 対策: 当面 macOS/Linux のみサポート（既存 TUI と同様）。`Path` 経由で正規化

### 推奨アプローチ
1. `services/git_info.py` に `StatusCode` Literal と `get_status_map(cwd) -> dict[Path, StatusCode]` を追加
2. `services/git_info.py` に `compute_dirty_dirs(map: dict[Path, StatusCode]) -> set[Path]` を追加
3. `_ExplorerTree` に `_status_map` / `_dirty_dirs` を保持、`refresh_git_status()` メソッドで再構築 + `self.refresh()`
4. `_ExplorerTree.render_label` を override、ファイル／ディレクトリ別に component class を選択
5. `tui_app.tcss` に `_ExplorerTree.COMPONENT_CLASSES` 用の色定義（`#A6E3A1` 系：untracked, `#F9E2AF` 系：modified, `#89B4FA` 系：staged, `#F38BA8` 系：deleted/conflict, `#CBA6F7` 系：renamed, ディレクトリ集約は modified と同色 もしくは中間色）
6. `TuiApp.action_refresh_git` と `on_file_view_pane_saved` から `_ExplorerTree.refresh_git_status()` を呼ぶ

---

*調査結果は時系列順に記録されています。*
