---
id: "002"
title: "検索データモデル定義（SearchQuery/SearchResult/Hits）"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: 検索データモデル定義

## Goal

`services/search_service.py` に `SearchQuery` / `FileNameHit` / `GrepHit` / `SearchResult` の immutable dataclass を定義し、UI/サービス間の唯一の交換型として確立する。後続のサービス実装・widget が共通の型契約に従うための基盤。

## Interfaces

```python
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class SearchQuery:                             # 🔵 PRD §5.2 完全準拠
    keyword: str                               # 🔵 strip後のキーワード
    root: Path                                 # 🔵 プロジェクトルート絶対パス
    max_files: int = 50                        # 🔵 PRD F6 ファイル名上限
    max_matches: int = 100                     # 🔵 PRD F6 grep上限
    context_lines: int = 2                     # 🔵 PRD F4 前後行数

@dataclass(frozen=True)
class FileNameHit:                             # 🔵
    path: Path                                 # 🔵 root相対パス

@dataclass(frozen=True)
class GrepHit:                                 # 🔵
    path: Path                                 # 🔵 root相対
    line: int                                  # 🔵 1-based
    before: tuple[str, ...]                    # 🔵 最大2行（context_lines）
    matched: str                               # 🔵 ヒット行
    after: tuple[str, ...]                     # 🔵 最大2行

@dataclass(frozen=True)
class SearchResult:                            # 🔵
    query: SearchQuery
    file_name_hits: tuple[FileNameHit, ...]
    grep_hits: tuple[GrepHit, ...]
    file_name_truncated: bool                  # 🔵 +N more 表示用
    grep_truncated: bool
    error: str | None = None                   # 🔵 ripgrep未導入等のエラーメッセージ
```

## Test Strategy

- [ ] `SearchQuery` を `frozen=True` で構築でき、`query.keyword = "x"` が `FrozenInstanceError` になる
- [ ] `SearchQuery` のデフォルト値: `max_files=50`, `max_matches=100`, `context_lines=2`
- [ ] `GrepHit.before` / `.after` が tuple（リストではない）であることを型レベルで保証
- [ ] `SearchResult` 生成: `error=None` のとき `file_name_hits` / `grep_hits` が空tupleでも構築可能
- [ ] `SearchResult.error="ripgrep未インストール"` のときに hits が空でも矛盾なく構築可能
- [ ] `FileNameHit(path=Path("a/b.py"))` が等価比較で hashable（`set` に投入可能）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/config.py`（既存の `frozen=True` dataclass パターン）
- 実装のヒント:
  - tuple を使うことで `frozen=True` + `hashable` を両立し、UI 側の差し替え判定で `==` 比較が安価
  - `Path` は `frozen=True` でも問題なし（hashable）
- 注意事項: 後続 005 で `SearchService.search()` がこの型を返すまで他層からは参照されない

## Files

- 新規: なし（task 001 で作成した `search_service.py` に追記）
- 変更: `src/aidd_fv/services/search_service.py`
- テスト: `tests/test_search_service_models.py`
