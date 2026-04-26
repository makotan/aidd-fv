---
id: "005"
title: "TuiApp に Splitter 配置と起動時 config 読み込みを統合"
status: done
priority: 2
dependencies: ["003", "004"]
estimated_complexity: medium
---

# Task: TuiApp に Splitter 配置と起動時 config 読み込みを統合

## Goal

`compose` の `Horizontal` 内に 2 つの `Splitter` を挿入し、`on_mount` で `load_config()` を呼んで `#tree` / `#right` の `styles.width` に反映する。設定ファイル不在時は `compute_initial_widths` で比率配分、破損時は警告を AIChatPanel に表示する。tcss に Splitter スタイルを追加する。

## Interfaces

`TuiApp` に追加するフィールド・メソッド:

```python
class TuiApp(App[None]):
    # 既存フィールドに追加
    # _save_timer / _pending_config は 006 で追加（本タスクは on_mount のみ）

    def compose(self) -> ComposeResult:                       # 🔵 修正
        yield Header()
        with Horizontal():
            yield _ExplorerTree(..., id="tree")
            yield Splitter(                                   # 🔵 新規
                target_id="tree",
                min_width=MIN_TREE_WIDTH,
                max_width_fn=self._max_tree_w,
                sign=+1,
                id="splitter-left",
            )
            yield FileViewPane(..., id="view")
            yield Splitter(                                   # 🔵 新規
                target_id="right",
                min_width=MIN_RIGHT_WIDTH,
                max_width_fn=self._max_right_w,
                sign=-1,
                id="splitter-right",
            )
            with Vertical(id="right"):
                yield GitInfoPanel(..., id="git")
                yield AIChatPanel(agent=self._agent, id="ai")
        yield Footer()

    def on_mount(self) -> None:                               # 🔵 新規
        cfg, warnings = load_config()
        terminal_w = self.size.width
        if cfg.tree_width is None or cfg.right_width is None:
            tree_w, _view_w, right_w = compute_initial_widths(terminal_w)
        else:
            tree_w, right_w = clamp_widths(
                cfg.tree_width, cfg.right_width, terminal_w
            )
        self.query_one("#tree").styles.width = tree_w
        self.query_one("#right").styles.width = right_w
        if warnings:
            self._notify_error("; ".join(warnings))

    def _max_tree_w(self) -> int:                             # 🔵 Splitter に渡す callable
        right_w = self.query_one("#right").size.width
        return self.size.width - MIN_VIEW_WIDTH - right_w

    def _max_right_w(self) -> int:                            # 🔵 同上
        tree_w = self.query_one("#tree").size.width
        return self.size.width - MIN_VIEW_WIDTH - tree_w
```

`tui_app.tcss` に追加:

```css
/* 🔵 Splitter スタイル（Splitter.DEFAULT_CSS でも可だが、テーマ統一のためここで上書き） */
Splitter { width: 1; background: $primary 30%; }
Splitter:hover { background: $primary 80%; }
```

> 🔵 `#tree` / `#right` の固定 width は 001 で削除済み。本タスクで `styles.width` を Python から動的注入する。`#view` の `width: 1fr` は維持（残余拡大の役割）。

## Test Strategy

`tests/test_tui_app_layout.py` を拡張（または新規 `tests/test_tui_app_pane_size.py` を作成）。Pilot を使う。

- [ ] config 不在で起動した場合、`#tree.size.width` が `compute_initial_widths(terminal_w)[0]` と一致する（`monkeypatch` で `XDG_CONFIG_HOME` を空 tmp_path に向ける）
- [ ] config 不在で起動した場合、`#right.size.width` が `compute_initial_widths(terminal_w)[2]` と一致する
- [ ] 有効な config（`tree_width=50, right_width=20`）で起動すると `#tree.styles.width == 50`、`#right.styles.width == 20`
- [ ] 破損 config（不正 YAML をファイルに直書き）で起動すると AIChatPanel に警告メッセージが含まれる（`_append_error` 経由 → RichLog 内容を grep）
- [ ] 端末幅が極端に狭い時 (`size.width=30` 等)、`clamp_widths` 経由で view 下限 20 が維持される（直接的には `#tree.styles.width + #right.styles.width <= terminal_w - MIN_VIEW_WIDTH`）
- [ ] `#splitter-left` と `#splitter-right` が DOM に存在する（`pilot.app.query_one("#splitter-left")` が成功）
- [ ] `_max_tree_w()` が `terminal_w - MIN_VIEW_WIDTH - right.size.width` を返す（unit）
- [ ] `_max_right_w()` が `terminal_w - MIN_VIEW_WIDTH - tree.size.width` を返す（unit）

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py`（既存の `compose`, `_notify_error`）
  - `tests/test_tui_app_layout.py`（既存の Pilot ベーステスト）
  - PRD §5.5（擬似コード）, §5.6（CSS 変更点）
- 実装のヒント:
  - import 追加: `from agent_tsumiki.services.config import (AppConfig, MIN_TREE_WIDTH, MIN_RIGHT_WIDTH, MIN_VIEW_WIDTH, clamp_widths, compute_initial_widths, load_config)` および `from agent_tsumiki.commands.widgets.splitter import Splitter`
  - `_notify_error` は既存実装を再利用（304-273 行）。AIChatPanel が無い時は bell にフォールバックする
  - `query_one("#tree").styles.width = tree_w` の代入は Textual の inline style 設定。次の reflow で反映される
  - Pilot テストでは `async with TuiApp(...).run_test() as pilot:` → `await pilot.pause()` で mount 完了を待つ
- 注意事項:
  - 006 で追加する `on_splitter_resized` / `on_unmount` / `_save_timer` / `_pending_config` は本タスクでは触らない
  - 既存の `tests/test_tui_app_*.py` で `compose` のサイズ変更が regression を引き起こす可能性があるので、テスト全件 green を確認

## Files

- 変更: `src/agent_tsumiki/commands/tui_app.py`（compose / on_mount / _max_*_w 追加）
- 変更: `src/agent_tsumiki/commands/tui_app.tcss`（Splitter スタイル追加）
- テスト: `tests/test_tui_app_layout.py`（拡張）または新規 `tests/test_tui_app_pane_size.py`
