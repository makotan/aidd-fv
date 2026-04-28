---
id: "013"
title: "tests/test_pane_collapse_e2e.py で Pilot E2E シナリオを追加"
status: done
priority: 3
dependencies: ["010", "011"]
estimated_complexity: high
---

# Task: tests/test_pane_collapse_e2e.py で Pilot E2E シナリオを追加

## Goal

Textual Pilot を使い、ボタンクリック / F9・F10 / Splitter ドラッグ / 再起動復元 / Ctrl+B との整合性 をエンドツーエンドで検証する。

## Interfaces

```python
# tests/test_pane_collapse_e2e.py
import pytest

@pytest.mark.asyncio
async def test_button_click_collapses_git_pane(): ...

@pytest.mark.asyncio
async def test_f9_toggles_git_pane(): ...

@pytest.mark.asyncio
async def test_f10_toggles_ai_pane(): ...

@pytest.mark.asyncio
async def test_splitter_drag_changes_git_height(): ...

@pytest.mark.asyncio
async def test_drag_on_button_does_not_resize(): ...

@pytest.mark.asyncio
async def test_collapse_state_persisted_across_restart(tmp_path, monkeypatch): ...

@pytest.mark.asyncio
async def test_git_height_persisted_across_restart(tmp_path, monkeypatch): ...

@pytest.mark.asyncio
async def test_both_collapsed_yaml_corrected_on_load(tmp_path, monkeypatch): ...

@pytest.mark.asyncio
async def test_ctrl_b_hides_splitter_and_buttons_too(): ...

@pytest.mark.asyncio
async def test_mutual_exclusion_via_keyboard(): ...
```

> 信号機: 🔵 (PRD §7.3 E2E シナリオ準拠)

## Test Strategy

- [ ] アプリ起動 → `#splitter-vertical-right` が ` #right` 内に存在
- [ ] `#collapse-git` クリック → `#git` が `.collapsed` クラスを持ち高さ 3 行
- [ ] F9 押下 → `#git` の collapse トグル
- [ ] F10 押下 → `#ai` の collapse トグル + `#git` 展開 (mutual exclusion)
- [ ] `#splitter-vertical-right` を mouse_down → mouse_move(y=+5) → mouse_up で `#git.styles.height` が +5 増加
- [ ] `#collapse-git` ボタン上で mouse_down → mouse_move しても `#git.styles.height` が変化しない (Splitter drag 抑止)
- [ ] アプリ終了 → `XDG_CONFIG_HOME` を `tmp_path` にした再起動で `.collapsed` 状態が復元される
- [ ] `git_height: 12` を仕込んだ `config.yaml` で起動 → `#git.styles.height == 12`
- [ ] `git_collapsed: true, ai_collapsed: true` を仕込んで起動 → `ai_collapsed` が False に矯正されて起動
- [ ] `Ctrl+B` で `#right.display = False` → `#splitter-vertical-right` も親連動で非表示 → 再表示で `.collapsed` クラスが復元

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_toggle_e2e.py` (E2E パターンの参考)
  - `tests/test_tui_app_pane_persistence.py` (`tmp_path` + `monkeypatch.setenv("XDG_CONFIG_HOME", ...)` の永続化テスト)
- 実装のヒント:
  - `pilot.click("#collapse-git")` でボタンクリック
  - `pilot.press("f9")` で F-key
  - Splitter ドラッグは `pilot.mouse_down` / `mouse_move` / `mouse_up` (Pilot API) で構築。座標は `widget.region` から算出
  - debounce save の検証は `await pilot.pause(0.6)` で 500ms を超えて待ってから `config.yaml` を読む
  - 再起動シナリオは TuiApp を 2 回 `run_test` で起動し、間に YAML を共有する
- 注意事項:
  - PRD §7.4 パフォーマンステストは別途。本タスクは機能的な E2E のみカバー
  - Pilot のドラッグ系 API が手元の Textual バージョンで利用可能かを確認 (なければ `Splitter.Resized` メッセージ post で代替)

## Files

- 新規: `tests/test_pane_collapse_e2e.py`
