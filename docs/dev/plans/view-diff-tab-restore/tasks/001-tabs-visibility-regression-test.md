---
id: "001"
title: "View/Diff タブの可視性レグレッションテストを追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: View/Diff タブの可視性レグレッションテストを追加

## Goal

`FileViewPane` をマウントした状態でタブ見出し (View / Diff) が可視領域に存在し、`#history-buttons` と画面上で重ならないことを保証する pilot テストを追加する。実装前は **Red** で fail し、Task 002+003 完了後に **Green** に転じることで退行検知の網になる。

## Interfaces

```python
# tests/test_file_view_pane_tabs_visible.py
import pytest
from textual.widgets import Button, TabbedContent, Tabs  # 🔵 Textual 公開 API
from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")  # 🔵 既存運用ルール

async def test_tabs_widget_is_visible(tmp_path: Path) -> None: ...      # 🔵 Tabs.region.width >= 8
async def test_tabs_and_history_do_not_overlap(tmp_path: Path) -> None: ...  # 🔵 X 軸の領域非重複
async def test_view_and_diff_tab_panes_exist(tmp_path: Path) -> None: ...    # 🔵 id 存在チェック
```

## Test Strategy

- [ ] `FileViewPane` をマウントすると `#tabs` 内の `Tabs` widget が `region.width >= 8` セル取得できる (View / Diff のラベル合計幅以上)
- [ ] `Tabs` widget の region と `#history-back` / `#history-forward` の region が **X 軸で重ならない** (案 A 採用後): `tabs.region.x + tabs.region.width <= back.region.x` を assert
- [ ] `#tabs` 内に `view-tab` と `diff-tab` の `TabPane` がそれぞれ存在する (構造的退行の検知)
- [ ] `Tabs` widget の `region.height >= 1` (高さがゼロに潰れていないこと)
- [ ] エッジケース: `app.run_test()` 起動直後の `pilot.pause()` 後 1 frame で計測 (mount race 回避)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_file_view_pane_layout.py:28-83` (region 計測パターン)
  - `tests/test_file_view_pane_history_buttons.py:228-255` (TabbedContent.region 取得パターン)
- 実装のヒント:
  - `pane.query_one("#tabs", TabbedContent)` 経由で TabbedContent を取り、その内部の `Tabs` widget は `tabs.query_one(Tabs)` で取得 (Textual 0.x 系の TabbedContent は内部に Tabs widget を持つ)
  - `pilot.app.query_one(FileViewPane)` で pane を取得
- 注意事項:
  - 本タスク完了時点では **Red になることが期待値**。CI で fail させないために、テストファイル先頭に `pytest.mark.skip` を一時的に付けるのではなく、Task 002/003 と同 PR / 同 dev-run スコープで実装することで Red 期間を最小化する。
  - `xdist_group("textual_tui_app_e")` を必ず宣言する (`.claude/rules/pytest.md` の運用ルール準拠)。

## Files

- 新規: `tests/test_file_view_pane_tabs_visible.py`
- 変更: なし
- テスト: 上記新規ファイル
