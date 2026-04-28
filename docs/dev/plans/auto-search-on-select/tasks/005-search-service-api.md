---
id: "005"
title: "SearchService 集約API"
status: done
priority: 2
dependencies: ["003", "004"]
estimated_complexity: medium
---

# Task: SearchService 集約API

## Goal

`SearchService` クラスを公開し、ファイル名検索（003）+ grep検索（004）を並列実行して `SearchResult` を返す唯一のエントリポイントを提供する。ripgrep未導入時は `error` フィールドにメッセージを詰める。

## Interfaces

```python
# services/search_service.py に追加
class SearchService:                                       # 🔵
    def __init__(self, root: Path) -> None:                # 🔵
        self._root = root

    def is_ripgrep_available(self) -> bool:                # 🔵 task 001 ヘルパを委譲
        return is_ripgrep_available()

    async def search(self, query: SearchQuery) -> SearchResult:
        """検索を実行し SearchResult を返す。

        - rg未導入時: file_name_hitsのみ実行、grep_hits=空、error=
          "ripgrep が見つかりません。インストール: macOS=`brew install ripgrep`, "
          "Linux=`apt install ripgrep` or `dnf install ripgrep`, Windows=`winget install BurntSushi.ripgrep.MSVC`"
        - 両検索を `asyncio.gather` で並列実行（ripgrep ある場合）
        - CancelledError は伝播
        """                                                # 🔵
```

## Test Strategy

- [ ] rg利用可: `search()` が file_name_hits と grep_hits の両方を含む `SearchResult` を返す
- [ ] rg利用可: `error is None`
- [ ] rg未導入（monkeypatch で `is_ripgrep_available` を False に）: `error` に「ripgrep が見つかりません」が含まれ、`grep_hits=()` 、`file_name_hits` は通常通り取得できる
- [ ] `asyncio.gather` 中に grep側がCancelledを受けた場合、ファイル名検索もキャンセルされる（`return_exceptions=False`）
- [ ] `query.keyword=""` のような空キーワードは呼び出し前提として有効（呼び出し側 007 で防ぐ）。ただしdefensiveに ValueError を投げてもよい
- [ ] `SearchResult.query` に渡したqueryがそのまま入る
- [ ] `file_name_truncated` / `grep_truncated` が下位関数の返り値どおり伝搬

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/git_info/__init__.py`（サービス集約パターン）
- 実装のヒント:
  - `asyncio.gather(search_file_names(...), search_grep(...))` で並列化
  - rg未導入経路は `asyncio.gather` を使わず、`search_file_names` のみ awaitしてから error 設定
  - エラーメッセージは constants に切り出す（`_RG_MISSING_MESSAGE`）
- 注意事項: `SearchService` は state を持たない（root のみ）。テストで容易に差し替え可能

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/search_service.py`
- テスト: `tests/test_search_service_api.py`
