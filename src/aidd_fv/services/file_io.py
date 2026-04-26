"""File IO service: UTF-8 fixed, newline-preserving, size-limited.

🔵 タスク003 (003-services-file-io.md) のインターフェース仕様に完全準拠。
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

# 🔵 FR-406: 2MB を超えるファイルは読み込み拒否
MAX_FILE_SIZE_BYTES: int = 2 * 1024 * 1024
# 🔵 FR-105: $EDITOR が未設定のときのフォールバック
DEFAULT_EDITOR: str = "vi"


class FileIOError(Exception):
    """Base exception for file_io errors."""


class FileTooLargeError(FileIOError):
    """🔵 FR-406: ファイルサイズが MAX_FILE_SIZE_BYTES を超えた場合。"""

    def __init__(self, path: Path, size: int) -> None:
        super().__init__(f"{path} is {size} bytes (> {MAX_FILE_SIZE_BYTES})")
        self.path = path
        self.size = size


class BinaryFileError(FileIOError):
    """🔵 FR-009: UTF-8 デコードに失敗した(=バイナリ等)ファイル。"""

    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} is binary or non-UTF-8")
        self.path = path


class EditorLaunchError(FileIOError):
    """🔵 FR-105 / NFR-203: エディタプロセスが非ゼロ終了した場合。"""

    def __init__(self, editor: str, returncode: int) -> None:
        super().__init__(f"editor {editor!r} exited with {returncode}")
        self.editor = editor
        self.returncode = returncode


@dataclass(frozen=True)
class FileContent:
    """🔵 ファイル読込結果のイミュータブルな値オブジェクト。"""

    path: Path
    content: str
    newline: str  # "\n" / "\r\n" / "\r" / "" (mixed/none)
    size: int
    language_hint: str | None


class FileIOService(Protocol):
    """🔵 DI 用の Protocol。テスト時のモック差し替えに使う。"""

    def read_text(self, path: Path) -> FileContent: ...
    def write_text(self, path: Path, content: str, newline: str) -> None: ...
    def launch_editor(self, path: Path) -> int: ...


# 🔵 拡張子マップ: textual の TextArea.language と整合 (PRD §3.1 / FR-3)
_LANGUAGE_HINT_MAP: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".cjs": "javascript",
    ".mjs": "javascript",
    ".md": "markdown",
    ".rs": "rust",
    ".go": "go",
    ".rb": "ruby",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".sh": "bash",
    ".bash": "bash",
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
}


def detect_language_hint(path: Path) -> str | None:
    """🟡 拡張子から言語ヒントを返す。未知の拡張子は None。"""
    return _LANGUAGE_HINT_MAP.get(path.suffix.lower())


def _detect_newline(data: bytes) -> str:
    """🔵 最初に出現した改行シーケンスを返す。混在/無しは ""。

    検出順:
      1. 先頭から走査し、最初に見つかった \r\n / \n / \r を「主要改行」とする
      2. 全行が同じシーケンスでなければ "" (mixed)
      3. 改行が一切無ければ ""
    """
    # 最初の改行候補を見つける
    first_idx_lf = data.find(b"\n")
    first_idx_cr = data.find(b"\r")

    if first_idx_lf == -1 and first_idx_cr == -1:
        return ""

    # 最初に出現するシーケンスを判定
    if first_idx_cr == -1:
        primary = "\n"
    elif first_idx_lf == -1:
        primary = "\r"
    else:
        # 両方ある場合: 先に出る方
        if first_idx_cr < first_idx_lf:
            # \r\n か単独 \r か
            next_byte = data[first_idx_cr + 1 : first_idx_cr + 2]
            primary = "\r\n" if next_byte == b"\n" else "\r"
        else:
            primary = "\n"

    # 混在チェック: 他のシーケンスが含まれていれば "" を返す
    # \r\n を一旦マスクしてから単独 \r / \n の有無を確認
    masked = data.replace(b"\r\n", b"")
    has_lone_lf = b"\n" in masked
    has_lone_cr = b"\r" in masked
    has_crlf = b"\r\n" in data

    kinds = sum([has_crlf, has_lone_lf, has_lone_cr])
    if kinds > 1:
        return ""

    return primary


def read_text(path: Path) -> FileContent:
    """🔵 UTF-8 でファイルを読み、FileContent を返す。

    - サイズが MAX_FILE_SIZE_BYTES を超えると FileTooLargeError
    - UTF-8 デコード失敗で BinaryFileError
    - 改行は最初に出現したシーケンスを保存。混在 / 無しは ""
    """
    size = os.path.getsize(path)
    if size > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError(path, size)

    with open(path, "rb") as f:
        data = f.read()

    try:
        raw = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BinaryFileError(path) from exc

    newline = _detect_newline(data)
    # 🔵 newline ラウンドトリップ仕様:
    #   write_text(open(..., newline=newline)) は content 中の "\n" を newline に
    #   変換して書き戻す。よって read_text 側では改行を "\n" に正規化する。
    #   ただし mixed/none ("") の場合は open(..., newline="") が無変換なので、
    #   生バイト由来のシーケンスをそのまま保持しておく必要がある。
    if newline in ("\n", "\r\n", "\r"):
        content = raw.replace("\r\n", "\n").replace("\r", "\n")
    else:
        content = raw

    return FileContent(
        path=path,
        content=content,
        newline=newline,
        size=size,
        language_hint=detect_language_hint(path),
    )


def write_text(path: Path, content: str, newline: str = "\n") -> None:
    """🔵 UTF-8 でファイルを書き出す。

    newline は open(..., newline=...) にそのまま渡し、改行変換を制御する。
    newline="" の場合は content 中の改行をそのまま出力する。
    """
    with open(path, "w", encoding="utf-8", newline=newline) as f:
        f.write(content)


def launch_editor(path: Path, editor: str | None = None) -> int:
    """🔵 FR-105: $EDITOR を argv 単一要素として安全に起動する。

    引数 editor > $EDITOR > DEFAULT_EDITOR の順で解決。
    shell=False かつ argv リスト渡しでインジェクション攻撃を防ぐ。
    非ゼロ終了で EditorLaunchError。
    """
    chosen = editor or os.environ.get("EDITOR") or DEFAULT_EDITOR
    # 🔵 FR-403 / NFR-103 / AC-022:
    # EDITOR 文字列を split せず単一要素として渡す(シェル解釈を完全に排除)
    result = subprocess.run([chosen, str(path)], check=False, shell=False)
    if result.returncode != 0:
        raise EditorLaunchError(chosen, result.returncode)
    return result.returncode
