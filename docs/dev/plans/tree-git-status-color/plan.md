---
plan_name: tree-git-status-color
mode: lightweight
source_prd: .dcs/20260426143956_tree_git_status_color/prd.md
created: 2026-04-26
---

# Plan: tree-git-status-color

DirectoryTree (`_ExplorerTree`) の各ファイル / ディレクトリラベルを git の作業状態
(untracked / modified / staged / deleted / renamed / conflict / dir-dirty) に応じて
色付けする。色は `tui_app.tcss` の component class として宣言し、ハードコードしない。

## Requirements Summary

ソース PRD: [.dcs/20260426143956_tree_git_status_color/prd.md](../../../../.dcs/20260426143956_tree_git_status_color/prd.md)

### スコープ (MVP)
- **FR-01** ファイルへの git ステータス色付け (6 種: untracked/modified/staged/deleted/renamed/conflict)
- **FR-02** ディレクトリへの集約色付け (配下に変更を含むディレクトリは modified 同色)
- **FR-03** Ctrl+G / FileViewPane.Saved / on_mount の既存リフレッシュ経路への乗り入れ
- **FR-04** カラーテーマを `tui_app.tcss` に component class として定義
- **FR-05** ステータス優先順位: `conflict > deleted > renamed > untracked > staged > modified`

### 非スコープ (フェーズ2以降)
- ignored ファイルの淡色表示
- submodule 配下の色付け
- 凡例パネル
- Windows 公式サポート
- 1 万ファイル超の段階的レンダリング

### 主要非機能要件
- **NFR-01 性能**: 1 万ファイル規模で `refresh_git_status()` 全体を 1 秒以内
- **NFR-03 既存挙動の維持**: 色付け以外の挙動 (filter_paths / FileSelected 等) は完全に現行同一
- **NFR-04 セキュリティ**: `subprocess.run([...], shell=False)` を維持

## Design Overview

### レイヤー分離

```
[Domain]   services/git_info.py
              ├── StatusCode (Literal)
              ├── get_status_map(cwd) -> dict[Path, StatusCode]
              └── compute_dirty_dirs(status_map, *, root) -> set[Path]

[UI]       commands/tui_app.py::_ExplorerTree
              ├── _status_map: dict[Path, StatusCode]
              ├── _dirty_dirs: set[Path]
              ├── refresh_git_status() -> None      (公開)
              └── render_label(node, base_style, style) -> Text   (override)

[UI Wiring] commands/tui_app.py::TuiApp
              ├── on_mount               → tree.refresh_git_status() を初回呼出
              ├── action_refresh_git     → 既存処理 + tree.refresh_git_status()
              └── on_file_view_pane_saved → 既存処理 + tree.refresh_git_status()

[Style]    commands/tui_app.tcss
              └── 7 個の component class 色定義のみ
```

### データフロー

```
[Ctrl+G / FileViewPane.Saved / on_mount]
    │
    ▼
TuiApp.{action_refresh_git, on_file_view_pane_saved, on_mount}
    ├─▶ GitInfoPanel.refresh_status        (既存)
    └─▶ _ExplorerTree.refresh_git_status()
            │
            ├─▶ services.git_info.get_status_map(cwd)
            │       → dict[Path, StatusCode]   (絶対パスに正規化)
            │
            ├─▶ services.git_info.compute_dirty_dirs(map, root=cwd)
            │       → set[Path]
            │
            ├─▶ self._status_map / self._dirty_dirs を更新
            │
            └─▶ self.refresh()
                    │
                    ▼
                render_label(node, ...) で
                _status_map / _dirty_dirs を引いて
                Rich Text に component class を適用
```

### インターフェース契約 (信号機付与)

#### services/git_info.py に追加

```python
StatusCode = Literal[                                     # 🔵 PRD §5.2 で明示
    "untracked", "modified", "staged",
    "deleted", "renamed", "conflict",
]

def get_status_map(cwd: Path) -> dict[Path, StatusCode]:  # 🔵 PRD §5.3 シグネチャ準拠
    """git status --porcelain=v1 -z をパースし、絶対パス→StatusCode を返す。

    - 非 git / git バイナリ不在 → 空辞書 (例外を投げない)。  # 🔵 PRD §5.3 注釈
    - rename `R\\0orig\\0new` は new 側のみエントリ化。      # 🔵 PRD FR-05 / §5.3
    - XY → StatusCode は FR-05 優先順位で 1 つに丸める。    # 🔵 PRD §5.2 表
    """

def compute_dirty_dirs(                                   # 🔵 PRD §5.3 シグネチャ準拠
    status_map: dict[Path, StatusCode],
    *,
    root: Path,
) -> set[Path]:
    """status_map のパスについて、root を上限とする全祖先ディレクトリ集合を返す。
    root 自身は集合に含めない。"""                          # 🔵 PRD §5.3
```

#### commands/tui_app.py::_ExplorerTree

```python
COMPONENT_CLASSES: ClassVar[set[str]] = DirectoryTree.COMPONENT_CLASSES | {  # 🔵 PRD §5.3
    "directory-tree--git-untracked",
    "directory-tree--git-modified",
    "directory-tree--git-staged",
    "directory-tree--git-deleted",
    "directory-tree--git-renamed",
    "directory-tree--git-conflict",
    "directory-tree--git-dir-dirty",
}

self._status_map: dict[Path, StatusCode] = {}    # 🔵 PRD §5.2
self._dirty_dirs: set[Path] = set()              # 🔵 PRD §5.2

def refresh_git_status(self) -> None: ...                            # 🔵 PRD FR-03
def render_label(                                                    # 🔵 PRD FR-01/02
    self,
    node: TreeNode[DirEntry],
    base_style: Style,
    style: Style,
) -> Text: ...
```

#### commands/tui_app.py::TuiApp の差分

```python
# on_mount() の末尾に追記
self.query_one(_ExplorerTree).refresh_git_status()                   # 🔵 PRD §5.3

# action_refresh_git() の末尾に追記
self.query_one(_ExplorerTree).refresh_git_status()                   # 🔵 PRD FR-03

# on_file_view_pane_saved() の末尾に追記
self.query_one(_ExplorerTree).refresh_git_status()                   # 🔵 PRD FR-03
```

#### commands/tui_app.tcss に追記

```tcss
_ExplorerTree > .directory-tree--git-untracked { color: #A6E3A1; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-modified  { color: #F9E2AF; }
_ExplorerTree > .directory-tree--git-staged    { color: #89B4FA; }
_ExplorerTree > .directory-tree--git-deleted   { color: #F38BA8; }
_ExplorerTree > .directory-tree--git-renamed   { color: #CBA6F7; }
_ExplorerTree > .directory-tree--git-conflict  { color: #EBA0AC; text-style: bold; }
_ExplorerTree > .directory-tree--git-dir-dirty { color: #F9E2AF; }
```

### XY → StatusCode マッピング (FR-05 優先順位)

| porcelain XY                              | StatusCode  |
|------------------------------------------ |-------------|
| `??`                                      | untracked   |
| `UU` / `AA` / `DD` / `AU` / `UA` / `DU` / `UD` | conflict (最優先) |
| ` D` / `D `                               | deleted     |
| `R ` / `RM` / `RD`                        | renamed     |
| `A ` / `AM`                               | staged      |
| `M ` / `MM`                               | staged      |
| ` M`                                      | modified    |
| `!!` / その他                              | (無視)       |

優先順位 (高 → 低): `conflict > deleted > renamed > untracked > staged > modified`

## Task Dependency Graph

```
001 (StatusCode + get_status_map)  ─┐
                                    ├─▶ 004 (_ExplorerTree state + refresh) ─▶ 005 (render_label) ─▶ 006 (TuiApp wiring) ─▶ 007 (pilot 統合テスト)
002 (compute_dirty_dirs)           ─┘
003 (tcss component classes)                                                 ┘
```

タスク数: 7 (PRD T1-T7 と 1:1 対応)

| ID  | タイトル                                                | priority | complexity | depends    |
|-----|--------------------------------------------------------|----------|-----------|-------------|
| 001 | services/git_info.py に StatusCode と get_status_map 追加  | 1        | medium    | -           |
| 002 | services/git_info.py に compute_dirty_dirs 追加          | 1        | low       | -           |
| 003 | tui_app.tcss に component class 色定義 7 個を追加          | 2        | low       | -           |
| 004 | _ExplorerTree に status 状態と refresh_git_status を追加   | 2        | medium    | 001, 002    |
| 005 | _ExplorerTree.render_label を override して色適用         | 2        | medium    | 003, 004    |
| 006 | TuiApp の 3 つのフックから tree.refresh_git_status を呼ぶ  | 3        | low       | 004         |
| 007 | pilot による統合テスト (色付け + Ctrl+G リフレッシュ)        | 3        | medium    | 005, 006    |

## Cross-Plan Dependencies

- 親計画 [`ai-tui-explorer`](../ai-tui-explorer/plan.md) の `_ExplorerTree` 実装を拡張する形。
  既存タスク `007-directory-tree-integration` の挙動 (filter_paths / FileSelected) は
  完全に保持する (NFR-03)。
- `pane-size-config` Plan が触る `on_mount` と同居する (config 読込後に
  `refresh_git_status()` を呼ぶ位置に追記)。
