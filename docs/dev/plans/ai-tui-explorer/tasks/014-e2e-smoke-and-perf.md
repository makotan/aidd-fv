---
id: "014"
title: "統合スモーク + パフォーマンス計測"
status: done
priority: 3
dependencies: ["008", "009", "010", "011", "012"]
estimated_complexity: medium
---

# Task: 統合スモーク + パフォーマンス計測

## Goal

End-to-end の主要フロー（起動 → ファイル選択 → 編集 → 保存 → Diff 表示 → AI 質問）を Pilot で 1 シナリオ通し、最後に 100KB ファイル選択の応答時間が 100ms 以内（NFR-001 の代理指標）であることを `time.perf_counter` で計測する。

## Interfaces

```python
# tests/test_tui_app_e2e.py（要点）
import pytest

from agent_tsumiki.commands.tui_app import TuiApp


@pytest.mark.asyncio
async def test_full_flow_with_fake_agent(tmp_git_repo, fake_ai_agent):  # 🔵
    app = TuiApp(
        root_path=tmp_git_repo,
        agent=fake_ai_agent,
        show_hidden=False,
    )
    async with app.run_test() as pilot:
        # 1. ツリー選択（DirectoryTree から最初のファイルを選択）
        ...
        # 2. View タブで内容反映
        ...
        # 3. 編集 + Ctrl+S 保存
        ...
        # 4. GitInfoPanel が更新される
        ...
        # 5. Diff タブ切替で +/- 行表示
        ...
        # 6. Ctrl+A → 「diff 説明」選択 → fake agent.chat 呼出 + RichLog 反映
        ...


@pytest.mark.asyncio
async def test_full_flow_no_ai(tmp_git_repo):                  # 🔵 FR-202 / AC-020
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        # AI 以外の 5 ステップが動くことを確認
        ...
```

```python
# tests/test_tui_app_perf.py（要点）
import time
from pathlib import Path

import pytest

from agent_tsumiki.commands.tui_app import TuiApp


@pytest.mark.asyncio
async def test_file_load_under_100ms(tmp_git_repo):            # 🟡 NFR-001
    target = tmp_git_repo / "big.py"
    target.write_text("x = 1\n" * 20_000, encoding="utf-8")    # ~100KB

    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        ...
        start = time.perf_counter()
        # FileViewPane.load_file(target) を直接 or イベント経由で呼ぶ
        ...
        elapsed = (time.perf_counter() - start) * 1000  # ms
        assert elapsed < 100, f"load took {elapsed:.1f}ms (>100ms)"
```

## Test Strategy

- [ ] git fixture（`tmp_git_repo`）にコミット 1 個 + 変更ファイル 1 個ある状態で、E2E シナリオが通る
- [ ] AI 無効モード（`agent=None`）で AI 以外の 5 ステップが通る
- [ ] AI ありモードで「diff 説明」プリセットを実行 → fake agent.chat の呼出引数に diff_context が渡る + RichLog に応答行
- [ ] 100KB ファイルの `FileViewPane.load_file` が 100ms 以内で完了（perf_counter 計測）
- [ ] 2MB ぴったりのファイル（境界値）でも load 成功
- [ ] AI 呼出中（`time.sleep(0.5)` する fake agent）でも DirectoryTree のキー操作が反応
- [ ] 起動から最初の `agent.chat` 完了まで 5 秒以内（NFR-303 の sanity check、🟡）

## Implementation Notes

- `tmp_git_repo` fixture は TASK-002 の `tests/conftest.py` を再利用。コミット済 + 変更ファイルありの状態を作るヘルパを追加する。
- `fake_ai_agent` は `AIAgent` Protocol を満たす最小実装で、`history` リストに ChatTurn を append しながら固定文字列を返す。
- パフォーマンステストは GitHub Actions のランナーで揺らぐ可能性があるので、閾値 100ms はローカル基準。CI で fail する場合は 200ms 等に緩める or `@pytest.mark.perf` でデフォルト skip にする選択肢を残す（🟡）。
- E2E シナリオの細部（query_one でどの widget を取るか、`pilot.click` / `pilot.press` の順序）は実装後に微調整。本タスクの目的は「主要フローが連動する」ことの 1 本通しと perf の 1 本。
- 既存の TASK-008..TASK-012 のユニット/widget テストと重複しすぎないよう、E2E は連結部の検証に絞る。

## Files

- 新規: `tests/test_tui_app_e2e.py`
- 新規: `tests/test_tui_app_perf.py`
- 変更: `tests/conftest.py`（必要に応じて fixture 追加）

## 関連要件

- FR-002, FR-101, FR-102, FR-107, FR-108, FR-202
- NFR-001, NFR-002, NFR-201, NFR-303
- AC-005, AC-013, AC-017, AC-018, AC-026, AC-027
