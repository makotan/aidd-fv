---
id: "001"
title: "FileViewPane にコピー機構とヘッダクリック (F-1/F-3) を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: FileViewPane にコピー機構とヘッダクリック (F-1/F-3) を追加

## Goal

`FileViewPane` に「パスをコピー＋titlebar を 600ms ハイライト」する内部機構を実装し、`Static#file-view-path` クリック (F-1) を入口として接続する。これにより F-1 (ヘッダクリックコピー) と F-3 (フィードバック) が完成し、後続タスク 003 が再利用する `_copy_path_to_clipboard` も用意される。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py
from textual import events
from textual.timer import Timer

class FileViewPane(Widget):
    # __init__ に追加
    self._copy_flash_timer: Timer | None = None                       # 🔵 PRD §5.2

    def _copy_path_to_clipboard(self, suffix: str = "") -> None:      # 🔵 PRD §5.2
        """current_path is None なら no-op。
        text = _format_relative_path(self._current_path, self._cwd) + suffix
        self.app.copy_to_text(text); self._flash_titlebar()
        """

    def _flash_titlebar(self) -> None:                                 # 🔵 PRD §5.2
        """既存 timer があれば stop()、add_class、set_timer(0.6, ...)。"""

    def _unhighlight_titlebar(self) -> None:                           # 🟡 アンマウント耐性
        """is_mounted ガード後 remove_class。"""

    def on_click(self, event: events.Click) -> None:                   # 🟡 id ベース dispatch
        """event.widget.id == 'file-view-path' のとき
        self._copy_path_to_clipboard(''). それ以外は無視。"""
```

CSS (`DEFAULT_CSS` に追記、または既存 CSS_PATH と整合):

```css
.file-view-titlebar--copied { background: $accent; }                  /* 🔵 PRD §5.4 */
```

## Test Strategy

`tests/test_file_view_pane.py` に以下を追加。`App.run_test()` の Pilot を使い、`monkeypatch` で `app.copy_to_text` をスパイ化する。

- [ ] ファイル読込後に `Static#file-view-path` をクリックすると `app.copy_to_text` が cwd 相対パスで 1 回呼ばれる
- [ ] cwd 外ファイル読込後にヘッダをクリックすると絶対パス文字列で `app.copy_to_text` が呼ばれる
- [ ] `_current_path is None` 状態 (load_file 未実行 or `clear()` 後) でヘッダクリックしても `app.copy_to_text` は呼ばれない
- [ ] `truncate_path_left` で省略表示されているケースでも、コピーされる文字列は省略前の生パス (`_format_relative_path` の戻り値そのまま)
- [ ] コピー成功直後に `Horizontal#file-view-titlebar` に CSS クラス `file-view-titlebar--copied` が付与されている
- [ ] `await pilot.pause(0.7)` 後に CSS クラスが外れている
- [ ] no-op 条件 (未ロード時クリック) ではクラスが付与されない
- [ ] 600ms 以内に再度ヘッダクリックすると、最初のタイマーが stop され、最後のクリックから 0.6s 後にクラスが外れる (タイマー差し替え検証)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:40-52` — モジュール関数 `_format_relative_path` (これを呼ぶ。`FileViewPane.` プレフィックス付きの呼び出しは存在しない)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:100-120` — `__init__` で `self._copy_flash_timer = None` を初期化
  - `src/aidd_fv/commands/widgets/file_view_pane.py:128-134` — `compose` の `Horizontal#file-view-titlebar` / `Static#file-view-path` (既存、変更不要)
  - `tests/test_file_view_pane.py` — 既存テストの `App.run_test()` パターンを踏襲
- 実装のヒント:
  - `_copy_path_to_clipboard` の早期 return は `if self._current_path is None: return` のみで足りる (titlebar フラッシュも発火しない)
  - `_flash_titlebar` は `self.query_one("#file-view-titlebar", Horizontal)` で取得。既存の `_update_titlebar_path` と同じ try/except 防御スタイルに合わせる
  - `_unhighlight_titlebar` には `if not self.is_mounted: return` を入れて Pane アンマウント後のタイマー発火を防ぐ (PRD R5)
  - `on_click` で `event.widget` が `Static` でなくても、id 比較だけで分岐できる: `if getattr(event.widget, "id", None) == "file-view-path": ...`
  - History ボタン (`#history-back` / `#history-forward`) のクリックがバブルアップしてもこの分岐に入らないよう、id チェックは厳密に
- 注意事項:
  - 既存の `set_history_buttons_enabled` / `_update_titlebar_path` / `clear` への副作用を持ち込まない
  - PRD の 5.5 デフォルトに従い背景色は `$accent`。`$success` 等への変更は本タスクでは行わない
  - `Timer` の import は `from textual.timer import Timer`。型ヒントのみ必要なので `if TYPE_CHECKING` ブロックでも可

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: `tests/test_file_view_pane.py` (既存ファイルにテスト追加)
