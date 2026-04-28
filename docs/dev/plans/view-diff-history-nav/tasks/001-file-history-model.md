---
id: "001"
title: "FileHistory データモデル + 単体テスト"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: FileHistory データモデル + 単体テスト

## Goal

ブラウザ風の back/forward スタックを管理する純粋データ構造 `FileHistory` と、エントリ表現 `HistoryEntry` を `src/aidd_fv/commands/tui_file_history.py` に実装する。UI 非依存で単体テスト可能とし、PRD §7.1 の全ケースを `tests/test_tui_file_history.py` で検証する。

## Interfaces

```python
# src/aidd_fv/commands/tui_file_history.py
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ViewMode = Literal["view", "diff"]

MAX_HISTORY: int = 50  # 🔵 PRD §3.1 F-3


@dataclass(frozen=True)
class HistoryEntry:
    """1件分のファイル閲覧履歴 (file_path, mode, cursor_line)。"""

    file_path: Path
    mode: ViewMode
    cursor_line: int  # 0-origin


class FileHistory:
    """🔵 PRD §5.2/5.3: 純粋ロジック (UI 非依存)。

    - back: deque[HistoryEntry] (maxlen=max_size) — 過去のスナップショットのみ。
    - forward: list[HistoryEntry] — 戻り操作で push される未来側スタック。
    - 「現在のファイル」は呼び出し側 (TuiApp.current_path) が保持する責務分離。
    """

    def __init__(self, max_size: int = MAX_HISTORY) -> None: ...

    # --- mutation ---
    def push(self, entry: HistoryEntry) -> None:
        """新規ファイルを開いたとき呼ぶ。

        - back 末尾と同じ file_path なら最後のエントリを上書き (件数増えない)
        - 違う file_path なら append (deque maxlen で 50 件超は最古が drop)
        - 常に forward を空に戻す (ブラウザ風 forward 破棄)
        """

    def update_current(self, mode: ViewMode, cursor_line: int) -> None:
        """back 末尾エントリの mode / cursor_line を dataclasses.replace で上書き。
        back が空なら no-op。"""

    def go_back(self, current: HistoryEntry) -> HistoryEntry | None:
        """back 末尾を pop して返す。current を forward に push。
        back が空なら None を返し forward は触らない。"""

    def go_forward(self, current: HistoryEntry) -> HistoryEntry | None:
        """forward 末尾を pop して返す。current を back に push (maxlen 制約あり)。
        forward が空なら None。"""

    def clear(self) -> None:
        """両スタックを空にする。"""

    # --- query ---
    @property
    def can_go_back(self) -> bool:
        """len(back) >= 1。"""

    @property
    def can_go_forward(self) -> bool:
        """len(forward) >= 1。"""

    def __len__(self) -> int:
        return len(self._back) + len(self._forward)
```

## Test Strategy

`tests/test_tui_file_history.py` (新規) — pytest のみ、UI 起動なし。

- [ ] 初期状態: `can_go_back == False`, `can_go_forward == False`, `len() == 0`
- [ ] `push` 1 件: `can_go_back == True`, `can_go_forward == False`
- [ ] 同一 file_path の連続 push: 件数は増えず最後のエントリが新しい mode/cursor_line に上書きされる
- [ ] 異なる file_path を 3 件連続 push: back に 3 件積まれ forward は空のまま
- [ ] 51 件 push: 最古が drop され back の長さは 50 件に丸められる (deque maxlen 効果)
- [ ] `update_current` (back 末尾あり): 末尾エントリが新しい mode/cursor_line に置き換わり件数不変
- [ ] `update_current` (back 空): 例外なく no-op
- [ ] `go_back` 単体: 戻り値 == 旧末尾、forward に current が積まれる、back は 1 つ減る
- [ ] `go_back` → 直後に `go_forward`: 元の状態に戻る
- [ ] `go_back` 後に新規 push: forward が空になる (forward 破棄ルール)
- [ ] 端到達 `go_back` (back 空): None を返し forward は触らない
- [ ] 端到達 `go_forward` (forward 空): None を返し back は触らない
- [ ] `clear()`: 両スタック空、`can_go_back/forward` 共に False、`len() == 0`

カバレッジ目標: `tui_file_history.py` line coverage ≥ 95% (PRD §10)。

## Implementation Notes

- `dataclasses.replace(entry, mode=..., cursor_line=...)` で上書きする (frozen dataclass のため新インスタンス生成)。
- `deque(maxlen=...)` の append が左端を自動 drop することを利用 (O(1))。
- `Path` の比較は `==` でよい (PRD は file_path 文字列等価で同一視)。
- 例外は基本的に投げない設計 (UI 側で None 戻り値分岐 / no-op)。
- `from __future__ import annotations` を冒頭に置き型ヒント遅延評価。

## Files

- 新規: `src/aidd_fv/commands/tui_file_history.py`
- 新規テスト: `tests/test_tui_file_history.py`
- 変更: なし
