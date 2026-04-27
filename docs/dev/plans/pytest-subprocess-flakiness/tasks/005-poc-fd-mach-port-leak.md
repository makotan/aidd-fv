---
id: "005"
title: "POC: FD / mach port 累積の計測"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: medium
---

# Task: POC: FD / mach port 累積の計測

## Goal

仮説 2（FD/mach port リーク）の検証として、フルラン中に open file descriptor 数や mach port 数が単調増加するかを計測する。

## Interfaces

```python
# tests/conftest.py に一時的 (POC) なフックを追加
import resource

@pytest.fixture(autouse=True)
def _fd_watch(request):
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    yield
    # テスト終了時の current FD 数をログ化
    # macOS では /dev/fd エントリ数が近似
```

```bash
# 別 shell で常時監視
while true; do lsof -p $(pgrep -nf pytest) 2>/dev/null | wc -l; sleep 2; done \
  > docs/dev/plans/pytest-subprocess-flakiness/reports/fd-watch-2026-04-2X.log
```

> 🟡 計測フックは POC 限定。Phase C で恒久 fixture には残さない。

## Test Strategy

- [ ] フルラン中に FD 数が単調増加するか（線形 / 上限到達）を `lsof` ログから判定
- [ ] resource.getrlimit の値とログ最大 FD 数を比較し、上限到達時刻と SIGSEGV 発生時刻が相関するか確認
- [ ] `gc.collect()` を pilot teardown 後に挟むパッチを当てて再計測し、累積が緩和するか確認
- [ ] ulimit を `ulimit -n 8192` に上げた状態でフルランし SIGSEGV 抑制有無を確認

## Implementation Notes

- 参照すべき既存コード: `tests/conftest.py` の autouse fixture
- 実装のヒント: 計測専用ブランチで作業し、計測完了後にコードはロールバック。結果は `reports/poc-fd-leak-2026-04-2X.md` に集計
- 注意事項: lsof は出力が重いので 2-3 秒間隔で十分。pgrep は uv 経由のため `pgrep -nf 'pytest'` が安全

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/poc-fd-leak-2026-04-2X.md`
- 変更: `tests/conftest.py`（POC 後ロールバック）
- テスト: なし（計測タスク）
