---
id: "002"
title: "AnnotatedTextArea に gutter クリックメッセージを追加"
status: done
priority: 2
dependencies: []
estimated_complexity: medium
---

# Task: AnnotatedTextArea に gutter クリックメッセージを追加

# Goal

`AnnotatedTextArea` (TextArea 派生) の gutter (行番号領域) クリックを検知し、`:N` または `:S-E` 形式の suffix を載せた `LineNumberClicked` メッセージを post する。本文クリック時は既存の TextArea カーソル移動を維持する。受信側 (`FileViewPane`) はタスク 003 で配線するため、本タスクの完了時点ではメッセージが宙に浮いていてよい。

## Interfaces

```python
# src/aidd_fv/commands/widgets/annotated_text_area.py
from textual import events

class AnnotatedTextArea(TextArea):
    class LineNumberClicked(Message):                                  # 🔵 PRD §5.2
        """gutter クリックで親に通知するメッセージ。
        suffix は ":N" または ":S-E" の形式 (コロン込み)。
        """
        def __init__(self, suffix: str) -> None:
            super().__init__()
            self.suffix = suffix

    def on_click(self, event: events.Click) -> None:                   # 🔵 PRD §5.3
        """gutter (event.x < self.gutter_width) のときのみ
        suffix を算出して LineNumberClicked を post し event.stop()。
        本文クリックは return して既定動作を維持。
        """
```

suffix 算出ロジック (確信度 🔵 = PRD §5.3 明示):

```python
sel = self.selection
start_row = sel.start[0] + 1
end_row = sel.end[0] + 1
s, e = sorted((start_row, end_row))
if sel.start != sel.end:
    suffix = f":{s}-{e}" if s != e else f":{s}"
else:
    clicked_row = event.y + self.scroll_offset.y + 1
    suffix = f":{clicked_row}"
```

## Test Strategy

`tests/test_annotated_text_area.py` に追加。`App.run_test()` で AnnotatedTextArea を載せた小さなテスト用 App を組み、`pilot.click(AnnotatedTextArea, offset=(x, y))` で event を発火する。`Pilot.pause()` でメッセージ配送を確定させた上で、テスト用 App 側で受信したメッセージを記録するキューを使う。

- [ ] gutter 内クリック (`offset.x < gutter_width`) で `LineNumberClicked` が 1 件 post される
- [ ] 本文クリック (`offset.x >= gutter_width`) では `LineNumberClicked` は post されず、TextArea のカーソル位置が更新される (`text_area.cursor_location` 検証)
- [ ] 選択なしで gutter の Y=2 (1-origin で 3 行目) をクリック → suffix が `":3"` (scroll_offset=0 前提)
- [ ] 範囲選択 (1 行目末〜3 行目先頭) を作った状態で gutter クリック → suffix が `":1-3"`
- [ ] 単一行選択 (1 行目内で start_row == end_row) で gutter クリック → suffix が `":1"` (`":1-1"` ではない)
- [ ] 逆順選択 (cursor が anchor より前にある) でも `sorted((start, end))` で昇順正規化される
- [ ] スクロール後 (`text_area.scroll_offset.y > 0`) の gutter クリックで `clicked_row` がスクロール量を加算した値になる
- [ ] gutter クリックで `event.stop()` が呼ばれカーソル移動・選択解除が起きない (クリック前後の `selection` が等しい)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py:68-75` — クラス定義冒頭。`LineNumberClicked` はクラス内ネストで定義 (既存の `DirtyChanged` / `Saved` パターンに合わせる)
  - `src/aidd_fv/commands/widgets/annotated_text_area.py:211-237` — `watch_selection` の `Selection` 操作パターン (start/end の前後関係処理を参考)
  - `src/aidd_fv/commands/widgets/annotated_text_area.py:255-301` — `render_line` 内の `scroll_offset` 利用例
  - 既存メッセージ `TextSelected` / `SelectionCleared` はモジュールレベル定義だが、本タスクの `LineNumberClicked` は **クラス内ネスト** で定義する。これは Textual の `on_<widget_name>_<message_name>` ディスパッチ規約 (`on_annotated_text_area_line_number_clicked`) を成立させるため
- 実装のヒント:
  - `gutter_width <= 0` (show_line_numbers=False など) のときは gutter 判定が必ず False になるので、特別な分岐は不要
  - `sel.start` / `sel.end` は `(row, col)` のタプル (`Selection` namedtuple)。row は 0-origin なので +1 して 1-origin に変換
  - 範囲選択判定は `sel.start != sel.end` (タプル等値比較)。`watch_selection` も同じ判定をしている
  - `event.stop()` は本文クリック分岐では呼ばない (TextArea 既定動作を残す)
  - 文書範囲外行のクリック (空行の下方クリック等) は本タスクでは特別扱いせず通常通り `clicked_row` を返す。受信側の `_copy_path_to_clipboard` で `_current_path is None` 以外は問題なくコピーされる
- 注意事項:
  - PRD §5.5 デフォルト: 単一行選択は `:N-N` ではなく `:N` 表記
  - メッセージ post は `self.post_message(self.LineNumberClicked(suffix))`
  - `events` import は `from textual import events`

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/annotated_text_area.py`
- テスト: `tests/test_annotated_text_area.py` (既存ファイルにテスト追加)
