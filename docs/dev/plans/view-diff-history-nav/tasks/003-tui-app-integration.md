---
id: "003"
title: "TuiApp 統合: 履歴フック + キーバインド + ナビゲーション本体"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: high
---

# Task: TuiApp 統合: 履歴フック + キーバインド + ナビゲーション本体

## Goal

`TuiApp` に `FileHistory` インスタンスを保持し、ファイル/タブ/カーソル移動を履歴に記録するフックを実装する。`◀` / `▶` ボタン押下と `Ctrl+[` / `Ctrl+]` キー入力で `action_history_back` / `action_history_forward` をトリガーし、過去のスナップショットへ復元する `_navigate_to(entry)` を実装する。ボタンの enabled 状態は履歴の状態に追従させる。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py — 追加・変更
from aidd_fv.commands.tui_file_history import FileHistory, HistoryEntry, ViewMode

class TuiApp(App):
    BINDINGS = [
        # ... 既存 ...
        Binding("ctrl+left_square_bracket", "history_back", "履歴を戻る", show=False),
        Binding("ctrl+right_square_bracket", "history_forward", "履歴を進む", show=False),
    ]

    def __init__(self, ...) -> None:
        # ... 既存 ...
        self._file_history: FileHistory = FileHistory()
        self._navigating: bool = False  # 🔵 R-T4: watch_current_path の二重 push 抑止

    # ----- 履歴記録フック -----

    def watch_current_path(self, old: Path | None, new: Path | None) -> None:
        # 🔵 既存処理に履歴 push を追加
        if old is not None and not self._navigating:
            entry = self._snapshot_entry(old)
            if entry is not None:
                self._file_history.push(entry)
        # ... 既存のディレクトリ判定 / FileViewPane.load_file ...
        self._refresh_history_buttons()

    def on_tabbed_content_tab_activated(
        self, event: TabbedContent.TabActivated
    ) -> None:
        # 🔵 mode 切替を update_current で上書き (新規エントリは作らない)
        if self._navigating or self.current_path is None:
            return
        pane = event.pane
        pane_id = getattr(pane, "id", None)
        if pane_id not in ("view-tab", "diff-tab"):
            return
        mode: ViewMode = "view" if pane_id == "view-tab" else "diff"
        cursor_line = self._current_cursor_line()
        self._file_history.update_current(mode, cursor_line)

    # ----- アクション -----

    def action_history_back(self) -> None:
        if not self._file_history.can_go_back or self.current_path is None:
            return
        current = self._snapshot_entry(self.current_path)
        if current is None:
            return
        target = self._file_history.go_back(current)
        if target is not None:
            self._navigate_to(target)

    def action_history_forward(self) -> None:
        if not self._file_history.can_go_forward or self.current_path is None:
            return
        current = self._snapshot_entry(self.current_path)
        if current is None:
            return
        target = self._file_history.go_forward(current)
        if target is not None:
            self._navigate_to(target)

    # ----- ボタン押下伝搬 -----

    def on_button_pressed(self, event: Button.Pressed) -> None:
        # 🟡 既存ハンドラがあれば統合し、ID 分岐に追加する。
        if event.button.id == "history-back":
            self.action_history_back()
        elif event.button.id == "history-forward":
            self.action_history_forward()

    # ----- 内部ヘルパ -----

    def _snapshot_entry(self, path: Path) -> HistoryEntry | None:
        """🔵 現在のタブと cursor_line を含む HistoryEntry を組み立てる。
        FileViewPane が未マウントなら None。"""

    def _current_cursor_line(self) -> int:
        """🔵 AnnotatedTextArea.cursor_location[0] を取得。未マウントは 0。"""

    def _current_view_mode(self) -> ViewMode:
        """🔵 #tabs.active から view/diff を判別。未マウントは "view" 既定。"""

    def _navigate_to(self, entry: HistoryEntry) -> None:
        """🔵 _navigating=True の間に:
          - current_path = entry.file_path  (watch から push されない)
          - #tabs.active を view-tab / diff-tab に
          - AnnotatedTextArea.cursor_location = (entry.cursor_line, 0)
            行数を超える場合はクランプ
          - text_area.scroll_cursor_visible()
        finally で _navigating=False に戻す。"""

    def _refresh_history_buttons(self) -> None:
        """🔵 FileViewPane.set_history_buttons_enabled に can_go_back/forward を伝える。"""
```

> **設計メモ**: `tui_app.py` の肥大を抑えるため、履歴ナビゲーションのロジック本体を `src/aidd_fv/commands/tui_history_nav.py` (新規) に切り出してもよい (`tui_jump_navigation.py` / `tui_pane_state.py` 同様の委譲パターン)。タスク内で行数を見て判断する。

## Test Strategy

`tests/test_tui_history_navigation_unit.py` (新規) — pilot を使い TuiApp 単体での挙動を検証 (E2E シナリオはタスク 005 で別途):

- [ ] 起動直後: `app._file_history.can_go_back == False`, ボタン両方 disabled
- [ ] ファイル A 選択 → ファイル B 選択: `can_go_back == True`, `◀` ボタン enabled, `▶` disabled
- [ ] ファイル A → B → `action_history_back()`: `current_path == A`, `can_go_forward == True`, `▶` enabled
- [ ] A → B → back → `action_history_forward()`: `current_path == B`, `can_go_back == True`, `▶` disabled
- [ ] A → B → back → 新規 C 選択: forward 破棄され `can_go_forward == False`
- [ ] ファイル A (view) → 同 A の Diff タブに切替 → ファイル B → back: A の `mode == "diff"` で復元される (update_current 効果)
- [ ] action_history_back を履歴空で呼ぶ: 例外なく no-op、ボタン disabled のまま
- [ ] `_navigate_to` 中の `watch_current_path` 二重 push が抑止されている (back スタックに余計なエントリが追加されない)
- [ ] `Button.Pressed("#history-back")` で action_history_back と同等の挙動 (pilot.click)

## Implementation Notes

- 既存の `watch_current_path` (tui_app.py:260-271) の冒頭に push ロジックを追加する。`old.is_dir()` の場合は push しない (`is_dir()` チェックを `_snapshot_entry` 内で実施)。
- `on_tabbed_content_tab_activated` は現状 `tui_app.py` には未定義 (FileViewPane 内に存在)。新規にハンドラを追加すると Textual のイベント bubbling で TuiApp にも届く。`event.pane` の id で view-tab / diff-tab を判別。
- `_snapshot_entry`:
  - `path` が None / `is_dir()` → None
  - `current_view_mode()` と `current_cursor_line()` で組み立てる
- `_navigate_to`:
  - `_navigating=True` を `try/finally` で確実にリセット (例外時もリーク防止)
  - `tabs.active = "view-tab" | "diff-tab"` の代入は `on_tabbed_content_tab_activated` を発火するが `_navigating` フラグで update_current を抑止する
  - `cursor_location` 設定で `last_row` クランプ (`tui_jump_navigation.move_cursor_to_line` と同等のロジック)
  - 削除ファイルは `FileViewPane.load_file` 内で警告表示にフォールバック (PRD §4.3 / R-T5)
- `Ctrl+[` キーが `AnnotatedTextArea` フォーカス中に消費される場合は `Binding(..., priority=True)` を付与して再検証する (PRD R-T1)。pilot で Ctrl+[ → action 呼出が走るかを確認。
- `on_button_pressed` を新規追加する場合、既存ハンドラ (例: `#toggle-right`) との競合に注意。`event.button.id` 分岐で先頭 if-elif として追加する。Header 側の `on_button_pressed` (AppHeader 内部) は別 widget なので影響しない。
- `_refresh_history_buttons` は `_try_query(FileViewPane)` で None ガードしつつ `set_history_buttons_enabled(back=..., forward=...)` を呼ぶ。

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- (任意) 新規: `src/aidd_fv/commands/tui_history_nav.py` (委譲先。ロジック切り出しを行う場合)
- 新規テスト: `tests/test_tui_history_navigation_unit.py`
