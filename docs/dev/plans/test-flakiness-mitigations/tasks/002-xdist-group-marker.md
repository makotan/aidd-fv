---
id: "002"
title: "xdist_group マーカーで Textual 系テストを手動分散"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: xdist_group マーカーで Textual 系テストを手動分散

## Goal

`--dist=loadfile` から `--dist=loadgroup` に切り替え、Textual 系（特に `test_tui_app_*`）を `@pytest.mark.xdist_group(...)` で複数 group に手動分散させて gw11 累積パターンを断ち切る。

## Interfaces

```python
# 各 Textual テストファイル先頭に付与する pytestmark
# tests/test_tui_app_e2e.py
import pytest
pytestmark = pytest.mark.xdist_group("textual_tui_app_a")  # 🟡 group 名は意図的にバラけさせる

# tests/test_tui_app_perf.py
pytestmark = pytest.mark.xdist_group("textual_tui_app_b")  # 🟡

# tests/test_tui_app_git_panel.py
pytestmark = pytest.mark.xdist_group("textual_tui_app_c")  # 🟡

# tests/test_tui_app_layout.py / pane_persistence / pane_size / toggle / toggle_e2e
pytestmark = pytest.mark.xdist_group("textual_tui_app_d")  # 🟡 (複数ファイル同 group も可)

# Pilot を使うがそれ以外
# tests/test_diff_view_e2e.py / test_help_screen_e2e.py / test_vscode_like_file_view_e2e.py
pytestmark = pytest.mark.xdist_group("textual_pilot_e")  # 🟡
```

```toml
# pyproject.toml
[tool.pytest.ini_options]
markers = [
    "perf: ...",  # 既存
    "xdist_group: 同一 group のテストを同一 worker に固定する手動分散ヒント",  # 🔵 追加
]
```

> 信号機: マーカー文字列の規約は 🟡（PoC）。group 数は実測しながら 4〜6 程度で調整する。

## Test Strategy

- [ ] `uv run pytest --collect-only -n auto --dist=loadgroup` が成功する
- [ ] 各 group がほぼ均等に worker に割り当てられる（worker ログで確認、最大 group のテスト数 < 全体の 30%）
- [ ] フルラン `uv run pytest -n auto --dist=loadgroup -p no:cacheprovider` が 1 ラン pass する
- [ ] gw11 (= 12 番目の worker) に Textual テストが集中しない（worker 別 SIGSEGV 件数が均等化）
- [ ] フルラン所要時間が baseline (xdist loadfile で 約 27s) から大きく悪化しない (+30% 以内)

### 検証コマンド

```bash
uv run pytest -n auto --dist=loadgroup -p no:cacheprovider --tb=line 2>&1 | tee \
  docs/dev/plans/test-flakiness-mitigations/reports/loadgroup-verify-$(date +%Y-%m-%d).log
```

## Abort criteria

- フルラン所要時間が xdist baseline (27s) + 50% (≈ 41s) を超えたらリバート
- SIGSEGV 件数が baseline 最悪値 (8) を超えたらリバート
- worker collection でエラーが発生したら、`--dist=loadfile` に戻して group 設計を見直す

## Implementation Notes

- 参照すべき既存コード: `docs/dev/notes/pytest-xdist-policy.md` (旧 Plan 021 で作成)
- 実装のヒント:
  - group 名はファイル単位ではなく、Textual 系の負荷分散単位で 4〜6 個を割り当てる
  - 重い順 (旧 Plan で SIGSEGV 多発): `test_tui_app_e2e`, `test_tui_app_git_panel`, `test_tui_app_perf`, `test_tui_app_tree_git_wiring`, `test_tui_tree_git_color`, `test_vscode_like_file_view_e2e` を **別 group** に振る
  - ファイル全体に group を付ける場合は `pytestmark = pytest.mark.xdist_group("...")` をモジュールトップで宣言（個別関数より保守容易）
  - `--dist=loadgroup` の挙動: `xdist_group` マーカーが付いた item は同一 worker、未指定の item は通常分散される (要 dox 確認)
- 注意事項:
  - `addopts` に `-n auto --dist=loadgroup` を追加するかは慎重に判断。**運用ノート (`pytest-xdist-policy.md`) でコマンドラインに明示する方針** を維持し、`addopts` は変更しないことを推奨

## Files

- 新規: なし
- 変更:
  - `pyproject.toml` (markers 追加のみ)
  - Textual 系テストファイル (`tests/test_tui_app_*.py`, `tests/test_*_e2e.py` の一部) に `pytestmark` 行を追加
  - `docs/dev/notes/pytest-xdist-policy.md` (運用ガイド更新)
- テスト: なし (テスト本体の振る舞いは変えない)
