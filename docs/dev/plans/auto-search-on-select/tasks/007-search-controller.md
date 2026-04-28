---
id: "007"
title: "SearchController（debounce + キャンセル + キーワード正規化）"
status: done
priority: 2
dependencies: ["005", "006"]
estimated_complexity: high
---

# Task: SearchController

## Goal

`tui_search_state.py` に `SearchController` を実装し、`TextSelected` / `SelectionCleared` を受けて 250ms debounce + キーワード正規化 + 同一キーワードskip + 排他worker による検索実行を司る。検索完了時に Result を保持し、`enter_search_mode` / `exit_search_mode` で右ペインの差し替えを呼び出す。

## Interfaces

```python
# commands/tui_search_state.py（新規）
class SearchController:                                                 # 🔵
    DEBOUNCE_MS: int = 250                                              # 🔵 PRD F3
    MIN_KEYWORD_LEN: int = 2                                            # 🔵 PRD F2

    def __init__(self, app: App, service: SearchService) -> None: ...   # 🔵

    def on_text_selected(self, raw_keyword: str) -> None:               # 🔵
        """raw を strip し、制約チェック後 250ms debounce で検索開始。"""

    def on_selection_cleared(self) -> None:                             # 🔵
        """進行中検索をキャンセルし exit_search_mode を呼ぶ。"""

    def enter_search_mode(self, result: SearchResult) -> None:          # 🔵
        """#git → #search-result への mount/remove。再入時は update のみ。"""

    def exit_search_mode(self) -> None:                                 # 🔵
        """#search-result → #git への戻し。"""

    def _normalize(self, raw: str) -> str | None:                       # 🔵
        """strip後 2文字以上 / 空白文字を含まない場合のみ keyword を返す。
        `\\s` 判定には半角/全角/タブ/改行を含む `re.search(r"\\s", k, re.UNICODE)` を使う。"""

    @work(exclusive=True, group="search")
    async def _run_search(self, keyword: str) -> None:                  # 🔵 PRD F8
        """SearchService.search() 呼び出し → enter_search_mode。"""
```

内部状態:
- `_last_keyword: str | None` — 同一キーワード連続skip用
- `_debounce_timer: Timer | None` — 250ms タイマー
- `_active: bool` — 検索モード中フラグ（再入判定）

## Test Strategy

- [ ] `_normalize("  foo  ")` → `"foo"`、`_normalize("a")` → None（2文字未満）、`_normalize("a b")` → None（空白含む）、`_normalize("")` → None
- [ ] 全角空白 `"a　b"` を含むキーワードは None
- [ ] タブ `"a\tb"` / 改行 `"a\nb"` を含むキーワードは None
- [ ] 同一キーワード連続入力時、2回目は再検索しない（`SearchService.search` のmock呼び出し回数=1）
- [ ] 250ms 経過前に新しい `on_text_selected` が来たらタイマーがリセットされ、最終キーワードでのみ検索開始
- [ ] 検索中に新しい `on_text_selected` が来ると進行中タスクが `cancel()` され、新しいキーワードで再開
- [ ] `on_selection_cleared` で進行中タスクcancel + `exit_search_mode` 呼び出し
- [ ] 検索完了で `enter_search_mode(result)` 呼び出し、`_active=True` に
- [ ] 再入時（`_active=True` で別キーワード結果到達）は `enter_search_mode` 内で既存 `#search-result` を `update(result)` のみ（mount/removeしない）
- [ ] `SearchService` を mock し、エラー結果（`error` 非None）でも `enter_search_mode` が呼ばれる（パネル側でエラー表示）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_pane_state.py`（既存の状態切り出しパターン）
  - `src/aidd_fv/commands/widgets/help_screen.py` の `set_timer` / debounce パターン
- 実装のヒント:
  - `app.set_timer(self.DEBOUNCE_MS / 1000, callback)` で debounce 実装。新規入力時は古い `Timer.stop()`
  - `@work(exclusive=True, group="search")` を `_run_search` に付ければ Textual が自動キャンセルしてくれる
  - `keyword.casefold()` で `_last_keyword` 比較
  - 空白検出は `re.search(r"\s", keyword)`（Pythonの`\s`はUnicode既定で全角空白も含む）
- 注意事項:
  - `enter_search_mode` / `exit_search_mode` の mount/remove は task 009 で実装する。本タスクではメソッドの骨組みと呼び出し制御のみ
  - 009 と同時着手も可だが、ここでは API 表面のみ確定させる

## Files

- 新規: `src/aidd_fv/commands/tui_search_state.py`
- 変更: なし
- テスト: `tests/test_search_controller.py`（SearchService をmock、enter/exit を spy）
