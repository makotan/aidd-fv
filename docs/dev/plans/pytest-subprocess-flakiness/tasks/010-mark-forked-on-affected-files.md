---
id: "010"
title: "影響 6 ファイルに pytestmark = pytest.mark.forked を付与"
status: reverted
priority: 2
dependencies: ["007"]
estimated_complexity: low
---

# Task: 影響 6 ファイルに pytestmark = pytest.mark.forked を付与

## Goal

対象 6 ファイルにファイル単位の `pytestmark = pytest.mark.forked` を追加し、フルラン時に各ファイルを別プロセスで実行させて fork-after-thread / リーク累積を回避する。

## Interfaces

```python
# 各ファイルの import 群直下
import pytest

pytestmark = pytest.mark.forked  # 🔵 ファイル全体を forked モードで実行
```

> 🔵 個別関数への `@pytest.mark.forked` ではなく、ファイル全体の `pytestmark` を採用。粒度を最大化して subprocess 起動コストを最小化する。

## Test Strategy

- [ ] `uv run pytest --forked` を付けずにフルランしても、対象ファイルが forked で実行される（`-vv` で `[forked]` 表示が出る／pytest-forked のドキュメントに従う）
- [ ] 対象 6 ファイル個別実行で pass
- [ ] フルランで対象ファイル群が独立プロセスで実行され、SIGSEGV が発生しないこと（012 で本検証）
- [ ] 非対象ファイル（例: `test_cli.py`）は通常モードのまま（プロセス起動コスト増を避けるため）

## Implementation Notes

- 参照すべき既存コード: 対象 6 ファイル
- 実装のヒント: `pytestmark = pytest.mark.forked` を import 直下に置く。2 行で済む変更。既存の他 marker と併用したい場合は `pytestmark = [pytest.mark.forked, pytest.mark.something]` 形式
- 注意事項: 関数単位 marker は採用しない。粒度を上げると subprocess fork コストが累計で大きくなり、効果と速度のバランスが悪化する

## Files

- 新規: なし
- 変更: 対象 6 ファイル
- テスト: 各ファイル single-file 実行 + フルラン

## Reverted 2026-04-27

DoD 検証 (012) で `pytestmark = pytest.mark.forked` が当環境 (macOS Apple Silicon + Python 3.12) で逆効果と判明したため、本タスクの変更を巻き戻し。

- ベースライン: 776 passed / 4 failed / 19 errors / SIGSEGV 23
- 010 適用後: 769 passed / 74 failed / SIGSEGV 322 (悪化)
- 原因: `pytest-forked` の `os.fork()` 自体が `concurrent/futures/thread.py:90 _worker` で SIGSEGV (典型的な fork-after-thread)

詳細は `reports/final-2026-04-27.md` を参照。
