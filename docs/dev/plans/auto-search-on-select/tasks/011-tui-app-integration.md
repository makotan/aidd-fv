---
id: "011"
title: "TuiApp 統合 + フィーチャフラグ + E2E"
status: done
priority: 3
dependencies: ["007", "009", "010"]
estimated_complexity: medium
---

# Task: TuiApp 統合 + E2E

## Goal

`TuiApp` で `SearchService` / `SearchController` を生成し、`TextSelected` / `SelectionCleared` メッセージを `SearchController` に dispatch する。環境変数 `AIDD_FV_AUTO_SEARCH=0` で機能無効化（既定: 有効）。E2E で「選択 → 250ms → SearchResultPanel 表示 → 解除 → GitInfoPanel 復帰」を検証する。

## Interfaces

```python
# tui_app.py に追加
class TuiApp(App):
    def __init__(self, ...) -> None:
        ...
        self._search_service = SearchService(root=self.cwd)             # 🔵
        self._search_controller = SearchController(
            app=self, service=self._search_service
        )                                                               # 🔵

    def on_annotated_text_area_text_selected(
        self, event: AnnotatedTextArea.TextSelected
    ) -> None:                                                          # 🔵
        if not self._auto_search_enabled():
            return
        self._search_controller.on_text_selected(event.keyword)

    def on_annotated_text_area_selection_cleared(
        self, event: AnnotatedTextArea.SelectionCleared
    ) -> None:                                                          # 🔵
        if not self._auto_search_enabled():
            return
        self._search_controller.on_selection_cleared()

    @staticmethod
    def _auto_search_enabled() -> bool:                                 # 🟡 PRD Open Q
        """環境変数 `AIDD_FV_AUTO_SEARCH` が `"0"` のとき無効。既定有効。"""
        return os.environ.get("AIDD_FV_AUTO_SEARCH", "1") != "0"
```

## Test Strategy

- [ ] **E2E**: tmp_path に複数ファイル作成 → Pilot で view ペインのテキストを選択 → 250ms wait → `#search-result` が mount され Files/Matches が表示される
- [ ] **E2E**: 続けて選択を解除 → `#search-result` が消え `#git` が再 mount される
- [ ] **E2E**: 連続的に選択を変更したとき、最終キーワードでのみ検索結果が表示される（中間結果は表示されない）
- [ ] **E2E**: 1文字選択（"x"）では検索が発火しない
- [ ] **E2E**: 空白を含む選択（"hello world"）では検索が発火しない
- [ ] フィーチャフラグ: `monkeypatch.setenv("AIDD_FV_AUTO_SEARCH", "0")` の状態で起動 → 選択しても SearchResultPanel が出ない
- [ ] フィーチャフラグ: 既定（環境変数なし）で動作する
- [ ] AIChatPanel の状態: 検索モード移行/復帰前後で `#ai` のテキスト/focusが保たれる
- [ ] 既存テスト `tests/test_tui_app_e2e.py` / `tests/test_tui_app_layout.py` を壊さない

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` の既存 message handler 群（命名規則: `on_<widget>_<message>`）
  - `src/aidd_fv/commands/tui_default_services.py`（service 注入パターン）
- 実装のヒント:
  - `TextSelected` / `SelectionCleared` は `AnnotatedTextArea` の中で定義（task 006）。Textual のmessage routingにより `on_annotated_text_area_text_selected` で受信
  - 起動時 `cwd` を `SearchService(root=cwd)` に渡す
  - rg未導入時はエラー結果として SearchResultPanel に表示される。CLI起動時の事前warning は不要（PRD §3.1 F4）
- 注意事項:
  - 環境変数チェックは static メソッドで毎回読む（テストで `monkeypatch.setenv` に追従するため）
  - フィーチャフラグはフェーズ2安定化後に削除（plan.md Open Questions 参照）

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_auto_search_e2e.py`
