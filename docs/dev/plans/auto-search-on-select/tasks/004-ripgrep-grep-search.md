---
id: "004"
title: "ripgrep async subprocessによるgrep検索"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: high
---

# Task: ripgrep grep検索

## Goal

`rg --json --no-heading --line-number --context 2 --max-count <N> <keyword> <root>` を `asyncio` の非同期サブプロセスで起動し、JSON stream をパースして `GrepHit` のtupleと打ち切りフラグを返す。キャンセル時はプロセスを kill する。

## Interfaces

```python
# services/search_service.py に追加
async def search_grep(
    *,
    root: Path,                                # 🔵
    keyword: str,                              # 🔵
    max_matches: int = 100,                    # 🔵 PRD F6
    context_lines: int = 2,                    # 🔵 PRD F4
) -> tuple[tuple[GrepHit, ...], bool]:         # 🔵 (hits, truncated)
    """ripgrepを起動してJSON streamをパースする。

    - rg未導入時は `FileNotFoundError` を投げる（呼び出し側 005 で吸収）
    - asyncio.CancelledError 受信時は process.kill() 後に再raise
    - max_matches超過で truncated=True、プロセスを kill して残りは破棄
    """
```

## Test Strategy

- [ ] tmp_path に複数ファイルを作成し、keyword一致で `GrepHit(path, line, before, matched, after)` が返る
- [ ] `before` / `after` が最大2行のtuple（ファイル先頭/末尾でも空tuple/部分tupleで返る）
- [ ] `matched` 行のテキストが ripgrep の `lines.text` フィールドから抽出される
- [ ] `max_matches=2` で truncated=True が返り、hitsは2件
- [ ] keyword に正規表現メタ文字（`.`, `*`, `[` 等）を含めても **fixed-string検索** として機能する（`rg -F` を使う）
- [ ] `rg` 未インストール環境で `FileNotFoundError` が伝播
- [ ] `asyncio.CancelledError` を呼び出し側から発生させた場合、プロセスがkillされ例外が再raise
- [ ] バイナリファイルはrgの既定挙動でskip（テストで確認）
- [ ] JSON parse失敗行は無視して走査続行（不正な1行で全体が落ちない）
- [ ] line番号は 1-based

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/git_info/runner.py`（subprocess呼び出しパターン）
- 実装のヒント:
  - `asyncio.create_subprocess_exec` を使用し、引数は配列で渡す（shell経由しない）
    - 引数例: `"rg", "--json", "-F", "--no-heading", "--line-number", "--context", str(context_lines), "--max-count", str(per_file_cap), keyword, str(root)`
    - `stdout=PIPE`, `stderr=PIPE`
  - `--max-count` はファイルあたり上限なので、トータル上限はパース側で `max_matches+1` 件揃った時点で `process.kill()`
  - JSON streamは1行=1 JSON object。`type: "match"` と `type: "context"` を組み合わせて `before`/`matched`/`after` を構築:
    - `match` 受信時に直前2件の `context`（before候補）と直後2件の `context`（after候補）を集約
    - 簡略化: 各 `match` の line を中心に、同ファイル内の line±1, ±2 の `context` を引き当てる
  - `try/finally` で `process` が生きていれば必ず `kill()` + `wait()`
  - `-F` で fixed-string、`-i` は付けない（PRD §3.1 ではgrep側のcase sensitivityは指定なし→既定sensitive）
- セキュリティ:
  - 引数は配列で渡し shell を介さないため、keyword 中の特殊文字でのコマンドインジェクションは起きない
  - keyword は `-F` で fixed-string 扱いとなるため、ripgrep の正規表現メタ文字も影響しない

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/search_service.py`
- テスト: `tests/test_search_service_grep.py`（rg必須環境でのみ実行 / `pytest.importorskip` 相当のskip条件: `shutil.which("rg") is None` で skip）
