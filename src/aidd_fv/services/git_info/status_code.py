"""StatusCode 語彙と表示テーブル (記号 / 色 / 優先度)。

🔵 Intent: porcelain v1 の XY を UI 表示用に丸めるためのテーブル群。
classify / parse 等のロジックは status_map.py に置き、ここはデータのみ。
"""

from __future__ import annotations

from typing import Literal

# 🔵 PRD §5.3 / FR-05: ツリーに描画する Git 状態の語彙。
StatusCode = Literal[
    "untracked",
    "modified",
    "staged",
    "deleted",
    "renamed",
    "conflict",
]

# 🔵 FR-05: 高優先度ほど数値が大きい。MM のような複合状態を 1 つに丸める際に
# 既存値より優先度が高い場合のみ上書きする (実用上は同一パスが複数行に出ない
# 想定だが防御的に保持)。
_STATUS_PRIORITY: dict[StatusCode, int] = {
    "modified": 1,
    "staged": 2,
    "untracked": 3,
    "renamed": 4,
    "deleted": 5,
    "conflict": 6,
}

# 🔵 FR-05: porcelain v1 の XY 2 文字を StatusCode に丸めるテーブル。
# 競合 (UU/AA/DD/AU/UA/DU/UD) は最優先で conflict にする。
_CONFLICT_XY: frozenset[str] = frozenset({"UU", "AA", "DD", "AU", "UA", "DU", "UD"})

# 🔵 PRD §5.2.2 / FR-03: StatusCode → 表示記号 (2 文字幅) のテーブル。
# UI 層 (GitInfoPanel) からは値を直接参照する。
STATUS_DISPLAY_SYMBOL: dict[StatusCode, str] = {
    "modified": "M ",
    "staged": "A ",
    "deleted": "D ",
    "renamed": "R ",
    "untracked": "??",
    "conflict": "UU",
}

# 🔵 PRD §5.2 — ステータス記号の色 + bold フラグ。
# tui_app.tcss:78-83 の `directory-tree--git-*` と同じ HEX を採用する。
STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]] = {
    "modified": ("#F9E2AF", False),
    "staged": ("#89B4FA", False),
    "deleted": ("#F38BA8", False),
    "renamed": ("#CBA6F7", False),
    "untracked": ("#A6E3A1", False),
    "conflict": ("#EBA0AC", True),
}
