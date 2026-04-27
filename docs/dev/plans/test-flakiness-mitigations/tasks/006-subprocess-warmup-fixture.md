---
id: "006"
title: "[PoC] subprocess の事前 warm-up fixture で fork タイミングを制御"
status: pending
priority: 4
dependencies: ["004"]
estimated_complexity: low
---

# Task: [PoC] subprocess の事前 warm-up fixture で fork タイミングを制御

## Goal

004 で Tier 1 未達のときに実施する PoC。session-scoped fixture で `git --version` 等を **worker 起動直後 (thread 未生成状態)** に 1 度だけ実行し、fork-after-thread の発火タイミングを制御する。H4 仮説 (fork-after-thread) を直接抑制する施策。

> **本タスクは 004 の判定結果次第でスキップ可能** (Tier 1 達成時)。**005 と並行実施可** (どちらが効くか分離評価したい場合は別 worker で実行)。

## Interfaces

```python
# tests/conftest.py に追記
import subprocess

@pytest.fixture(scope="session", autouse=True)
def _subprocess_warmup() -> None:  # 🟡 PoC
    """worker 起動直後の thread 未生成状態で git/subprocess を 1 度回し、
    fork-after-thread 累積の発火点を「冷えた状態」に固定する。

    Returns immediately if subprocess.run fails - warm-up is best-effort.
    """
    try:
        subprocess.run(
            ["git", "--version"],
            capture_output=True,
            check=False,
            timeout=5,
        )
    except (subprocess.SubprocessError, OSError):
        pass  # 🟡 warm-up は best-effort、失敗してもテスト続行
```

> 信号機: 効果は未検証 (🟡)。最悪ケースでも害はないが、xdist worker ごとに 1 回しか走らないため副作用は限定的。

## Test Strategy

- [ ] `tests/conftest.py` に `_subprocess_warmup` fixture を追加
- [ ] `uv run pytest -n auto --dist=loadgroup -p no:cacheprovider` でフルラン 1 回 (sanity check)
- [ ] フルラン × 3 で SIGSEGV 件数が 004 baseline を有意に下回る (3 ラン平均 SIGSEGV ≤ 1)
- [ ] worker 起動時のオーバヘッドが 1 worker あたり 100ms 以内 (`--durations=20` で確認)
- [ ] `--durations=20` 出力に `_subprocess_warmup` が現れた場合の所要時間を記録

### 判定基準

| 結果 | 判断 |
|------|------|
| SIGSEGV 平均 ≤ 1 かつ pass 数 baseline 維持 | 採用 → 004 の判定に組み込んで Tier 1/2 再判定 |
| SIGSEGV 改善せず | リバートして PoC 失敗を記録 |
| 005 と併用で SIGSEGV 0 達成 | 両方採用 |

## Abort criteria

- フルラン collection でエラーが発生したらリバート
- worker 起動が 5 秒以上遅延するケースが発生したら timeout 短縮 or リバート
- failed + errors の合計が baseline + 1 を超えたらリバート (warm-up が他 fixture と競合している可能性)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/conftest.py:5-20` (faulthandler enable と autouse 構成)
  - 旧 Plan H4 仮説: `docs/dev/plans/pytest-subprocess-flakiness/plan.md`
- 実装のヒント:
  - `scope="session"` + `autouse=True` の組み合わせで、xdist の worker ごとに 1 回呼ばれる
  - `git --version` は外部依存が最小で副作用がないため warm-up 用途に最適
  - Textual Pilot の thread を温めるなら別の fixture (e.g., `Pilot()` を 1 度起動) も候補だが、副作用が大きいため本タスクでは見送る
- 注意事項:
  - PoC タスクのため、結果が出た時点で採用 or リバートを決定する
  - 005 と独立して効果測定したい場合は、005 をリバートしてから 006 を試す順序を守る
  - `_subprocess_warmup` が他の autouse fixture (`_isolate_user_config`) より先に呼ばれることを確認 (定義順 or 名前順で制御)

## Files

- 新規: `docs/dev/plans/test-flakiness-mitigations/reports/warmup-poc-YYYY-MM-DD.md`
- 変更: `tests/conftest.py` (fixture 追加。PoC 失敗時はリバート)
- テスト: なし

## 2026-04-27 スキップ注記

Phase A (Task 001〜004) で **Tier 1 達成** (SIGSEGV 0 × 3 連続ラン) のため
本 PoC は**未実施**。`status: pending` のままだが運用上は不要。
詳細は [`../reports/rca-final-2026-04-27.md`](../reports/rca-final-2026-04-27.md) と
[`../plan.md`](../plan.md) 冒頭の Plan クローズヘッダを参照。
Tier 1 が再度悪化した場合に本 PoC の実施を再検討する。
