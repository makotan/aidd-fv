---
id: "001"
title: "textual[syntax] へ移行し動的言語判定に置換"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: textual[syntax] へ移行し動的言語判定に置換

## Goal

`pyproject.toml` の `textual` 依存を `textual[syntax]` 系に変更し tree-sitter ハイライト
基盤を復活する。同時に `file_view_pane.py` のハードコード `_TEXTAREA_SUPPORTED_LANGUAGES`
を `TextArea.available_languages` ベースの動的判定に置き換える。

## Interfaces

```python
# pyproject.toml dependencies (差分)
"textual[syntax]>=8.2,<9"          # 🔵 PRD FR-1 / §9.1

# file_view_pane.py
# 削除:
# _TEXTAREA_SUPPORTED_LANGUAGES: frozenset[str] = frozenset({...})  # 🔵 PRD FR-1

# load_file 内の判定を置換:
hint = content.language_hint                                       # 🔵 PRD FR-1
text_area = self.query_one("#text-area", TextArea)
available = set(text_area.available_languages)                     # 🔵 textual 公開 API
if hint is not None and hint in available:
    text_area.language = hint
else:
    text_area.language = None
```

> 信号機: 🔵 全要素 PRD §3.1 / §9.1 明示

## Test Strategy

- [ ] `python -c "from textual._tree_sitter import TREE_SITTER; print(TREE_SITTER)"` が
      `True` を出力する (手動確認、レポートに記録)
- [ ] 既存テスト `tests/test_file_view_pane.py` が pass する (リグレッション無し)
- [ ] `.py` ファイルを `load_file` した際、`text_area.language == "python"` がセットされる
- [ ] サポート対象外の言語ヒント (例: `"typescript"` for textual<syntax>) を渡しても
      `language = None` で例外無く plain 表示できる
- [ ] 不正な拡張子 (`language_hint=None`) の場合 `language = None` のままになる

## Implementation Notes

- 参照すべき既存コード:
  - `pyproject.toml` (`[project] dependencies`)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:31-49` (削除対象)
  - `src/aidd_fv/commands/widgets/file_view_pane.py:106-135` (load_file 内の置換箇所)
- 実装手順:
  1. `uv add 'textual[syntax]>=8.2,<9'` で依存差替 (既存 `textual` を上書き)
  2. `uv sync` 実行 → `uv.lock` を更新
  3. `_TEXTAREA_SUPPORTED_LANGUAGES` ブロックを削除 (コメントごと)
  4. `load_file` の `if hint in _TEXTAREA_SUPPORTED_LANGUAGES` を
     `if hint in set(text_area.available_languages)` に置換
- 注意事項:
  - `available_languages` は `TextArea` インスタンスのプロパティ。`query_one` 後に取得する
  - 後続タスク 003 / 004 で typescript / ruby を `register_language` して `available_languages`
    に動的追加するので、本タスクの判定は **インスタンスごと動的に評価** されることが必須

## Files

- 新規: なし
- 変更:
  - `pyproject.toml` (dependencies 差替)
  - `uv.lock` (uv sync で自動更新)
  - `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: `tests/test_file_view_pane.py` (既存テストの整合確認のみ。新規ケース不要)
