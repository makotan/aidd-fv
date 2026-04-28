"""FileHistory: ブラウザ風 back/forward ファイル閲覧履歴の純粋データ構造。

🔵 PRD §5.2/5.3 view-diff-history-nav: UI 非依存のロジック層。
TuiApp は本クラスを所有し、履歴を push / go_back / go_forward して
current_path 等の現在状態を再描画する責務分離を取る。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

ViewMode = Literal["view", "diff"]

# 🔵 PRD §3.1 F-3: 履歴の最大保持件数 (古い順に drop)
MAX_HISTORY: int = 50


@dataclass(frozen=True)
class HistoryEntry:
    """1件分のファイル閲覧履歴 (file_path, mode, cursor_line)。

    🔵 frozen=True で値オブジェクト化し、置換は dataclasses.replace で行う。
    """

    file_path: Path
    mode: ViewMode
    cursor_line: int  # 0-origin


class FileHistory:
    """🔵 PRD §5.2/5.3: 純粋ロジック (UI 非依存)。

    内部状態:
        _back: deque[HistoryEntry] (maxlen=max_size) — 過去のスナップショット
        _forward: list[HistoryEntry] — 戻り操作で push される未来側スタック

    「現在のファイル」は呼び出し側 (TuiApp.current_path) が保持する責務分離。
    本クラスは過去/未来のスナップショット集合のみを管理する。
    """

    def __init__(self, max_size: int = MAX_HISTORY) -> None:
        # 🔵 deque(maxlen) は append 時に左端 (最古) を自動 drop する
        self._max_size: int = max_size
        self._back: deque[HistoryEntry] = deque(maxlen=max_size)
        self._forward: list[HistoryEntry] = []

    # ------------------------------------------------------------------
    # mutation

    def push(self, entry: HistoryEntry) -> None:
        """🔵 PRD F-1/F-3: 新規ファイルを開いたとき呼ぶ。

        - back 末尾と同じ file_path なら最後のエントリを上書き (件数増えない)
        - 違う file_path なら append (deque maxlen で 50 件超は最古が drop)
        - 常に forward を空に戻す (ブラウザ風 forward 破棄)
        """
        # 🔵 forward 破棄: 新規操作で未来側履歴は無効化される
        self._forward.clear()

        if self._back and self._back[-1].file_path == entry.file_path:
            # 🔵 同一ファイルの再 push は最後のエントリを置き換え (件数不変)
            self._back[-1] = entry
            return
        self._back.append(entry)

    def update_current(self, mode: ViewMode, cursor_line: int) -> None:
        """🔵 PRD F-2: back 末尾の mode / cursor_line を replace で上書き。

        back が空なら no-op (例外を投げない設計)。
        """
        if not self._back:
            return
        self._back[-1] = replace(self._back[-1], mode=mode, cursor_line=cursor_line)

    def go_back(self, current: HistoryEntry) -> HistoryEntry | None:
        """🔵 PRD F-4: back 末尾を pop して返す。current を forward に push。

        back が空なら None を返し forward は触らない。
        """
        if not self._back:
            return None
        popped = self._back.pop()
        self._forward.append(current)
        return popped

    def go_forward(self, current: HistoryEntry) -> HistoryEntry | None:
        """🔵 PRD F-5: forward 末尾を pop して返す。current を back に push。

        forward が空なら None を返し back は触らない。
        back への push は deque maxlen 制約を継承する。
        """
        if not self._forward:
            return None
        popped = self._forward.pop()
        self._back.append(current)
        return popped

    def clear(self) -> None:
        """🔵 両スタックを空にする (worktree 切替などで履歴をリセット)。"""
        self._back.clear()
        self._forward.clear()

    # ------------------------------------------------------------------
    # query

    @property
    def can_go_back(self) -> bool:
        """🔵 back に少なくとも 1 件あれば True。"""
        return len(self._back) >= 1

    @property
    def can_go_forward(self) -> bool:
        """🔵 forward に少なくとも 1 件あれば True。"""
        return len(self._forward) >= 1

    def __len__(self) -> int:
        return len(self._back) + len(self._forward)
