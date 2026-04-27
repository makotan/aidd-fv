---
id: "005"
title: "[PoC] pytest-asyncio loop scope = session で thread/loop 累積を検証"
status: pending
priority: 4
dependencies: ["004"]
estimated_complexity: medium
---

# Task: [PoC] pytest-asyncio loop scope = session で thread/loop 累積を検証

## Goal

004 で Tier 1 未達と判定された場合に実施する PoC。`asyncio_default_fixture_loop_scope = "session"` に切り替えて、function 単位で event loop / thread を破棄せず session で 1 つにまとめることで、H5 仮説 (asyncio loop / thread 累積) を直接検証する。

> **本タスクは 004 の判定結果次第でスキップ可能** (Tier 1 達成時)。

## Interfaces

```toml
# pyproject.toml
[tool.pytest.ini_options]
# asyncio_default_fixture_loop_scope = "function"  # 🔵 現状
asyncio_default_fixture_loop_scope = "session"     # 🟡 PoC: session 単位で loop を共有
```

```python
# 影響を受ける可能性のあるテスト
# Pilot を使う Textual テスト全般 (約 20 ファイル)
# Each test using `async def test_...` or `await app.run_test()`
```

> 信号機: session scope への切り替えは Textual Pilot との互換性が未検証 (🟡)。テストフックがリークするケースが出る可能性あり。

## Test Strategy

- [ ] `pyproject.toml` を `session` に変更
- [ ] `uv run pytest -n auto --dist=loadgroup -p no:cacheprovider --tb=short` でフルラン 1 回実行 (sanity check)
- [ ] Textual Pilot 系テストが pass する (`test_tui_app_e2e.py`, `test_help_screen_e2e.py` 等)
- [ ] `test_tui_app_perf.py` の perf 系テストが pass する (`-m perf` で別途確認)
- [ ] フルラン × 3 で SIGSEGV 件数が 004 baseline を有意に下回る (3 ラン平均 SIGSEGV ≤ 1)
- [ ] **副作用検証**: function scope で隔離されていた fixture が漏れて他テストに影響しないか
  - 具体的に怪しいテスト: `test_tui_ai_context.py`, `test_help_screen_save.py` (永続化系)

### 判定基準

| 結果 | 判断 |
|------|------|
| SIGSEGV 平均 ≤ 1 かつ pass 数 baseline 維持 | 採用 → 004 の判定に組み込んで Tier 1/2 再判定 |
| SIGSEGV 改善せず or テスト失敗増加 | リバートして 006 に進む |
| Pilot 系テストが session scope で起動不能 | 即時リバート、PoC 失敗として記録 |

## Abort criteria

- フルラン collection でエラーが発生したら即時リバート
- failed + errors の合計が baseline (4 + 19) + 5 を超えたらリバート
- session scope による副作用 (fixture リーク等) で 5 件以上の新規失敗が出たらリバート

## Implementation Notes

- 参照すべき既存コード:
  - `pyproject.toml` (現在の `asyncio_default_fixture_loop_scope = "function"` 設定)
  - 旧 Plan の検討メモ: `docs/dev/plans/pytest-subprocess-flakiness/plan.md` (H5 仮説)
- 実装のヒント:
  - `function` → `session` の変更は 1 行修正で済むが、Textual Pilot は通常 function 単位で `app.run_test()` するため、Pilot 内部の loop 取得が壊れる可能性に注意
  - 失敗時は速やかにリバートし、原因をレポートに残す
  - `pytest-asyncio` 1.3.0 (現行) の挙動を確認: `loop_scope="session"` は fixture スコープ指定であり、test 関数のスコープは `@pytest.mark.asyncio(loop_scope=...)` で個別指定される
- 注意事項:
  - PoC タスクのため、結果が出た時点で **採用 or リバート** を決定する。中途半端な状態で Plan を残さない
  - リバート判断は `reports/asyncio-session-poc-YYYY-MM-DD.md` に明記する

## Files

- 新規: `docs/dev/plans/test-flakiness-mitigations/reports/asyncio-session-poc-YYYY-MM-DD.md`
- 変更: `pyproject.toml` (1 行変更、PoC 失敗時はリバート)
- テスト: なし

## 2026-04-27 スキップ注記

Phase A (Task 001〜004) で **Tier 1 達成** (SIGSEGV 0 × 3 連続ラン) のため
本 PoC は**未実施**。`status: pending` のままだが運用上は不要。
詳細は [`../reports/rca-final-2026-04-27.md`](../reports/rca-final-2026-04-27.md) と
[`../plan.md`](../plan.md) 冒頭の Plan クローズヘッダを参照。
Tier 1 が再度悪化した場合に本 PoC の実施を再検討する。
