---
id: "007"
title: "DiffView BINDINGS と action 実装 (s/i/1/2/3)"
status: done
priority: 2
dependencies: ["006"]
estimated_complexity: low
---

# Task: DiffView BINDINGS と action 実装

## Goal

`DiffView` に BINDINGS を宣言し、`s` でモードトグル、`i` で inline 固定、`1` / `2` / `3` で scope 切替する action を実装。Diff タブが focus されたときのみ key が反応するよう Widget スコープに閉じ込める。

## Interfaces

```python
# 🔵 PRD §FR-06 / §FR-07
BINDINGS: ClassVar[list[Binding]] = [
    Binding("s", "toggle_mode", "side/inline", show=False),
    Binding("i", "set_inline", "inline", show=False),
    Binding("1", "set_scope('unstaged')", "unstaged", show=False),
    Binding("2", "set_scope('staged')", "staged", show=False),
    Binding("3", "set_scope('head')", "head", show=False),
]

def action_toggle_mode(self) -> None: ...
# 🔵 mode が "side_by_side" → "inline" → "side_by_side" を切替

def action_set_inline(self) -> None: ...
# 🔵 mode = "inline" を設定

def action_set_scope(self, scope: str) -> None: ...
# 🔵 scope を unstaged/staged/head のいずれかに設定。不正値は無視
```

## Test Strategy

- [ ] `s` キー押下 (Pilot) で `mode` が `side_by_side` ⇄ `inline` トグル
- [ ] `i` キー押下で `mode == "inline"` (既に inline でも変化なし)
- [ ] `1` キー押下で `scope == "unstaged"`
- [ ] `2` キー押下で `scope == "staged"`
- [ ] `3` キー押下で `scope == "head"`
- [ ] DiffView が **non-focused** (View タブ表示中) のとき `1` 押下しても scope は変わらない
- [ ] `action_set_scope("invalid")` 直接呼出は raise せず scope も変わらない (バリデーション)
- [ ] action 後に `refresh_diff()` 経由で `git.get_diff` か `renderer.render_*` の呼出 count が増える

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py` 等の `BINDINGS` 利用例
- 実装のヒント:
  - `Binding` は `from textual.binding import Binding` で import
  - `action_set_scope(scope: str)` は内部で `if scope not in ("unstaged", "staged", "head"): return` でガード後 `self.scope = scope` を代入 → `watch_scope` が走る
  - Pilot テストでは `await pilot.click("#diff-view")` などで focus を当ててから `await pilot.press("s")`
- 注意事項:
  - `BINDINGS` は Widget レベルで宣言するのでアプリ全体の global key とは衝突しない (DiffView focus 時のみ有効)
  - `s` のグローバルキーが既存 TuiApp 側に存在する場合は、Diff タブ focus 時は Widget 側を優先する Textual のデフォルト挙動に従う (要確認だが通常は問題なし)
  - `action_set_inline` は `mode` を直接 `"inline"` に設定。`watch_mode` で再描画される

## Files

- 変更: `src/aidd_fv/commands/widgets/diff_view.py` (BINDINGS と action を追加)
- テスト: `tests/test_diff_view_bindings.py`
