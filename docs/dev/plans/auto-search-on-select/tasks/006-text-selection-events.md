---
id: "006"
title: "AnnotatedTextArea 選択イベント発火"
status: done
priority: 2
dependencies: []
estimated_complexity: medium
---

# Task: AnnotatedTextArea 選択イベント発火

## Goal

`AnnotatedTextArea` の `selection` reactive を watch し、選択範囲が空でなければ `TextSelected(keyword=<選択文字列>)` メッセージを、空・解除されたときは `SelectionCleared()` メッセージを post する。`FileViewPane` はこれらをそのまま親へ bubble させ、`TuiApp` で受信できるようにする。

## Interfaces

```python
# commands/widgets/annotated_text_area.py に追加
class TextSelected(Message):                              # 🔵 bubble=True（既定）
    def __init__(self, keyword: str) -> None:
        self.keyword = keyword
        super().__init__()

class SelectionCleared(Message):                          # 🔵
    pass

class AnnotatedTextArea(TextArea):                        # 🔵 既存に追記
    def watch_selection(self, _old, new) -> None:
        """selection reactive のwatch。空ならSelectionCleared、非空ならTextSelected。"""
```

## Test Strategy

- [ ] `pilot.app.query_one(AnnotatedTextArea).selection = Selection(...)` 相当でテキストを選択 → `TextSelected` メッセージが post される
- [ ] 選択された範囲のテキストが `keyword` 引数として正しく入る（`document.get_text_range(start, end)` 等で抽出）
- [ ] 選択を解除（空selection）すると `SelectionCleared` が post される
- [ ] `keyword` は raw（strip前）で渡す。正規化は SearchController 側 (007) の責務
- [ ] 複数行に渡る選択でも raw のまま `keyword` に入る（タブや改行を含む）
- [ ] 既存の編集系テスト（`tests/test_annotated_text_area*.py`）が壊れない

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/annotated_text_area.py`（既存の reactive watch パターン: `changed_lines`）, Textual `TextArea.selection` reactive
- 実装のヒント:
  - Textual の `TextArea` は `selection` を reactive に持つ。`watch_<reactive>` フックで自動watch可能
  - 選択範囲のテキスト抽出は `self.document.get_text_range(start, end)` を使う（API確認: `tests/test_textual_api_contract.py` で固定済み）
  - メッセージは `self.post_message(...)` で送出。`bubble=True`（既定）で親まで伝播するため `FileViewPane` 側の処理は不要
- 注意事項:
  - 選択ドラッグ中の頻繁な発火は SearchController 側でデバウンスする（本タスクは raw 発火のみ）
  - `AnnotatedTextArea` の既存 reactive `changed_lines` の watch と同居しても干渉しない

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/annotated_text_area.py`
- テスト: `tests/test_annotated_text_area_selection_events.py`
