---
id: "005"
title: "test_tabbed_content_uses_full_view_pane_width を案 A 向けに緩和"
status: done
priority: 3
dependencies: ["003"]
estimated_complexity: low
---

# Task: test_tabbed_content_uses_full_view_pane_width を案 A 向けに緩和

## Goal

`tests/test_file_view_pane_history_buttons.py` の `test_tabbed_content_uses_full_view_pane_width` の厳密一致 assertion を「履歴ボタン分を除いた残り幅をタブが占有する」緩和版に書き換える。view-diff-full-width の元ポリシー (タブが `#view` 全幅) は案 A 採用で部分的に後退するため、退行ガードの基準値を実態に合わせる。

## Interfaces

```python
# tests/test_file_view_pane_history_buttons.py — 更新後イメージ

# 🔵 view-diff-tab-restore で導入: 履歴ボタンが TabbedContent の右側に
# 兄弟として並ぶため、Tabs の region.width は #view 全幅から
# history-buttons 分 (≤ 10 セル) を引いた残りを占有する。
_HISTORY_BUTTONS_MAX_WIDTH = 10

async def test_tabbed_content_uses_full_view_pane_width(tmp_path: Path) -> None:
    """🔵 view-diff-tab-restore: タブが履歴ボタン以外の領域を占有する。"""
    # ... pilot mount ...
    tabs = pane.query_one("#tabs", TabbedContent)
    history_buttons = pane.query_one("#history-buttons")
    view = pilot.app.query_one("#view")

    expected_min = view.size.width - _HISTORY_BUTTONS_MAX_WIDTH
    assert tabs.region.width >= expected_min, (
        f"#tabs width ({tabs.region.width}) should occupy view width "
        f"({view.size.width}) minus history-buttons (≤{_HISTORY_BUTTONS_MAX_WIDTH}), "
        f"expected ≥ {expected_min}"
    )
    assert history_buttons.region.width <= _HISTORY_BUTTONS_MAX_WIDTH, (
        f"#history-buttons width ({history_buttons.region.width}) should be ≤ "
        f"{_HISTORY_BUTTONS_MAX_WIDTH} cells"
    )
```

## Test Strategy

- [ ] 案 A 適用後 (Task 002+003 完了後) に当該テストが Green
- [ ] `#tabs.region.width` が `#view.size.width - 10` 以上であること
- [ ] `#history-buttons.region.width` が 10 セル以下であること (Button 3+3 + margin 1 + padding 2 ≈ 9)
- [ ] docstring を view-diff-full-width の旧ポリシーから view-diff-tab-restore の新ポリシーに更新
- [ ] エッジケース: ターミナル幅が極端に狭い (40 セル等) ケースでも assertion が意味を持つこと (`expected_min` が 30 で、Tabs が 30 以上を保つ)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_file_view_pane_history_buttons.py:228-255` (現状の厳密一致 assertion)
  - `docs/dev/plans/view-diff-full-width/` (旧プランの目的: 参考のみ、変更不要)
- 実装のヒント:
  - 既存の `tabs.region.width == view.size.width` を `>= view.size.width - _HISTORY_BUTTONS_MAX_WIDTH` に置き換え
  - 定数 `_HISTORY_BUTTONS_MAX_WIDTH = 10` をテストファイル冒頭に置く
- 注意事項:
  - 当該テストファイルの他のテスト (`test_history_buttons_*` 系) は本タスクのスコープ外。Task 004 と並列で進められる。
  - 緩和の理由を docstring とコメントに残し、将来「タブを再び 100% にしたい」となった際の影響範囲を辿れるようにする (履歴ボタンを overlay 化する別案を検討する場合の手がかり)

## Files

- 新規: なし
- 変更: `tests/test_file_view_pane_history_buttons.py`
- テスト: 自身が更新対象テスト
