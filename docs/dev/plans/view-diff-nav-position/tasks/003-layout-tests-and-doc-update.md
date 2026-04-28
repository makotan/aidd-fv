---
id: "003"
title: "レイアウト回帰テスト追記と docs/dev/context.md 更新"
status: done
priority: 3
dependencies: ["001"]
estimated_complexity: low
---

# Task: レイアウト回帰テスト追記と docs/dev/context.md 更新

## Goal

採用された案 (001 または 002) のレイアウト前提を保護する **位置関係の回帰テスト**を
1 ファイルにまとめ、`docs/dev/context.md` の TUI レイアウト節を最新化する。

## Interfaces

回帰テストの観点 (実装案を問わず共通):

```python
# tests/test_file_view_pane_layout.py (新規)

async def test_history_buttons_aligned_with_or_above_tabs() -> None:    # 🔵
    """🔵 履歴ボタンの Y 座標が View/Diff タブの Y 座標と同等
    (案1: 同じ行) または 1 行上 (案2: タイトル行) であること。
    "View/Diff の上の真ん中に独立した行" には絶対にならないこと。"""
    ...

async def test_history_buttons_right_aligned() -> None:                  # 🔵
    """🔵 #history-back の右端が #file-view-header の右端と
    実質一致すること (許容差 ≤ 2 セル)。"""
    ...
```

`docs/dev/context.md` の更新差分 (該当節):

```diff
 ## TUI レイアウトと右ペイン制御フロー 🔵
 ...
 - `#splitter-left` / `#splitter-right` はそれぞれ ...
+ - `FileViewPane` の履歴ナビゲーションボタン (◀/▶) は View/Diff タブ行の
+   右端に配置される (Plan: view-diff-nav-position)。タブの上の独立行には
+   ならない。フォールバック採用時はタブの 1 段上に
+   `#file-view-titlebar` (ファイル名 + ボタン) が来る。
```

> 信号機:
> - 回帰テスト追加: 🔵
> - context.md 追記: 🔵

## Test Strategy

- [ ] `tests/test_file_view_pane_layout.py` 内のテストが通る (採用案に応じて
      ボタン Y 座標の判定条件を 001 採用なら "同等"、002 採用なら "1 行上" に
      パラメタ化する)。
- [ ] 既存テストスイート全体が通る (`uv run pytest`)。
- [ ] `uv run ruff check .` / `uv run ruff format --check .` が通る。

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_file_view_pane_history_buttons.py` (Pilot を使った同等の構造テスト)
  - `docs/dev/context.md:118-170` (TUI レイアウト節)
- 実装のヒント:
  - Pilot 経由で `widget.region.y` / `region.x` / `region.width` が取れる。
    描画後の座標で位置関係を assert する。
  - 採用案によって期待値が変わるため、テスト関数を 1 本にまとめてフラグ
    (例: `_USE_TITLEBAR_ROW = False` モジュール定数) で切替するか、案別の
    test 関数を 2 本書いて片方を `pytest.skip` する。
- 注意事項:
  - 001 を採用したまま終わるのが既定路線なので、`_USE_TITLEBAR_ROW = False`
    で start し、002 採用時のみ True に書き換える。
  - context.md の更新は 1-2 行追記のみ。既存節の表現を壊さない。

## Files

- 新規: `tests/test_file_view_pane_layout.py`
- 変更: `docs/dev/context.md`
