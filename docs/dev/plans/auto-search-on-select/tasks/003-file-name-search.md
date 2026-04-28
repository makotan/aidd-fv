---
id: "003"
title: ".gitignore準拠ファイル名検索の実装"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: .gitignore準拠ファイル名検索

## Goal

プロジェクトルート配下のファイルを `.gitignore` に準拠して列挙し、basename にキーワードがcase-insensitive部分一致するエントリを最大 `max_files` 件返す純粋関数を実装する。`.git/` 配下は常に除外。

## Interfaces

```python
# services/search_service.py に追加
async def search_file_names(
    *,
    root: Path,                                # 🔵
    keyword: str,                              # 🔵 strip済前提
    max_files: int = 50,                       # 🔵 PRD F6
) -> tuple[tuple[FileNameHit, ...], bool]:     # 🔵 (hits, truncated)
    """`.gitignore` 準拠でファイル名検索を行う。

    重い `pathspec` 評価とディスク走査は `asyncio.to_thread` で別スレッド実行。
    `asyncio.CancelledError` をそのまま伝播させる（途中ファイル列挙でも止まる）。
    """
```

内部ヘルパ（モジュール private）:

```python
def _build_gitignore_spec(root: Path) -> "pathspec.PathSpec": ...   # 🔵
def _walk_files(root: Path, spec) -> Iterator[Path]: ...            # 🔵 .git/ 除外
```

## Test Strategy

- [ ] tmp_path に `a/foo.py`, `b/foo_test.py`, `bar.py` を作成、keyword="foo" で2件ヒット（case-sensitive入力でも`foo_test.py`が一致）
- [ ] Case-insensitive: keyword="FOO" でも上記2件にマッチ
- [ ] `.gitignore` に `b/` を書いた場合、`b/foo_test.py` が除外される
- [ ] `.git/objects/foo` のような `.git/` 配下は `.gitignore` 記述に関係なく常に除外
- [ ] `max_files=1` で truncated=True が返り、hitsは1件
- [ ] 該当0件で `(tuple(), False)` が返る
- [ ] `asyncio.CancelledError` を投げた場合、ファイル列挙が停止し例外が伝播
- [ ] basename部分一致: `keyword="ar.p"` で `bar.py` がヒット
- [ ] 拡張子なしファイル `Makefile` も走査対象

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/explorer_tree.py`（既存ファイル走査パターン）
- 実装のヒント:
  - `pathspec.PathSpec.from_lines("gitwildmatch", lines)` を使う
  - `.gitignore` が無い場合は空 spec で走査（全ファイル対象、`.git/`のみ除外）
  - `_walk_files` は `os.walk` ベース。途中で `dirnames[:] = [...]` してdescend制御し、`.git` および `.gitignore` マッチディレクトリを枝刈りする
  - basename比較は `path.name.casefold()` と `keyword.casefold()` の `in` 演算
- 注意事項:
  - 走査はメインスレッドをブロックしないよう `asyncio.to_thread(_collect_sync_, ...)` 経由
  - 大規模リポでも遅延を避けるため `max_files+1` 件揃った時点で打ち切り（truncated=True）

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/search_service.py`
- テスト: `tests/test_search_service_file_names.py`
