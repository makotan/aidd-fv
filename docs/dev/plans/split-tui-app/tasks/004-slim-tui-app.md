---
id: "004"
title: "tui_app.py から旧定義を削除して新モジュールへ委譲"
status: done
priority: 2
dependencies: ["001", "002", "003"]
estimated_complexity: medium
---

# Task: tui_app.py から旧定義を削除して新モジュールへ委譲

## Goal

`tui_app.py` に残る `_DefaultFileIO` / `_DefaultGitInfo` / `_ExplorerTree` / git status 定数 / `_FILE_EXCERPT_MAX_LINES` / `_build_file_context` / `_build_diff_context` の定義を削除し、新モジュール (`tui_default_services` / `widgets/explorer_tree` / `tui_ai_context`) からの import に置き換える。`_ExplorerTree` は **互換 re-export** することで既存テストの import パスを温存する。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_app.py (MOD, after slim)

from __future__ import annotations
from pathlib import Path
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.timer import Timer
from textual.widgets import DirectoryTree, Footer, Header

# 切り出し先からの import
from agent_tsumiki.commands.tui_ai_context import (                      # 🔵
    build_diff_context, build_file_context,
)
from agent_tsumiki.commands.tui_default_services import (                # 🔵
    _DefaultFileIO, _DefaultGitInfo,
)
from agent_tsumiki.commands.widgets.ai_chat_panel import AIChatPanel
from agent_tsumiki.commands.widgets.ai_command_palette import (
    AICommandPalette, Preset,
)
from agent_tsumiki.commands.widgets.explorer_tree import (               # 🔵
    _ExplorerTree as _ExplorerTree,                                      # 🔵 互換 re-export
)
from agent_tsumiki.commands.widgets.file_view_pane import FileViewPane
from agent_tsumiki.commands.widgets.git_info_panel import GitInfoPanel
from agent_tsumiki.commands.widgets.splitter import Splitter
from agent_tsumiki.services.ai_agent import AIAgent, FileContext
from agent_tsumiki.services.config import (                              # 🔵 既存通り (monkeypatch互換)
    CURRENT_VERSION, MIN_RIGHT_WIDTH, MIN_TREE_WIDTH, MIN_VIEW_WIDTH,
    AppConfig, clamp_widths, compute_initial_widths, load_config, save_config,
)
from agent_tsumiki.services.file_io import (
    EditorLaunchError, FileIOService,
)
from agent_tsumiki.services.git_info import GitInfoService

# top-level に残す関数 import は **save_config と config 系のみ**。
# 旧来の get_status_map, compute_dirty_dirs, StatusCode, BinaryFileError,
# FileTooLargeError は不要 → 削除する。

class TuiApp(App[None]):
    # 既存通り（変更なし）。ただし以下メソッドは委譲に書き換え:
    def _build_file_context(self) -> FileContext | None:                 # 🔵 委譲ラッパ
        return build_file_context(self.current_path, self._fio)

    def _build_diff_context(self) -> str | None:                         # 🔵 委譲ラッパ
        return build_diff_context(
            self.current_path, self.root_path, self._git, self.DIFF_EXCERPT_MAX_LINES,
        )
```

> 信号機: 全 🔵（既存挙動に対する単純委譲・import 整理）

## Test Strategy

- [ ] `from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree` が引き続き成功する
- [ ] `tests/test_tui_app_layout.py` 全テスト PASS（lifecycle スモーク）
- [ ] `tests/test_tui_app_e2e.py` 全テスト PASS
- [ ] `tests/test_tui_app_pane_size.py` の `patch("agent_tsumiki.commands.tui_app.save_config")` が引き続き機能する（save_config は top-level import を維持）
- [ ] `tests/test_tui_app_tree_git_state.py` 全テスト PASS（タスク 002 で patch 対象更新済み）
- [ ] `tests/test_tui_app_tree_git_wiring.py` / `test_tui_app_tree.py` / `test_tui_tree_git_color.py` / `test_tui_app_tree_render_label.py` PASS（再エクスポート経由）
- [ ] `tests/test_ai_command_palette.py` の AI palette フロー PASS（`_build_*_context` 委譲先で同一挙動）
- [ ] `tests/test_tui_app_editor.py` PASS
- [ ] `tui_app.py` の行数が 250 行以下になる
- [ ] エッジケース: 削除したメソッドを参照する dead code が他に無いことを確認（grep で `_DefaultFileIO` / `_DefaultGitInfo` / `_GIT_STATUS_CLASS` / `_GIT_DIR_DIRTY_CLASS` / `_FILE_EXCERPT_MAX_LINES` の参照が `tui_app.py` には残っていない）

## Implementation Notes

- 参照すべき既存コード: `src/agent_tsumiki/commands/tui_app.py` 全体
- 実装のヒント:
  1. `tui_app.py` から削除するブロックは以下:
     - 行 21-22: `from textual.widgets._directory_tree import DirEntry`, `from textual.widgets._tree import TreeNode` (→ explorer_tree.py に移動済み)
     - 行 13-14: `from rich.style import Style`, `from rich.text import Text` (→ explorer_tree.py に移動済み)
     - 行 53-59: `from ... git_info import StatusCode, compute_dirty_dirs, get_status_map`（→ explorer_tree.py 経由に。ただし `GitInfoService` は引き続き必要）
     - 行 46-52: `from ... file_io` のうち `BinaryFileError` / `FileTooLargeError` / `FileContent` は不要に（→ tui_ai_context / tui_default_services 経由で吸収）
     - 行 62-110: 定数 + `_DefaultFileIO` + `_DefaultGitInfo`
     - 行 113-188: `_ExplorerTree` 全体
     - 行 519-545 内の `_build_file_context` / `_build_diff_context` 本体 → ヘルパ呼び出しに差し替え
     - 行 9: `from collections.abc import Iterable` も不要なら削除（`compose` 内で使っていない）
     - `from typing import ClassVar` も不要なら削除
  2. `from agent_tsumiki.commands.widgets.explorer_tree import _ExplorerTree as _ExplorerTree` を **明示的に** as 名で書き、Ruff が「未使用 import」と判定しないようにする
  3. `compose` 内の `yield _ExplorerTree(...)` は変更不要
- 注意事項:
  - `save_config` / `load_config` / `compute_initial_widths` / `clamp_widths` / `AppConfig` / `CURRENT_VERSION` / `MIN_*` は **必ず top-level import を維持**。テストが `patch("agent_tsumiki.commands.tui_app.save_config")` で patch しているため
  - import 順序は ruff `I` ルールに従う（標準 → サードパーティ → 自プロジェクト）
  - 削除後 `uv run ruff format src/agent_tsumiki/commands/tui_app.py` を実行してフォーマット整形
  - **削除対象の重複定義が新ファイルに完全コピー済みであることをタスク開始前に確認**（依存タスク 001-003 が done である前提）

## Files

- 変更: `src/agent_tsumiki/commands/tui_app.py`
- 新規: なし
- テスト: なし（既存テストが回帰検出を担う）
