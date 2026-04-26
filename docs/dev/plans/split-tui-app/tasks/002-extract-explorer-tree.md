---
id: "002"
title: "_ExplorerTree と git status 定数を widgets/explorer_tree.py へ抽出"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: _ExplorerTree と git status 定数を widgets/explorer_tree.py へ抽出

## Goal

`tui_app.py` の `_ExplorerTree` クラスと git 状態 → component class マッピング定数を `commands/widgets/explorer_tree.py` に切り出す。さらに、`_ExplorerTree` 内で参照する `get_status_map` / `compute_dirty_dirs` の monkeypatch ターゲットが移動するため、`tests/test_tui_app_tree_git_state.py` の patch 対象を更新する。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/explorer_tree.py (NEW)

from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from rich.style import Style
from rich.text import Text
from textual.widgets import DirectoryTree
from textual.widgets._directory_tree import DirEntry  # 🟡 Textual 内部 API
from textual.widgets._tree import TreeNode

from agent_tsumiki.services.git_info import (                            # 🔵
    StatusCode, compute_dirty_dirs, get_status_map,
)

# 🔵 Intent: tree-git-status-color §5.3 / FR-05 — color は CSS 側に閉じる
_GIT_STATUS_CLASS: dict[StatusCode, str]                                 # 🔵
_GIT_DIR_DIRTY_CLASS: str                                                # 🔵


class _ExplorerTree(DirectoryTree):                                      # 🔵
    """DirectoryTree のサブクラス（dotfile フィルタ + git 色分け）."""
    COMPONENT_CLASSES: ClassVar[set[str]]                                # 🔵

    def __init__(self, path: str, *, show_hidden: bool, id: str | None = None) -> None: ...  # 🔵
    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]: ...  # 🔵
    def refresh_git_status(self) -> None: ...                            # 🔵
    def render_label(self, node: TreeNode[DirEntry], base_style: Style, style: Style) -> Text: ...  # 🔵
```

> 信号機: 全要素 🔵（既存実装の単純移動）

## Test Strategy

新規テストは追加せず、既存テストの patch 対象更新のみ行う。

- [ ] `from agent_tsumiki.commands.widgets.explorer_tree import _ExplorerTree` が import できる
- [ ] `tests/test_tui_app_tree_git_state.py` 内の `monkeypatch.setattr(tui_app_module, "get_status_map", ...)` および `compute_dirty_dirs` の patch 対象を `agent_tsumiki.commands.widgets.explorer_tree` モジュールに変更
- [ ] 上記テストファイル全 5 テストが PASS（タスク 004 完了後）
- [ ] `tests/test_tui_app_tree_git_wiring.py` / `test_tui_tree_git_color.py` / `test_tui_app_tree_render_label.py` / `test_tui_app_tree.py` は **再エクスポート経由で `_ExplorerTree` を import する** ため変更不要 → 引き続き PASS
- [ ] git ステータス色（modified/staged/untracked/deleted/renamed/conflict）でラベルがスタイル付けされる挙動が回帰しない

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py:64-76`（git status 定数）
  - `src/agent_tsumiki/commands/tui_app.py:113-188`（`_ExplorerTree` クラス）
  - `tests/test_tui_app_tree_git_state.py:10-11, 52-53, 69-71, 88-89, 103-105, 118-119, 134-135` （monkeypatch 箇所）
- 実装のヒント:
  - 新ファイルへ既存定義をそのまま移動。冒頭に `from __future__ import annotations` を置く
  - `services.git_info` からの import を **モジュール属性** として参照させる（`get_status_map(cwd)` 形式は `widgets.explorer_tree.get_status_map` 解決になる ＝ monkeypatch 可能）
  - `tui_app.py` 側の旧定義は **このタスクでは削除しない**（タスク 004 で行う）
  - テスト更新は以下:
    ```python
    # before
    from agent_tsumiki.commands import tui_app as tui_app_module
    monkeypatch.setattr(tui_app_module, "get_status_map", mock_get)

    # after
    from agent_tsumiki.commands.widgets import explorer_tree as explorer_tree_module
    monkeypatch.setattr(explorer_tree_module, "get_status_map", mock_get)
    ```
- 注意事項:
  - **重要**: `tui_app.py` 側で `from agent_tsumiki.services.git_info import get_status_map, compute_dirty_dirs` を残してはいけない（タスク 004 で削除）。残すと「どちらのモジュールを patch すべきか」混乱する
  - `_ExplorerTree` は `_` 始まりでも tests から直接 import されているため public 同等の互換維持が必要

## Files

- 新規: `src/agent_tsumiki/commands/widgets/explorer_tree.py`
- 変更: `tests/test_tui_app_tree_git_state.py`（monkeypatch 対象差し替え）
- テスト: なし（新規追加なし）
