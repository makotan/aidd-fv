"""AI コンテキスト構築ヘルパ.

TuiApp から self 依存を取り除いて純粋関数化したもの。
build_file_context / build_diff_context は引数で fio / git / 各 path を受け取り、
TuiApp の挙動と論理同一の結果を返す。
"""

from __future__ import annotations

from pathlib import Path

from agent_tsumiki.services.ai_agent import FileContext
from agent_tsumiki.services.file_io import (
    BinaryFileError,
    FileIOService,
    FileTooLargeError,
)
from agent_tsumiki.services.git_info import GitInfoService

# 🟡 Intent: _FILE_EXCERPT_MAX_LINES から rename して公開化（テスト容易性）。
# AI コンテキストのトークン爆発を抑える。
FILE_EXCERPT_MAX_LINES: int = 200


# 🔵 Intent: TuiApp._build_file_context を純粋関数化（self 依存を引数化）。
def build_file_context(
    current_path: Path | None,
    fio: FileIOService,
) -> FileContext | None:
    """current_path のファイルから FileContext を構築する.

    - current_path is None / FileTooLargeError / BinaryFileError は None を返す。
    - 内容は FILE_EXCERPT_MAX_LINES 行に切り詰める。
    """
    if current_path is None:
        return None
    try:
        content = fio.read_text(current_path)
    except (FileTooLargeError, BinaryFileError):
        return None
    # 🟡 先頭 N 行に切り詰めて AI コンテキスト爆発を防ぐ。
    lines = content.content.splitlines()
    excerpt = "\n".join(lines[:FILE_EXCERPT_MAX_LINES])
    return FileContext(path=str(current_path), content_excerpt=excerpt)


# 🔵 Intent: TuiApp._build_diff_context を純粋関数化。
def build_diff_context(
    current_path: Path | None,
    root_path: Path,
    git: GitInfoService,
    diff_max_lines: int,
) -> str | None:
    """git diff を取得し diff_max_lines 行で切り詰める.

    - current_path is None のときは workspace 全体 diff (path=root_path)。
    - 例外時は None、空 diff は "" を返す。
    """
    target = current_path if current_path is not None else root_path
    try:
        diff_text = git.get_diff(root_path, target)
    except Exception:
        return None
    if not diff_text:
        return ""
    lines = diff_text.splitlines()
    if len(lines) > diff_max_lines:
        lines = lines[:diff_max_lines]
    return "\n".join(lines)


# 🔵 Intent: TuiApp._on_preset_selected の preset.kind→prompt 文字列対応を
# 純粋関数として独立させ、tui_app.py 側を薄ラッパに保つ (split-tui-app §004)。
def file_preset_prompt(kind: str, file_path: str) -> str:
    """preset.kind ("summary"|"fix") に対応するファイル系プロンプト文字列を返す."""
    if kind == "summary":
        return f"以下のファイルを要約してください: {file_path}"
    return "このファイルに対する改善提案を diff 形式で 1〜3 件挙げてください。"


# 🔵 diff 系 preset の固定プロンプト文字列。
DIFF_PRESET_PROMPT: str = "次の diff の意図を説明してください。"
