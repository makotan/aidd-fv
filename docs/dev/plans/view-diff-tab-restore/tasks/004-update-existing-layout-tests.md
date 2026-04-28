---
id: "004"
title: "test_file_view_pane_layout.py を案 A 構成向けに更新"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: test_file_view_pane_layout.py を案 A 構成向けに更新

## Goal

`tests/test_file_view_pane_layout.py` の docstring と assertion を Horizontal 兄弟構成 (案 A) に追従させ、「タブと履歴ボタンは同じ Y 行で **横に隣接** している」ことを正しく表現する。中央寄せ独立行の退行検知という当初の意図 (`_USE_TITLEBAR_ROW`) は維持する。

## Interfaces

```python
# tests/test_file_view_pane_layout.py — 更新後イメージ

# 🔵 案 A (view-diff-tab-restore): ボタンはタブと同じ行に **横並び** で配置される。
# "View/Diff の上の独立した中央寄せ行" にはならないこと。
_USE_TITLEBAR_ROW = False

async def test_history_buttons_aligned_with_or_above_tabs(tmp_path: Path) -> None:
    """🔵 履歴ボタンの Y 座標が View/Diff タブの Y 座標と同じ (案 A) または
    1 行上 (フォールバック案) であること。中央寄せ独立行は不可。"""
    # ... 既存の Y 比較 (abs(diff) <= 2) はそのまま ...
    # 🔵 追加: ボタンが Tabs widget の右側に位置する (X 軸で重ならない)
    tabs_widget = tabs.query_one(Tabs)
    assert back.region.x >= tabs_widget.region.x + tabs_widget.region.width - 1, (
        f"history-back ({back.region.x}) should be to the right of "
        f"Tabs widget end ({tabs_widget.region.x + tabs_widget.region.width})"
    )

async def test_history_buttons_right_aligned(tmp_path: Path) -> None: ...
    # 🔵 既存ロジックそのまま (gap <= 4 が案 A でも満たされる)
```

## Test Strategy

- [ ] `test_history_buttons_aligned_with_or_above_tabs` の Y 重なり assertion (`abs(diff) <= 2`) が案 A 構成下で Green
- [ ] 同テストに「ボタンが Tabs widget の右側にある」追加 assertion を入れて X 軸での非重複も担保
- [ ] `test_history_buttons_right_aligned` の `0 <= gap <= 4` 範囲が Horizontal 構成でも維持される
- [ ] docstring の「第1案 (タスク 001)」「第2案 (タスク 002 フォールバック)」記述を「案 A (view-diff-tab-restore)」「案 C フォールバック (titlebar 行)」に更新
- [ ] エッジケース: `_USE_TITLEBAR_ROW = True` 切替時の `assert diff < 0` ロジックは維持 (将来のフォールバック余地を残す)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_file_view_pane_layout.py:1-83` (全体)
  - `tests/test_file_view_pane_tabs_visible.py` (Task 001 で導入する Tabs widget の取得方法)
- 実装のヒント:
  - `from textual.widgets import Tabs` を追加 import する (既存は Button / TabbedContent のみ)
  - `tabs.query_one(Tabs)` で TabbedContent 内部の Tabs widget を取得し、その region で右端を判定
- 注意事項:
  - assertion を厳しくしすぎると実セル幅 (Tabs 内部の padding 等) で揺れるため、許容値 ±1〜2 セル程度の余裕を持たせる
  - `xdist_group("textual_tui_app_e")` の宣言は既存通り維持

## Files

- 新規: なし
- 変更: `tests/test_file_view_pane_layout.py`
- テスト: 自身が更新対象テスト
