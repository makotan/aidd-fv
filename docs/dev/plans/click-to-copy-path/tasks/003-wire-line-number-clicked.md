---
id: "003"
title: "FileViewPane で LineNumberClicked を受信してコピー機構に配線"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: low
---

# Task: FileViewPane で LineNumberClicked を受信してコピー機構に配線

## Goal

タスク 002 で post される `AnnotatedTextArea.LineNumberClicked` を `FileViewPane` で受信し、タスク 001 で実装した `_copy_path_to_clipboard(suffix)` を呼び出して F-2 (gutter クリック → `path/filename:line` コピー) を完成させる。本タスク自体は配線のみで新規ロジックは持たない。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py
class FileViewPane(Widget):
    def on_annotated_text_area_line_number_clicked(                    # 🔵 Textual 規約
        self, message: AnnotatedTextArea.LineNumberClicked
    ) -> None:
        """message.suffix をそのまま _copy_path_to_clipboard に渡す。"""
```

## Test Strategy

`tests/test_file_view_pane.py` に統合テストとして追加。`App.run_test()` で FileViewPane をマウント → `load_file` で実ファイル相当をロード → `pilot.click("#text-area", offset=(0, 1))` 等で gutter をクリック → `app.copy_to_text` が `path:line` 形式で呼ばれることを検証。

- [ ] ファイルロード後に gutter (x=0, y=1) をクリックすると `app.copy_to_text("<相対パス>:2")` が 1 回呼ばれる
- [ ] gutter クリック成功時に titlebar の `file-view-titlebar--copied` クラスが付く (F-3 と統合)
- [ ] ファイル未ロード状態で gutter クリックしても `app.copy_to_text` は呼ばれず、ハイライトクラスも付かない (`_copy_path_to_clipboard` の早期 return が機能)
- [ ] 複数行選択中に gutter クリックすると `app.copy_to_text("<相対パス>:1-3")` 形式で呼ばれる (002 と 001 の連結確認)
- [ ] 本文 (`offset.x = gutter_width + 1`) クリックでは `app.copy_to_text` が呼ばれず TextArea のカーソルが移動する (002 の event.stop 分岐との回帰確認)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` — タスク 001 で追加された `_copy_path_to_clipboard`
  - `src/aidd_fv/commands/widgets/annotated_text_area.py` — タスク 002 で追加された `LineNumberClicked`
  - 既存の `on_text_area_changed` (`file_view_pane.py:356`) — Textual の `on_<widget_name>_<message_name>` パターンの参考
- 実装のヒント:
  - メソッド名は厳密に `on_annotated_text_area_line_number_clicked` (Textual の自動ディスパッチ規約)。`LineNumberClicked` は CamelCase なので snake_case 変換で `line_number_clicked`
  - 実装は 1 行: `self._copy_path_to_clipboard(message.suffix)`
  - 型ヒントの `AnnotatedTextArea.LineNumberClicked` 参照は循環インポートにならない (既に `from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea` 済み)
- 注意事項:
  - `_copy_path_to_clipboard` 側で `_current_path is None` を判定するので、本ハンドラでは無条件に呼ぶだけでよい
  - メッセージの bubble はデフォルト `True`。`AnnotatedTextArea` は `FileViewPane` の子孫なので親で受信できる
  - 本タスクで `_copy_path_to_clipboard` / `_flash_titlebar` のロジックを変更しないこと (タスク 001 の責任)

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: `tests/test_file_view_pane.py` (タスク 001 と同じファイルに統合テスト追加)
