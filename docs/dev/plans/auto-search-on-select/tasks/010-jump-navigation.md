---
id: "010"
title: "Jumpメッセージ → ExplorerTree/FileViewPane ナビゲーション"
status: done
priority: 3
dependencies: ["008"]
estimated_complexity: medium
---

# Task: ジャンプ連携

## Goal

`SearchResultPanel.Jump(path, line)` メッセージを `TuiApp` で受信し、`ExplorerTree` の選択を該当ファイルへ移動、`FileViewPane` の view タブを開き、grepヒット（line指定あり）の場合は `AnnotatedTextArea.cursor_location` を該当行へ移動する。

## Interfaces

```python
# tui_app.py に追加
def on_search_result_panel_jump(
    self, event: SearchResultPanel.Jump
) -> None:                                                              # 🔵
    """Jump message handler。
    - ExplorerTree の選択を path（root相対）へ移動
    - FileViewPane の view タブを open
    - line is not None ならば AnnotatedTextArea.cursor_location = (line-1, 0)
    """
```

## Test Strategy

- [ ] FileNameHit のジャンプ（line=None）: `ExplorerTree` の選択ノードが該当 path へ移動、`FileViewPane` の view タブが開く
- [ ] GrepHit のジャンプ（line=42）: 上記に加えて `AnnotatedTextArea.cursor_location == (41, 0)`（0-based換算）
- [ ] 存在しないファイル path（リネーム/削除）: 例外を出さず stderr/log にメッセージを出して何もしない
- [ ] 選択 path が既に開いている場合でも line 移動は行われる
- [ ] line がファイルの行数を超える場合、cursor_location は最終行にクランプ
- [ ] `Jump` message が SearchResultPanel から bubble して TuiApp で受信される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/explorer_tree.py`（既存の `reveal_path` 等のAPI）
  - `src/aidd_fv/commands/widgets/file_view_pane.py`（既存のタブ切替パターン、`open_file` 等）
  - 既存テスト `tests/test_explorer_tree_reveal.py`
- 実装のヒント:
  - `ExplorerTree.reveal(path)` 系のAPIがあれば再利用、無ければ最低限 `FileViewPane.open(path)` で開く
  - cursor_location は Textual `TextArea.cursor_location: tuple[int, int]`（row, col, 0-based）
  - line→row 変換は `max(0, min(line - 1, last_row))` でクランプ
- 注意事項:
  - `Jump` ハンドラは TuiApp 側に置く（SearchControllerは右ペイン制御のみ責務）
  - 既存の Tree↔FileView ナビゲーションフローを破壊しない

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_search_result_panel_jump.py`
