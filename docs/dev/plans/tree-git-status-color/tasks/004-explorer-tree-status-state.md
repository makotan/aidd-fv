---
id: "004"
title: "_ExplorerTree に status 状態と refresh_git_status を追加"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: _ExplorerTree に status 状態と refresh_git_status を追加

## Goal

`_ExplorerTree` に `_status_map` / `_dirty_dirs` の内部状態と、`get_status_map` /
`compute_dirty_dirs` を呼んでそれらを差し替える公開メソッド `refresh_git_status()`
を追加する。`COMPONENT_CLASSES` に 7 個の git 用 class を登録する。
**この時点では `render_label` の override はしない** (タスク 005 で実装)。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_app.py の _ExplorerTree に追加

from typing import ClassVar
from agent_tsumiki.services.git_info import (              # 🔵 タスク 001/002 産物
    StatusCode,
    compute_dirty_dirs,
    get_status_map,
)


class _ExplorerTree(DirectoryTree):

    COMPONENT_CLASSES: ClassVar[set[str]] = (               # 🔵 PRD §5.3
        DirectoryTree.COMPONENT_CLASSES
        | {
            "directory-tree--git-untracked",
            "directory-tree--git-modified",
            "directory-tree--git-staged",
            "directory-tree--git-deleted",
            "directory-tree--git-renamed",
            "directory-tree--git-conflict",
            "directory-tree--git-dir-dirty",
        }
    )

    def __init__(
        self,
        path: str,
        *,
        show_hidden: bool,
        id: str | None = None,
    ) -> None:
        super().__init__(path, id=id)
        self._show_hidden = show_hidden
        self._status_map: dict[Path, StatusCode] = {}      # 🔵 PRD §5.2
        self._dirty_dirs: set[Path] = set()                # 🔵 PRD §5.2

    def refresh_git_status(self) -> None:                  # 🔵 PRD FR-03
        """get_status_map / compute_dirty_dirs を再実行し、内部状態を差し替えて
        `self.refresh()` で再描画する。例外 (FileNotFoundError 等) は
        get_status_map 内で吸収済みなのでここでは try/except 不要。"""
```

> 信号機: 全要素 🔵 (PRD §5.2 / §5.3 で明示)

## Test Strategy

`tests/test_tui_app_tree.py` (既存) または `tests/test_tui_app_tree_git_state.py`
(新規) に以下を追加。pilot 不要な単体テストとして可能。

- [ ] `_ExplorerTree.COMPONENT_CLASSES` に 7 個の git 用 class が含まれている
      (`assert "directory-tree--git-modified" in tree.COMPONENT_CLASSES`)
- [ ] インスタンス生成直後は `_status_map == {}` / `_dirty_dirs == set()`
- [ ] `refresh_git_status()` を呼ぶと `services.git_info.get_status_map` が
      `tree.path` (= cwd) で 1 回呼ばれる (`monkeypatch` でモック差替)
- [ ] `get_status_map` が返した辞書が `_status_map` に反映される
- [ ] `compute_dirty_dirs` が `_status_map` と `root=tree.path` で 1 回呼ばれ、
      返り値が `_dirty_dirs` に反映される
- [ ] `refresh_git_status()` 後に `self.refresh()` (= ウィジェット再描画) が
      呼ばれる (`unittest.mock.patch.object(tree, "refresh")` で確認)
- [ ] 非 git ディレクトリ (`get_status_map` が空辞書) でも例外が出ず、
      `_status_map == {}` / `_dirty_dirs == set()` のままになる

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py:88-106` `_ExplorerTree` 既存定義
  - `tests/test_tui_app_tree.py` の既存 fixture / pilot 起動パターン
- 実装のヒント:
  - `refresh_git_status()` 内でパス計算: `cwd = Path(self.path).resolve()`
    (DirectoryTree の `self.path` は文字列または Path)。`get_status_map(cwd)` と
    `compute_dirty_dirs(map, root=cwd)` を順に呼ぶ。
  - `self.refresh()` は Textual ウィジェットの再描画メソッド。引数なしで OK。
  - **既存の `filter_paths` override は完全に維持する** (NFR-03)。
- 注意事項:
  - import は既存の git_info imports (もしあれば) と同じブロックに追加し、
    Ruff `I` ルール (isort) に準拠させる。
  - `StatusCode` 型は型ヒントだけでなく実行時にも参照する (`dict[Path, StatusCode]`)
    ため、`from typing import` の通常 import で読み込む。
  - **render_label の override は本タスクに含めない**。状態の保持と更新まで。

## Files

- 新規: -
- 変更:
  - `src/agent_tsumiki/commands/tui_app.py` (`_ExplorerTree` クラス)
- テスト:
  - `tests/test_tui_app_tree_git_state.py` (新規) または既存 `test_tui_app_tree.py`
    に追記
