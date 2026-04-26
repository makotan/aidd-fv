---
id: "002"
title: "BINDINGS 集約ヘルパー（純関数群）"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: BINDINGS 集約ヘルパー（純関数群）

## Goal

`HelpScreen` から呼び出す BINDINGS 列挙の純関数群を `help_screen.py` 内に実装する。`Binding` インスタンスとタプルの両方を吸収する正規化レイヤーを1箇所に集約し、Textual のバージョン揺れに耐える。UI には触らず、関数単体で完全にユニットテスト可能にする。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py（モジュールレベル関数）
from textual.app import App
from textual.binding import Binding
from textual.widget import Widget

# Row = (key, description, hidden)
Row = tuple[str, str, bool]


def _to_row(b: Binding | tuple) -> Row:
    """Binding | (key, action, description, ...) を (key, description, hidden) に正規化。"""
    # 🟡 Textual バージョン依存ポイント。ここだけ修正で他は影響しないようにする
    ...


def _bindings_of(widget: Widget) -> list[Row]:
    """widget 自身および全子孫の BINDINGS を平坦化。(key, description) で dedup。"""
    # 🔵 walk_children(with_self=True) で再帰列挙
    # 🟡 重複防御として (key, description) で seen set
    ...


def _global_bindings(app: App) -> list[Row]:
    """App クラス（型レベル）の BINDINGS を列挙。インスタンス側の動的追加は対象外。"""
    # 🔵 PRD §5.3
    ...


def _resolve_current_pane(app: App) -> Widget | None:
    """focused widget の祖先を辿り、最初に id ∈ PANE_IDS の widget を返す。"""
    # 🔵 PRD F-05/F-06
    # focused が None / Splitter 配下 / どの祖先も該当しない → None を返す
    ...
```

> 信号機:
> - `_to_row` 🟡 — `Binding` の属性名（`.key`, `.description`, `.action`, `.show`）はバージョン揺れあり。`hasattr` でガード
> - `_bindings_of` の `walk_children(with_self=True)` 🟡 — API 名揺れ可能性。本関数内に局所化
> - `_resolve_current_pane` 🔵 — `Widget.ancestors` は既存実績ある属性

## Test Strategy

`tests/test_help_screen.py` に単体テストを追加（または `tests/test_help_screen_helpers.py` で分離してもよい）。Textual の `App` 起動が不要な純関数テストを優先する。

- [ ] `_to_row(Binding("?", "show_help", "Help"))` が `("?", "Help", False)` を返す
- [ ] `_to_row(Binding("s", "toggle_mode", "side/inline", show=False))` の hidden が `True`
- [ ] `_to_row(("escape", "dismiss", "Close"))` のタプル形式入力で `("escape", "Close", False)` が返る（show 省略時は表示扱い = `hidden=False`）
- [ ] `_to_row(Binding("k", "act", ""))` のように description が空の場合、空文字または action 名のフォールバックで Row が成立する（PRD §5.2 のコメントに従う）
- [ ] `_bindings_of(widget)` が widget 自身および子孫の BINDINGS を全て含む（`App.run_test()` で `#view` を渡し、DiffView の `s/i/1/2/3` 5件が含まれることを検証）
- [ ] `_bindings_of` が同じ `(key, description)` を重複返ししない
- [ ] `_global_bindings(app)` が `TuiApp.BINDINGS` の全件（現状7件 + `?` で計8件）を返す
- [ ] `_resolve_current_pane(app)` が `#view` 配下の widget をフォーカスした場合に `#view` を返す
- [ ] `_resolve_current_pane(app)` が `app.set_focus(None)` 状態で `None` を返す
- [ ] `_resolve_current_pane(app)` が `#splitter-left` をフォーカスした場合に `None` を返す（PANE_IDS に含まれないため）
- [ ] エッジケース: 子を持たない widget を `_bindings_of` に渡すと、その widget 自身の BINDINGS のみ（または空）が返る

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:66-74` — Global BINDINGS の現行内容
  - `src/aidd_fv/commands/widgets/diff_view.py:140-145` — `show=False` を使ったタプル風 `Binding` 5件（テスト対象として最適）
  - `src/aidd_fv/commands/widgets/ai_command_palette.py:41-43` — タプル形式 BINDINGS の例
- 実装のヒント:
  - `_to_row` の正規化はざっくり次の方針:
    1. `hasattr(b, "key")` なら `Binding` インスタンス → 各属性をそのまま読む
    2. そうでなければタプル → `Binding(*b)` で作り直してから読む
    3. `description` が空なら `action` 名へフォールバック（PRD §5.2）
    4. `hidden = not bool(getattr(binding, "show", True))`
  - `_bindings_of` の dedup は `seen: set[tuple[str, str]] = set()` を持つだけで十分
  - `walk_children(with_self=True)` は `Widget` に存在する標準 API（実装時に存在確認）
- 注意事項:
  - `App` クラスの `BINDINGS` を `getattr(type(app), "BINDINGS", [])` で取る（インスタンス側に動的追加されたものは今回スコープ外）
  - これらの関数は **モジュールレベル** に置く（`HelpScreen` の `staticmethod` ではなく）。テストしやすさと再利用性のため

## Files

- 変更: `src/aidd_fv/commands/widgets/help_screen.py` (タスク001で作成済みのファイルに追記)
- テスト: `tests/test_help_screen.py` (タスク001のテストファイルに追記、または `tests/test_help_screen_helpers.py` を新設)
