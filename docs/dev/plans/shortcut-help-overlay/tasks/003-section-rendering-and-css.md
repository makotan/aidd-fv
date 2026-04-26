---
id: "003"
title: "セクション動的描画・隠しバッジ・フォールバック・CSS"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: セクション動的描画・隠しバッジ・フォールバック・CSS

## Goal

`HelpScreen.on_mount` で 002 のヘルパーを使って **Global / Current pane / Other** の3セクションを動的描画する。`show=False` のキーには `[隠し]` バッジを付ける。Splitter フォーカス時は「Current pane: なし」へフォールバック。CSS は `tui_app.tcss` に追記して 80% × 80% モーダル中央配置を実現する。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py に追加
from textual.widgets import Label, Static

HIDDEN_BADGE: str = "  [隠し]"  # 🔵 PRD F-07


class HelpScreen(ModalScreen[None]):
    # ... compose は 001 で実装済み

    def on_mount(self) -> None:                                         # 🔵 PRD §5.2
        body = self.query_one("#help-shortcuts-body", VerticalScroll)
        for title, rows in self._collect_sections():
            body.mount(Static(f"## {title}", classes="help-section-heading"))
            if not rows:
                body.mount(Label("(なし)", classes="help-empty"))
                continue
            for key, desc, hidden in rows:
                badge = HIDDEN_BADGE if hidden else ""
                body.mount(
                    Label(f"  {key:<10}  {desc}{badge}", classes="help-row")
                )

    def _collect_sections(self) -> list[tuple[str, list[Row]]]:        # 🔵 PRD §5.3
        app = self.app
        sections: list[tuple[str, list[Row]]] = []
        sections.append(("Global", _global_bindings(app)))

        current = _resolve_current_pane(app)
        if current is not None:
            sections.append((f"Current pane: {current.id}", _bindings_of(current)))
            other_ids = [pid for pid in PANE_IDS if pid != current.id]
        else:
            sections.append(("Current pane: なし", []))
            other_ids = list(PANE_IDS)

        other_rows: list[Row] = []
        seen: set[tuple[str, str]] = set()
        for pid in other_ids:
            try:
                pane = app.query_one(f"#{pid}")
            except Exception:                                          # 🟡 widget 未マウント時の保険
                continue
            for row in _bindings_of(pane):
                k = (row[0], row[1])
                if k in seen:
                    continue
                seen.add(k)
                other_rows.append(row)
        sections.append(("Other", other_rows))
        return sections
```

```css
/* src/aidd_fv/commands/tui_app.tcss に追記 — PRD §5.4 */
HelpScreen {
    align: center middle;
}

HelpScreen > TabbedContent {
    width: 80%;
    height: 80%;
    background: $panel;
    border: thick $primary;
}

HelpScreen .help-section-heading {
    margin: 1 0 0 0;
    color: $accent;
    text-style: bold;
}

HelpScreen .help-row {
    height: 1;
}

HelpScreen .help-empty {
    color: $text-muted;
}
```

> 信号機:
> - `_collect_sections` の組み立て順 🔵 — PRD §5.3 で明示
> - `query_one(f"#{pid}")` の `Exception` ガード 🟡 — 起動直後の競合タイミング保険
> - CSS の `align: center middle` / `width:80% height:80%` 🔵 — PRD §5.4 で明示

## Test Strategy

`tests/test_help_screen.py` に統合テストを追加。`App.run_test()` で `TuiApp` を起動し、フォーカスを操作してから `?` を押す。

- [ ] **TC-03**: `?` 押下後、`#help-shortcuts-body` 直下の `Static.help-section-heading` 出現順が `["Global", "Current pane: <id>", "Other"]` の順序になっている（renderable のテキストで検証）
- [ ] **TC-04**: `app.set_focus(app.query_one("#view"))` してから `?` を押すと、Current pane セクションに `s` / `i` / `1` / `2` / `3` の行が現れ、それぞれの行テキストに `[隠し]` バッジが含まれる
- [ ] **TC-05**: `app.set_focus(app.query_one("#splitter-left"))` してから `?` を押すと、見出しに `Current pane: なし` が含まれ、Other セクションに 3ペイン全てのバインドが現れる
- [ ] **TC-06**: Global セクションのテキスト集合に `ctrl+s` (Save), `ctrl+a` (AI palette), `?` (Help) のキーが少なくとも含まれる
- [ ] **TC-07**: 描画された全 `Label` のテキストに `toggle_mode` / `set_inline` / `set_scope` のようなアクション名が含まれない（説明文と隠しバッジのみ）
- [ ] エッジケース: Current pane が判定された場合、その pane の bindings は Other セクションに重複出力されない
- [ ] CSS 検証（軽め）: `HelpScreen` がマウントされた状態で `app.query_one(HelpScreen)` のサイズが画面の概ね 80% になっている（厳密比較は env 差で flaky になるため、`> 50%` 程度のゆるい assertion で可）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss` — 末尾に追記する。既存セレクタとの重複に注意
  - `tests/test_ai_command_palette.py` — `ModalScreen` を `App.run_test()` で扱うテストパターン
  - `tests/test_diff_view_bindings.py` — DiffView の BINDINGS テスト例（フォーカスや binding 検証の書き方）
- 実装のヒント:
  - `on_mount` 内で `body.mount(...)` を順次呼ぶ。`mount_all([...])` でも良い
  - 行フォーマットは `f"  {key:<10}  {desc}{badge}"` で固定幅キー（PRD §5.2 の例に一致）
  - `_collect_sections` は `HelpScreen` のメソッドとして置く（テストからは `HelpScreen.on_mount` 経由で結果を検証）
- 注意事項:
  - **`(key, description)` の dedup** は Other セクション内のみ（Current と Other の間は「Current にあるものは Other に出さない」をペイン id の集合分割で自然達成）
  - `query_one(f"#{pid}")` が失敗する可能性は基本的にゼロだが、`right_visible=False` の起動時に `#right` がどう振る舞うか要確認。`#right` は `display=False` でも DOM には存在するので `query_one` は通る想定
  - DiffView の `Binding` は `("s", "toggle_mode", "side/inline", show=False)` のような4要素タプル＋kwarg 風の `Binding` インスタンスなので、002 の `_to_row` がこれを正しく扱えるか実機確認
  - 全タスク完了後: `uv run ruff check .` / `uv run ruff format --check .` / `uv run pytest` をグリーンに

## Files

- 変更: `src/aidd_fv/commands/widgets/help_screen.py` (タスク001/002で作成済みファイルに `on_mount` + `_collect_sections` 追加)
- 変更: `src/aidd_fv/commands/tui_app.tcss` (HelpScreen 用 CSS を末尾に追記)
- テスト: `tests/test_help_screen.py` (タスク001/002のテストファイルに統合テスト追加)
