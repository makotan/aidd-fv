---
id: "003"
title: "services/file_io を実装"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: services/file_io を実装

## Goal

UTF-8 固定・改行保持・2MB サイズ制限付きのファイル読み書き API と、`$EDITOR` を argv で安全起動するヘルパを `services/file_io.py` に実装する。

## Interfaces

```python
# src/agent_tsumiki/services/file_io.py
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


MAX_FILE_SIZE_BYTES: int = 2 * 1024 * 1024   # 🔵 FR-406
DEFAULT_EDITOR: str = "vi"                   # 🔵 FR-105


class FileIOError(Exception):                # 🔵
    """Base for file_io errors."""


class FileTooLargeError(FileIOError):        # 🔵 FR-406
    def __init__(self, path: Path, size: int) -> None:
        super().__init__(f"{path} is {size} bytes (> {MAX_FILE_SIZE_BYTES})")
        self.path = path
        self.size = size


class BinaryFileError(FileIOError):          # 🔵 FR-009 / 文字コード方針
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} is binary or non-UTF-8")
        self.path = path


class EditorLaunchError(FileIOError):        # 🔵 FR-105 / NFR-203
    def __init__(self, editor: str, returncode: int) -> None:
        super().__init__(f"editor {editor!r} exited with {returncode}")
        self.editor = editor
        self.returncode = returncode


@dataclass(frozen=True)
class FileContent:                           # 🔵
    path: Path
    content: str
    newline: str          # "\n" / "\r\n" / "\r" / "" (mixed/none)
    size: int
    language_hint: str | None  # 拡張子マップ由来


class FileIOService(Protocol):               # 🔵
    def read_text(self, path: Path) -> FileContent: ...
    def write_text(self, path: Path, content: str, newline: str) -> None: ...
    def launch_editor(self, path: Path) -> int: ...


def read_text(path: Path) -> FileContent: ...                          # 🔵
def write_text(path: Path, content: str, newline: str = "\n") -> None: ...   # 🔵
def launch_editor(path: Path, editor: str | None = None) -> int: ...   # 🔵
def detect_language_hint(path: Path) -> str | None: ...                # 🟡 拡張子マップ
```

実装方針:
- `read_text`: `os.path.getsize` で先行サイズチェック → 2MB 超は `FileTooLargeError`。`open(path, "rb")` で読み、`bytes.decode("utf-8")` で失敗したら `BinaryFileError`。改行は最初に出現したシーケンス（`\r\n`/`\n`/`\r`）を保存（混在は `""`）。
- `write_text`: `open(path, "w", encoding="utf-8", newline=newline)` で書く。`newline=""` のときは引数の `content` 中の改行をそのまま出力。
- `launch_editor`: `editor or os.environ.get("EDITOR") or DEFAULT_EDITOR`。`subprocess.run([editor, str(path)], check=False, shell=False)` を呼び、returncode != 0 で `EditorLaunchError`。
- `detect_language_hint`: `{".py": "python", ".ts": "typescript", ...}` のマップで最低限カバー。

## Test Strategy

- [ ] LF / CRLF それぞれで書かれたファイルを `read_text` し、`FileContent.newline` で判別できる
- [ ] CRLF ファイルを `read_text` → 同 newline で `write_text` → ラウンドトリップ後もバイト一致
- [ ] サイズ `MAX_FILE_SIZE_BYTES + 1` のファイルで `FileTooLargeError`
- [ ] サイズ `MAX_FILE_SIZE_BYTES` ちょうどは成功（境界値、🟡）
- [ ] Shift_JIS バイト列のファイルで `BinaryFileError`
- [ ] バイナリ（PNG マジックバイト等）で `BinaryFileError`
- [ ] `launch_editor` が `subprocess.run([editor, str(path)], check=False, shell=False)` を呼ぶ（mock で argv とフラグ検証）
- [ ] `EDITOR='echo HACK; touch /tmp/x'` を設定しても **その文字列全体が argv 単一要素** として扱われる（インジェクション不可）
- [ ] `EDITOR` 未設定で `vi` が argv[0] になる
- [ ] エディタの非ゼロ終了で `EditorLaunchError`
- [ ] `detect_language_hint(Path("a.py"))` が `"python"` を返す（基本セット）

## Implementation Notes

- セキュリティ: `subprocess.run` は **必ず argv リスト**で呼ぶ。`shell=True` 禁止（FR-403, NFR-103, AC-022）。
- 改行検出は `read_bytes` の先頭から正規表現または `splitlines(keepends=True)` の最初の要素で。
- `language_hint` の拡張子マップは MVP では py/ts/js/tsx/jsx/md/rs/go/rb/json/yaml/yml/toml/sh/sql/html/css 程度で十分（🟡）。
- 既存パターン: services 層は新規。テストは fixture で `tmp_path` を使い、`monkeypatch.setenv("EDITOR", "...")` でエディタ切替を再現。

## Files

- 新規: `src/agent_tsumiki/services/file_io.py`
- 新規: `tests/test_file_io_service.py`

## 関連要件

- FR-009, FR-010, FR-105, FR-403, FR-406
- NFR-103, NFR-203, NFR-303
- AC-010, AC-011, AC-022, AC-025
