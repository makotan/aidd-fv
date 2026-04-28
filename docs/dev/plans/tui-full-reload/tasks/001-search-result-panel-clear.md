---
id: "001"
title: "SearchResultPanel.clear() を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: SearchResultPanel.clear() を追加

## Goal

`SearchResultPanel` に「検索結果を初期表示状態に戻す」`clear()` メソッドを実装する。
`Ctrl+R` 全体リロード (Task 003) で呼び出され、古い検索結果による誤操作を防ぐ。

## Interfaces

```python
# 🔵 src/aidd_fv/commands/widgets/search_result_panel.py
class SearchResultPanel(Vertical):
    def clear(self) -> None:
        """検索結果パネルを初期表示状態に戻す。

        副作用 (PRD §5.3):
          - self._file_hits_by_idx をクリア
          - self._grep_hits_by_idx をクリア
          - #files (OptionList) を clear_options()
          - #matches (OptionList) を clear_options()
          - #keyword-header (Static) を空文字に更新
          - self._set_error_visible(False)
          - self._set_results_visible(False)

        例外を投げない。クリア後に update(SearchResult) を呼べば再描画できる。
        """
```

> 信号機: 🔵 PRD §5.3 で API 形状と副作用がほぼ完全に指示済み。

## Test Strategy

`tests/test_search_result_panel_clear.py` (新規):

- [ ] `clear()` 呼び出し直後、`_file_hits_by_idx` と `_grep_hits_by_idx` が空 dict になる
- [ ] `clear()` 呼び出し直後、`#files` と `#matches` の OptionList が `option_count == 0`
- [ ] `clear()` 呼び出し直後、`#keyword-header` の `renderable` (またはテキスト) が空文字
- [ ] エラー表示中 (例: rg 未導入で `_render_error` を呼んだ後) に `clear()` を呼ぶと、エラー領域が非表示になる
- [ ] `clear()` 後に有効な `SearchResult` で `update()` を呼んでも例外が発生せず、結果が正しく再描画される
- [ ] 既に空の状態で `clear()` を呼んでも例外が発生しない (冪等性)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/search_result_panel.py:127` — 既存 `update(result)` の流れ
  - `src/aidd_fv/commands/widgets/search_result_panel.py:223` — `_render_error`
  - `src/aidd_fv/commands/widgets/search_result_panel.py:237` — `_set_error_visible`
  - `src/aidd_fv/commands/widgets/search_result_panel.py:251` — `_set_results_visible`
- 実装のヒント:
  - `update(empty_result)` の流用ではなく、最小副作用の専用パスにする (空の `SearchResult` を組み立てる必要がない)
  - `query_one("#files", OptionList).clear_options()` のように既存の OptionList 取得パターンを踏襲する
  - keyword-header は `Static` なので `.update("")` で空にできるはず (既存 `update()` の対応箇所を参照)
- 注意事項:
  - Pilot 経由でのテストではなく、`App.run_test()` 内で `compose` 後に直接呼ぶ形でも可。既存の widgets テストパターンに合わせる。
  - 既存メッセージ (`SearchResultPanel.Jump`) を発行しないこと。

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/search_result_panel.py`
- テスト: `tests/test_search_result_panel_clear.py` (新規)
