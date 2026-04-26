---
id: "001"
title: "_DefaultFileIO / _DefaultGitInfo を独立モジュールに抽出"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: _DefaultFileIO / _DefaultGitInfo を独立モジュールに抽出

## Goal

`tui_app.py` の `_DefaultFileIO`, `_DefaultGitInfo` を `commands/tui_default_services.py` に切り出し、振る舞い同一のまま単一責務化する。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_default_services.py (NEW)

from pathlib import Path

from agent_tsumiki.services import file_io as _file_io
from agent_tsumiki.services import git_info as _git_info
from agent_tsumiki.services.file_io import FileContent
from agent_tsumiki.services.git_info import GitStatus


class _DefaultFileIO:                                                    # 🔵
    """services.file_io のモジュール関数を FileIOService Protocol 互換に包む薄ラッパ."""
    def read_text(self, path: Path) -> FileContent: ...                  # 🔵
    def write_text(self, path: Path, content: str, newline: str) -> None: ...  # 🔵
    def launch_editor(self, path: Path) -> int: ...                      # 🔵


class _DefaultGitInfo:                                                   # 🔵
    """services.git_info のモジュール関数を GitInfoService Protocol 互換に包む薄ラッパ."""
    def is_git_repo(self, cwd: Path) -> bool: ...                        # 🔵
    def get_branch(self, cwd: Path) -> str: ...                          # 🔵
    def get_status_short(self, cwd: Path) -> str: ...                    # 🔵
    def get_diff(self, cwd: Path, path: Path) -> str: ...                # 🔵
    def get_status(self, cwd: Path) -> GitStatus: ...                    # 🔵
```

> 信号機: 全要素 🔵（既存 inner クラスをファイルへ単純移動）

## Test Strategy

このタスク単体で振る舞いは変わらないため、新規テストは追加しない。後続 004 タスクで `TuiApp` から参照させた後、既存テスト群（`test_tui_app_layout.py` / `test_tui_app_e2e.py` 等）が PASS することで十分回帰検出できる。

- [ ] `from agent_tsumiki.commands.tui_default_services import _DefaultFileIO, _DefaultGitInfo` が import できる
- [ ] 各クラスが既存と同じメソッドシグネチャ・型ヒントを持つ
- [ ] `uv run ruff check src/agent_tsumiki/commands/tui_default_services.py` が PASS
- [ ] `uv run pytest` 全件 PASS（タスク 004 完了後に確認）

## Implementation Notes

- 参照すべき既存コード: `src/agent_tsumiki/commands/tui_app.py:79-110`（`_DefaultFileIO` と `_DefaultGitInfo` の定義）
- 実装のヒント:
  - 既存定義をそのままコピーして新ファイルへ貼り付ける
  - import は `_file_io` / `_git_info` に統一（既存通り）
  - **このタスク内では `tui_app.py` 側の旧定義は削除しない**。タスク 004 で一括して削除する（並行作業可能性を担保するため）
- 注意事項:
  - クラス名は `_` 始まりだが、本プロジェクトでは「内部利用だがモジュール跨ぎで使う」場合でも `_` を維持する慣習。互換性のため改名しない
  - `from __future__ import annotations` を新規ファイル冒頭に追加（プロジェクトの既存ファイル慣習）

## Files

- 新規: `src/agent_tsumiki/commands/tui_default_services.py`
- 変更: なし（このタスク時点）
- テスト: なし
