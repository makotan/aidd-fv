---
id: "001"
title: "faulthandler 常時 ON と crash dump 取得設定"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: faulthandler 常時 ON と crash dump 取得設定

## Goal

SIGSEGV 発生時に Python スタックトレースを取得できるよう `tests/conftest.py` で `faulthandler.enable()` を常時呼び出し、必要に応じて環境変数 `PYTHONFAULTHANDLER=1` をセッション開始時に確認する。RCA の証拠を確実に残すための最小投資。

## Interfaces

```python
# tests/conftest.py 先頭付近
import faulthandler
import sys

faulthandler.enable(file=sys.stderr, all_threads=True)  # 🔵 標準ライブラリ
```

> `pytest --pdb` 等との競合は無し。既存テストへの影響もゼロ。

## Test Strategy

- [ ] `uv run pytest tests/test_cli.py -v` が依然 pass する（faulthandler 有効化で挙動が変わらないこと）
- [ ] `python -c "import faulthandler; faulthandler.enable(); import os; os.kill(os.getpid(),11)"` 風の最小再現で stderr に C スタックが出ることを目視確認
- [ ] フルランで失敗する 6 ファイルのうち最低 1 本を実行し、SIGSEGV 時に `Fatal Python error:` で始まるトレースが標準エラーに出ることを確認

## Implementation Notes

- 参照すべき既存コード: `tests/conftest.py` (autouse fixture が既にある)
- 実装のヒント: import を増やし、モジュールトップレベルで `faulthandler.enable(...)` を 1 行追加するだけ
- 注意事項: pytest の captureプラグインで stderr が抑制される場合があるため、`-s` または `--capture=no` でも検証する。Plan 内では `addopts` の変更はせず、必要なら 003 の手順で `-s` 付きラン結果を採取

## Files

- 新規: なし
- 変更: `tests/conftest.py`
- テスト: 既存テストでスモーク確認のみ
