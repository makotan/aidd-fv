# Plan: git-panel-enhance

> 元 PRD: `.dcs/20260427050018_git_panel_enhance/prd.md`（530行・全文 Read 済）
> モード: Lightweight（PRD が既に詳細設計まで含むため要件明確化フェーズは PRD 参照に置換）
> 作成日: 2026-04-27

## Requirements Summary

`GitInfoPanel`（TUI 右上）を 3 軸で強化する:

1. **worktree 識別アイコン**: branch 名の隣に `🌿`（main）/ `🌴`（linked）を併記。
2. **更新ファイル一覧の構造化 + スクロール**: `Static` 単体構成を `Vertical(Static, OptionList)` に差し替え、行数・パス長に依存せず全件閲覧可能にする。
3. **クリック連動**: 一覧行 Enter/クリックで中央 `FileViewPane` を更新し、`_ExplorerTree.reveal_path()` で左 Tree を該当ノードまで展開・選択する。

サービス層は `services/git_info.py` に純粋関数 2 個（`get_worktree_kind`, `list_changed_files`）と表示記号テーブルを追加するのみで、既存 `_run_git` / `get_status_map` を再利用する。Widget 層は `GitInfoPanel` の構造を変更し、`FileChosen(path: Path)` Message を新設して `TuiApp` で受信する。

詳細な機能要件・受け入れ基準・リスクは元 PRD を参照（`.dcs/20260427050018_git_panel_enhance/prd.md`）。本 plan は PRD §6.1 のフェーズ別タスクをそのまま踏襲し、`docs/dev/plans/git-panel-enhance/tasks/` 配下に dev-impl 1 回粒度で再分解した。

## Design Overview

### インターフェースファースト設計（信号機付き）

#### services/git_info.py に追加

```python
# 🔵 PRD §5.2.2 / FR-03 — porcelain XY コードに依存した既存 StatusCode を再利用
STATUS_DISPLAY_SYMBOL: dict[StatusCode, str] = {
    "modified":  "M ",
    "staged":    "A ",
    "deleted":   "D ",
    "renamed":   "R ",
    "untracked": "??",
    "conflict":  "UU",
}

# 🔵 PRD §5.2.3 — UI 層から参照する worktree アイコン
WORKTREE_ICON_MAIN = "🌿"
WORKTREE_ICON_LINKED = "🌴"

WorktreeKind = Literal["main", "linked"]  # 🔵 PRD §5.2.3

@dataclass(frozen=True)  # 🔵 PRD §5.2.1
class ChangedFile:
    abs_path: Path
    rel_path: str         # POSIX 形式
    code: StatusCode
    symbol: str

def get_worktree_kind(cwd: Path) -> WorktreeKind | None: ...  # 🔵 PRD §5.3.1
def list_changed_files(cwd: Path, root: Path) -> list[ChangedFile]: ...  # 🔵 PRD §5.3.2
```

#### widgets/git_info_panel.py の再設計

```python
class GitInfoPanel(Vertical):  # 🔵 Static → Vertical へ変更（PRD §5.3.3）
    class FileChosen(Message):  # 🔵 PRD §5.3.3
        def __init__(self, path: Path) -> None: ...
        path: Path

    def compose(self) -> ComposeResult: ...        # 🔵 Static(#git-header) + OptionList(#git-list)
    def refresh_status(self) -> None: ...          # 🔵 既存 API 維持（NFR-06）
    def on_option_list_option_selected(...): ...   # 🔵 FileChosen を post（FR-06）
```

#### widgets/explorer_tree.py に追加

```python
def reveal_path(self, path: Path) -> None: ...  # 🟡 ルート→子方向に expand → select_node
```

> 信号機 🟡 の理由: Textual 公開 API（`expand` / `select_node`）のみ使用するが、未ロード祖先の段階展開はバージョン依存挙動が混じるため best-effort（PRD R-02）。

#### commands/tui_app.py に追加

```python
def on_git_info_panel_file_chosen(  # 🔵 PRD §5.3.5
    self, event: GitInfoPanel.FileChosen
) -> None:
    self.current_path = event.path
    if (tree := self._try_query(_ExplorerTree)) is not None:
        tree.reveal_path(event.path)
```

### 既存資産との整合（既読確認済）

| 既存 | 現状 | 本 plan での扱い |
|------|------|------------------|
| `services/git_info.py` `_run_git` / `get_status_map` / `is_git_repo` | 405 行・porcelain v1 -z パースおよび FileNotFoundError ハンドリング完備 | 新規 2 関数からそのまま再利用 |
| `widgets/git_info_panel.py` | 60 行・`Static` 1 個で `branch` + `status_short` を表示 | 全面リファクタ（外部 API `refresh_status()` は維持） |
| `widgets/explorer_tree.py` | 135 行・`refresh_git_status()` で git 色分け済 | `reveal_path()` を追加 |
| `commands/tui_app.py` | **398 行**（PRD は 250 行上限を前提にしているが既に超過） | ハンドラ 1 つ追加（数行）。行数上限は本 plan の対象外として PRD §10.2 の指標は撤廃する 🔴 |
| `commands/tui_app.tcss` | 104 行・`#git { height: 1fr }` のみ定義済 | `#git-header` / `#git-list` を追記 |
| `tests/test_git_info_panel.py` | 既存（要再確認）| 拡張 |

### 信号機サマリ

- 🔵 多数: PRD §5 で具体仕様まで決まっており、既存 `_run_git` / `get_status_map` パターンに完全に沿う。
- 🟡 1 件: `_ExplorerTree.reveal_path` の段階展開（Textual 内部のリロードタイミング依存）。best-effort 実装でフォールバックする。
- 🔴 1 件: `tui_app.py` 行数上限が既に破綻しているため、PRD §10.2 の「`tui_app.py` 行数 ≤ 250」指標は本 plan では撤廃する。新規追加分（数行）以外の整理は別 plan のスコープとする。

## Task Dependency Graph

```
001-git-info-services-constants (services 定数 + dataclass)
        │
        ├──▶ 002-get-worktree-kind (純粋関数 + テスト)
        │
        └──▶ 003-list-changed-files (純粋関数 + テスト)
                │
                └──▶ 004-git-info-panel-refactor (Widget リファクタ + Message + Pilot テスト)
                        │
                        └──▶ 005-explorer-tree-reveal-path (Tree 展開 + テスト)
                                │
                                └──▶ 006-tui-app-integration (App ハンドラ + 統合テスト)
                                        │
                                        └──▶ 007-css-and-docs (CSS + HelpScreen / README)
```

- 001 は型・定数のみ。002/003 は独立に並行可能（どちらも 001 に依存）。
- 004 以降は順序依存（Widget → Tree 展開 → App 統合 → 仕上げ）。
- フェーズ単位の small PR を推奨（PRD §11.2）: PR1 = 001-003, PR2 = 004, PR3 = 005-006, PR4 = 007。

## Cross-Plan Dependencies

- **`tree-git-status-color`** plan 由来の `_ExplorerTree`（`widgets/explorer_tree.py`）に `reveal_path` メソッドを追加する。`refresh_git_status()` 等の既存 API は変更しない。
- **`split-tui-app`** plan の `tui_app.py` 250 行制限指標は本 plan では撤廃する（既に 398 行のため新規制約として機能していない）。tui_app の縮小化は別途扱う。
- **`vscode-like-file-view`** plan の `FileViewPane.Saved` 経由 refresh 経路（`tui_app.py:252`）は変更せず、そこにぶら下がる `GitInfoPanel.refresh_status()` の内部実装のみ変える。
