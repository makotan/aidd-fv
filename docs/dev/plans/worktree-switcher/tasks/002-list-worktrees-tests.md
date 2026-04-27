---
id: "002"
title: "list_worktrees の網羅的単体テストを追加"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: list_worktrees の網羅的単体テストを追加

## Goal

001 で実装した `list_worktrees` の振る舞いを `tests/test_git_info_worktrees.py` で網羅的に検証し、
PRD §7.1 の単体テスト要件を満たす。

## Interfaces

`pytest` テスト関数群（fixtures と monkeypatch を使用）。新規 API は無し。

```python
# tests/test_git_info_worktrees.py
def test_main_only_returns_single_worktree(monkeypatch) -> None: ...
def test_main_plus_linked_sorted(monkeypatch) -> None: ...
def test_detached_head_marks_is_detached(monkeypatch) -> None: ...
def test_bare_worktree_excluded(monkeypatch) -> None: ...
def test_non_git_returns_empty(monkeypatch) -> None: ...
def test_git_binary_missing_returns_empty(monkeypatch) -> None: ...
def test_sort_order_main_first_then_path_asc(monkeypatch) -> None: ...
```

## Test Strategy

- [ ] 上記 7 関数を実装し、001 の Test Strategy 全項目を網羅
- [ ] 各テストは `_run_git` を `monkeypatch.setattr` で置換し、porcelain 文字列を返すフェイクを注入
- [ ] `FileNotFoundError` 経路は `_run_git` が `FileNotFoundError` を raise するフェイクで再現
- [ ] テストは I/O・実 git 実行を伴わずに完結（CI 高速化 / NFR）

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_git_info_service.py` (もし存在) または既存 `tests/test_git_info_*` の monkeypatch パターン
  - `tests/conftest.py` のフィクスチャ
- 実装のヒント:
  - porcelain サンプル:
    ```
    worktree /repo
    HEAD abcdef
    branch refs/heads/main

    worktree /repo-feat
    HEAD 123456
    branch refs/heads/feature/login

    worktree /repo-detach
    HEAD 7777777
    detached

    worktree /repo-bare
    bare
    ```
- 注意事項: `Path` 比較の OS 差（Windows 想定外なので POSIX で問題なし）

## Files

- 新規: `tests/test_git_info_worktrees.py`
- 変更:（無し）
- テスト: 同上
