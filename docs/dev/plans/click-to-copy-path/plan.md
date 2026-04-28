# Plan: click-to-copy-path

## Requirements Summary

aidd-fv の中央ペイン (`FileViewPane`) で、(1) ファイル名ヘッダ `Static#file-view-path` のクリックで cwd 相対パスをクリップボードにコピー、(2) View タブの `AnnotatedTextArea` の gutter (行番号領域) クリックで `path/filename:line` 形式 (範囲選択中は `:start-end`) をコピー、(3) コピー実行時に titlebar (`Horizontal#file-view-titlebar`) を 600ms ハイライトする機能を追加する。

PRD 出典: [`.dcs/20260428181352_click_to_copy_path/prd.md`](../../../../.dcs/20260428181352_click_to_copy_path/prd.md)

スコープ:
- MVP は View タブのみ対象。Diff タブ (`DiffView`) は対象外（PRD で明示的に除外）
- 新規依存ゼロ。Textual 標準 `App.copy_to_text(text)` (OSC52) のみ利用
- 新規 Widget は作らない。`FileViewPane` と `AnnotatedTextArea` への薄い追加で完結
- ファイル未ロード時 (`_current_path is None`) は no-op、フィードバックも出さない
- cwd 外ファイルは既存 `_format_relative_path` の絶対パスフォールバックをそのまま採用
- OSC52 未対応ターミナルでの追加エラーハンドリングは行わない (Textual 標準挙動に委任)

## Design Overview

### イベントフロー

```
[Static#file-view-path] --on_click--> FileViewPane.on_click(event)
                                          | event.widget.id == "file-view-path"
                                          v
                                  FileViewPane._copy_path_to_clipboard(suffix="")

[AnnotatedTextArea gutter] --on_click--> AnnotatedTextArea.on_click(event)
                                          | event.x < self.gutter_width
                                          | 行番号 / 範囲を算出 → suffix
                                          v
                                  post_message(LineNumberClicked(suffix))
                                          v
                          FileViewPane.on_annotated_text_area_line_number_clicked
                                          v
                                  FileViewPane._copy_path_to_clipboard(suffix)
                                          |
                              app.copy_to_text(text)  +  _flash_titlebar()
                                                              |
                                                  600ms 後 _unhighlight_titlebar()
```

### インターフェース契約 (信号機)

`AnnotatedTextArea` 側 (新規):

```python
class LineNumberClicked(Message):                                    # 🔵 PRD §5.2
    """gutter クリックで親に通知。suffix は ":N" または ":S-E"。"""
    def __init__(self, suffix: str) -> None: ...                     # 🔵
    suffix: str

def on_click(self, event: events.Click) -> None: ...                 # 🔵 PRD §5.2 / §5.3
```

`FileViewPane` 側 (新規):

```python
def _copy_path_to_clipboard(self, suffix: str = "") -> None: ...     # 🔵 PRD §5.2
def _flash_titlebar(self) -> None: ...                               # 🔵 PRD §5.2
def _unhighlight_titlebar(self) -> None: ...                         # 🔵 PRD §5.2
def on_click(self, event: events.Click) -> None: ...                 # 🟡 dispatch 方式 (id チェック)
def on_annotated_text_area_line_number_clicked(                      # 🔵 Textual on_<message_name>
    self, message: AnnotatedTextArea.LineNumberClicked
) -> None: ...
self._copy_flash_timer: Timer | None                                 # 🔵 連打耐性
```

### 既存コードとの接続点

- `FileViewPane._current_path: Path | None` — ロード状態の真値 (既存)
- `FileViewPane._cwd: Path` — 相対化基準 (既存、`set_cwd` で更新される)
- モジュール関数 `_format_relative_path(current, cwd) -> str` — 相対化ロジック (既存)。**PRD は `FileViewPane._format_relative_path` と書いているが実態はモジュール関数なのでそちらを呼ぶ**
- `Horizontal#file-view-titlebar` / `Static#file-view-path` — 既存 DOM (compose 済み)
- `AnnotatedTextArea.gutter_width` / `scroll_offset` / `selection` / `document` — 既存 (TextArea 由来)
- `App.copy_to_text(text)` — Textual 標準 API

### CSS

`FileViewPane` の `DEFAULT_CSS` に追加:

```css
.file-view-titlebar--copied { background: $accent; }
```

### タイマー方針

- `_copy_flash_timer: Timer | None` を `__init__` で `None` 初期化
- `_flash_titlebar`: 既存タイマーがあれば `self._copy_flash_timer.stop()` 後に `set_timer(0.6, self._unhighlight_titlebar)` で差し替え
- `_unhighlight_titlebar`: titlebar から `remove_class`。`is_mounted` ガードを入れて Pane アンマウント後の例外を防ぐ (PRD R5)

### gutter クリック判定ロジック

```
sel = self.selection
s, e = sorted((sel.start[0] + 1, sel.end[0] + 1))
if sel.start != sel.end:
    suffix = f":{s}-{e}" if s != e else f":{s}"  # 単一行選択も :N
else:
    clicked_row = event.y + self.scroll_offset.y + 1
    suffix = f":{clicked_row}"
event.stop()  # カーソル移動・選択解除を防ぐ
```

ファイル未ロード時の no-op は `FileViewPane` 側 (`_copy_path_to_clipboard` の早期 return) で吸収する — `AnnotatedTextArea` は親の状態を知らないので常に post する。

## Task Dependency Graph

```
001-copy-mechanism-and-header-click  (基盤: F-1 + F-3)
        │
        ├── 002-gutter-click-message  (F-2 イベント側、独立に実装可)
        │
        └─── 003-wire-line-number-clicked  ← 001 + 002 に依存 (F-2 完成)
```

| ID  | Title                              | Dependencies | Complexity |
|-----|------------------------------------|--------------|------------|
| 001 | コピー機構＋ヘッダクリック (F-1/F-3) | -            | medium     |
| 002 | gutter クリックでメッセージ post (F-2 送信側) | -    | medium     |
| 003 | LineNumberClicked ハンドラ配線 (F-2 受信側) | 001, 002 | low        |

001 と 002 は並行実装可能。003 は両方が揃ってから着手する。

## Cross-Plan Dependencies

なし。既存の `view-diff-header-bar` Plan で導入された `Horizontal#file-view-titlebar` / `Static#file-view-path` 構造を前提にしているが、この Plan ではそれらを変更しない。
