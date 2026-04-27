---
id: "006"
title: "POC: Textual app teardown / GC で再現抑制検証"
status: done
priority: 3
dependencies: ["003"]
estimated_complexity: medium
---

# Task: POC: Textual app teardown / GC で再現抑制検証

## Goal

仮説 3/4 の検証として、Textual `Pilot` 終了直後に明示的 `app._shutdown()` 相当処理 + `gc.collect()` を挟み、`DirectoryTree.watch_path` 未 await 警告と SIGSEGV が同時に消えるかを確認する。

## Interfaces

```python
# 影響テスト 1 本に POC パッチを当てる（例: tests/test_tui_app_git_panel.py）
async with TuiApp(...).run_test() as pilot:
    ...
    # POC: 終了直前
    await pilot.app.action_quit()  # 🟡 既存 API
import gc
gc.collect()  # 🟡 強制 GC
```

> Phase C-008 で恒久化する場合は fixture 化を検討。POC 段階では 1 ファイルだけ手当て。

## Test Strategy

- [ ] パッチ適用後に該当ファイルを 5 回連続実行し SIGSEGV 発生有無を計測
- [ ] フルランに該当ファイルだけパッチした状態で 3 回実行し、SIGSEGV 発生数の変化を計測
- [ ] `coroutine 'DirectoryTree.watch_path' was never awaited` 警告が消えるかを確認
- [ ] 効果ありの場合 → 案E（teardown 強化）を Phase C に組み込む方針追加
- [ ] 効果なしの場合 → 仮説 3/4 を棄却し、案A+案C のみで進める

## Implementation Notes

- 参照すべき既存コード: `tests/test_tui_app_git_panel.py`, `src/aidd_fv/commands/tui_app.py`（`on_unmount`）
- 実装のヒント: 既存 `pilot.app.exit()` で十分なケースもある。Textual の `_shutdown` 直接呼びは内部 API なので避ける
- 注意事項: POC のため 1 ファイルへの介入のみ。完了後ロールバックし、結果のみレポートに残す

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/poc-app-teardown-2026-04-2X.md`
- 変更: 影響テストファイル 1 本（POC 後ロールバック）
- テスト: 該当ファイル単独実行
