---
id: "003"
title: "AI コンテキスト構築ヘルパを tui_ai_context.py に純粋関数として抽出"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AI コンテキスト構築ヘルパを tui_ai_context.py に純粋関数として抽出

## Goal

`TuiApp._build_file_context` / `_build_diff_context` を `commands/tui_ai_context.py` の **自由関数** として切り出す。`self` への依存は限定されており、引数で必要な依存（`fio` / `git` / 各 path / 切り詰め行数）を受け取る形に置き換える。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_ai_context.py (NEW)

from __future__ import annotations
from pathlib import Path

from agent_tsumiki.services.ai_agent import FileContext
from agent_tsumiki.services.file_io import (
    BinaryFileError, FileIOService, FileTooLargeError,
)
from agent_tsumiki.services.git_info import GitInfoService

# 🟡 _FILE_EXCERPT_MAX_LINES から rename して公開定数化
FILE_EXCERPT_MAX_LINES: int = 200                                        # 🟡

def build_file_context(                                                  # 🔵
    current_path: Path | None,
    fio: FileIOService,
) -> FileContext | None:
    """current_path のファイルから FileContext を構築。
    FileTooLargeError / BinaryFileError / current_path is None は None を返す."""

def build_diff_context(                                                  # 🔵
    current_path: Path | None,
    root_path: Path,
    git: GitInfoService,
    diff_max_lines: int,
) -> str | None:
    """git diff を取得し diff_max_lines 行で切り詰める。
    例外時は None、空 diff は空文字列 ""."""
```

> 信号機:
> - 🟡 `FILE_EXCERPT_MAX_LINES`: 元 `_FILE_EXCERPT_MAX_LINES` の rename。今は外部利用なしだが、関数化に伴い「定数を引数化するか公開化するか」の選択でモジュール公開を選んだ
> - 🔵 `build_file_context` / `build_diff_context`: `self` 依存をパラメータ化しただけで論理的に同一

## Test Strategy

軽量な unit テストを追加して回帰検出する（既存の e2e テストでも間接的にカバーされるが、純粋関数化したので unit テスト追加が容易になる）。

- [ ] `current_path is None` のとき `build_file_context(...)` が `None` を返す
- [ ] 通常テキストファイルを与えると `FileContext(path=str(path), content_excerpt=...)` が返る
- [ ] `FileTooLargeError` を上げる fake fio を渡すと `None` が返る
- [ ] `BinaryFileError` を上げる fake fio を渡すと `None` が返る
- [ ] `FILE_EXCERPT_MAX_LINES` を超える内容は先頭行に切り詰められる（行数 == 上限）
- [ ] `build_diff_context`: `current_path=None` のとき `git.get_diff(root, root)` が呼ばれる
- [ ] `build_diff_context`: `git.get_diff` が例外を投げると `None` を返す
- [ ] `build_diff_context`: 空 diff は `""`（空文字列）を返す
- [ ] `build_diff_context`: 行数超過時に `diff_max_lines` 行で切り詰められる

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py:62`（`_FILE_EXCERPT_MAX_LINES`）
  - `src/agent_tsumiki/commands/tui_app.py:520-545`（`_build_file_context` / `_build_diff_context`）
- 実装のヒント:
  - 既存メソッド本体をほぼ移植するだけ
  - `self.current_path` → `current_path` 引数、`self._fio` → `fio` 引数、`self._git` → `git` 引数、`self.root_path` → `root_path` 引数、`self.DIFF_EXCERPT_MAX_LINES` → `diff_max_lines` 引数
  - `tui_app.py` 側のメソッドはタスク 004 で薄ラッパに置換する（このタスクでは触らない）
- 注意事項:
  - `FileContext` の初期化は既存通り `path=str(...)` で str 変換すること
  - 例外捕捉範囲は既存と同一: `(FileTooLargeError, BinaryFileError)` / `Exception`（`get_diff` は広く抑える）

## Files

- 新規:
  - `src/agent_tsumiki/commands/tui_ai_context.py`
  - `tests/test_tui_ai_context.py`
- 変更: なし（このタスク時点）
- テスト: `tests/test_tui_ai_context.py`（新規）
