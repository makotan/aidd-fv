# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27 11:35:52

[← インデックスに戻る](./index.md)

---

## 調査1: 現状の GitInfoPanel ヘッダ実装

**実施日時**: 2026-04-27 11:35
**目的**: ブランチ表示位置とアーキテクチャを把握する

### 調査方法
- Read `src/aidd_fv/commands/widgets/git_info_panel.py`
- Grep `git_info`, `worktree`, `branch`

### 調査結果
- ヘッダは `Vertical` 内の `Static("", id="git-header")` で `f"{icon} {branch}"` を表示
- アイコンは `WORKTREE_ICON_MAIN = 🌿` / `WORKTREE_ICON_LINKED = 🌴`
- `refresh_status()` がヘッダ更新と OptionList 更新を担当
- `NotAGitRepoError` catch で非 git 時に dim 表示し OptionList を非表示

### 関連ファイル
- [src/aidd_fv/commands/widgets/git_info_panel.py](../../src/aidd_fv/commands/widgets/git_info_panel.py)

### 結論
ヘッダ部分を `Static` から `Select` に置換すれば、既存 `refresh_status()` のフローに追従できる。

---

## 調査2: TuiApp の root_path 取り回し

**実施日時**: 2026-04-27 11:36
**目的**: worktree 切替時に root を変えられるか / 影響範囲を確認

### 調査方法
- Read `src/aidd_fv/commands/tui_app.py`
- Grep `root_path`, `cwd` in `tui_app.py`, `tui_layout.py`

### 調査結果
- `TuiApp.__init__(root_path: Path)` で受領後、`compose()` 経由で `tui_layout.build_main_layout(root_path=...)` に渡される
- `tui_layout` の `_ExplorerTree(str(root_path), ...)`、`FileViewPane(cwd=root_path, ...)`、`GitInfoPanel(cwd=root_path, ...)` で初期化
- 初期化以後 `root_path` は `TuiApp.root_path` に保存され、`_build_diff_context()` でのみ参照
- `_ExplorerTree.path` (DirectoryTree 標準) を変更すれば再ロード可能
- `FileViewPane._cwd` / `GitInfoPanel._cwd` は private 属性で外部から差し替え可能だが API としては未公開

### 関連ファイル
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)
- [src/aidd_fv/commands/tui_layout.py](../../src/aidd_fv/commands/tui_layout.py)

### 結論
`TuiApp` に `_apply_worktree_switch(new_path)` を追加し、3 つの子ウィジェットの cwd を一括差し替える。private 属性アクセスを避けたいなら各 widget に `set_cwd(new_path)` を追加する。

---

## 調査3: git worktree list --porcelain の出力

**実施日時**: 2026-04-27 11:36
**目的**: パース仕様を決める

### 調査方法
- 実行: `git worktree list --porcelain`

### 調査結果
出力例:
```
worktree /Users/makotan/projects/ai/agent-tsumiki
HEAD 7004b9a65fba1338df27cb08d91d139821dcdcc4
branch refs/heads/main
```

フォーマット仕様:
- 各 worktree は空行で区切られたブロック
- 1 行目は必ず `worktree <path>`
- `HEAD <sha>` 行が続く
- 通常は `branch refs/heads/<branch_name>` 行
- detached HEAD の場合は `branch` 行が無く `detached` 行が出る
- 削除されたworktree（locked/prunable）には `locked` などの行が付く

### 結論
`list_worktrees(cwd) -> list[Worktree]` を以下の dataclass で定義する:
```python
@dataclass(frozen=True)
class Worktree:
    path: Path        # absolute
    branch: str       # branch名 or DETACHED_MARKER
    is_detached: bool
    is_main: bool     # rev-parse --git-common-dir と比較で判定
```

---

## 調査4: FileViewPane.dirty フラグと API

**実施日時**: 2026-04-27 11:37
**目的**: 確認ダイアログの起点 / 保存後切替の実装方法

### 調査方法
- Grep `dirty|is_dirty|Saved|reload` in `file_view_pane.py`

### 調査結果
- `dirty: reactive[bool]` を保持
- `DirtyChanged` Message を post
- `Saved` Message を post（保存成功時）
- `save()`, `reload()` メソッドあり
- `clear()` 相当はなし（新設が必要）

### 結論
- `FileViewPane.clear()` を新設し、`current_path = None` 時に view をクリア
- ConfirmDialog で「保存して切替」が選ばれたら `pane.save()` → `_apply_worktree_switch` の順
- 「キャンセル」時は Select の値を旧値に戻す（`Select.value = old_value` で `Changed` が再発火するのを抑制する必要あり、`with select.prevent(Select.Changed):` パターン）

---

## 調査5: Textual Select ウィジェットの API 概要

**実施日時**: 2026-04-27 11:38
**目的**: Select で worktree 一覧を表現可能か確認

### 調査方法
- 既存コードベース内で Textual バージョン確認

### 調査結果
- `Textual.widgets.Select` は `(prompt: str, value)` のタプルリストを options に取る
- `Select.Changed` Message を post し `event.value` で選択値取得
- `prompt` プロパティでヘッダ表示文字列を上書き可能
- 値の更新には `select.value = new_value` または `select.set_options([...])`

### 結論
- options: `[(f"{icon} {branch}", str(path)) for wt in worktrees]`
- value: 現在 worktree のパス文字列
- `Select.Changed` を `GitInfoPanel.on_select_changed` で受けて `WorktreeChanged` Message に変換

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**: 必要な拡張点が既存アーキテクチャ内に閉じる。subprocess / Widget 差し替え / Modal はすべて既存パターンの組み合わせで実装可能

### リスク
1. **dirty + キャンセル時の Select 値ロールバック** — 対策: `with select.prevent(Select.Changed)` で再発火抑制
2. **DirectoryTree.path 差し替え時の内部状態** — 対策: `path = ...; reload()` パターンが Textual で標準的に動作することを実装時に確認、ダメなら `_ExplorerTree` インスタンス自体を `mount` し直す
3. **worktree 切替前後で AIChatPanel の context (root_path) 不整合** — 対策: `_build_diff_context` で `self.root_path` を参照しているので一括更新で解消

### 推奨アプローチ
- フェーズ1: `services/git_info.py` に `Worktree` / `list_worktrees` を実装（純粋関数 + 単体テスト）
- フェーズ2: `GitInfoPanel` に `Select` 統合 + `WorktreeChanged` Message
- フェーズ3: `TuiApp._apply_worktree_switch` + 各 widget の `set_cwd` API
- フェーズ4: `WorktreeSwitchConfirmDialog` ModalScreen 実装 + dirty フロー統合

---

*調査結果は時系列順に記録されています。*
