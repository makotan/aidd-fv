---
id: "001"
title: "get_diff に scope 引数を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: get_diff に scope 引数を追加

## Goal

`services/git_info.py` の `get_diff` 関数と `GitInfoService` Protocol に `scope: DiffScope = "unstaged"` という keyword-only 引数を追加し、unstaged / staged / HEAD の 3 種を呼び分けられるようにする。デフォルト値で完全な後方互換を保つ。

## Interfaces

```python
# 🔵 PRD §FR-01 / §5.3
DiffScope = Literal["unstaged", "staged", "head"]

# 🔵 GitInfoService Protocol を拡張 (デフォルト引数で後方互換)
class GitInfoService(Protocol):
    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str: ...

# 🔵 実装関数
def get_diff(
    cwd: Path,
    path: Path,
    *,
    scope: DiffScope = "unstaged",
) -> str: ...
```

scope → git argv マッピング (内部固定表):

| scope | argv |
|-------|------|
| `"unstaged"` | `["diff", "--", str(path)]` |
| `"staged"`   | `["diff", "--cached", "--", str(path)]` |
| `"head"`     | `["diff", "HEAD", "--", str(path)]` |

## Test Strategy

- [ ] `scope` 省略時に `git diff -- <path>` 相当の出力が返る (既存挙動と一致)
- [ ] `scope="staged"` で staged のみの変更がある場合、`git diff --cached -- <path>` の出力が返る
- [ ] `scope="head"` で staged + unstaged 合算の diff が返る
- [ ] `scope="unstaged"` で staged 変更のみのファイルは空文字を返す
- [ ] 非 git ディレクトリ → `NotAGitRepoError` が送出される
- [ ] git バイナリ非ゼロ終了 → `GitCommandError` が送出される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py` の現 `get_diff` / `_run_git` / `_check_git_result` / `GitInfoService` Protocol
  - `tests/conftest.py` の `git_repo` fixture (実 git を使った fixture)
- 実装のヒント:
  - `subprocess.run(args=[...], shell=False)` を踏襲。NFR-S1 (PRD §4.2) 厳守。
  - `scope` の値は `Literal` 型で固定。内部でマッピング表を引いて argv を組み立てる (ユーザー入力を直接 argv に流さない)。
  - `DiffScope` は `services/git_info.py` で定義し、後続タスクで import 可能にする。
- 注意事項:
  - `FakeGitInfo` (テストのみ) の `get_diff` シグネチャに合わせて `*, scope: DiffScope = "unstaged"` も追加する必要があるが、既存テストが位置引数のみで呼んでいる箇所は無変更で動くはず。
  - `_parse_diff_hunks` (既存の changed_lines 用) は本タスクでは変更しない。Task 002 の `parse_diff_to_pairs` は別関数として新設する。

## Files

- 変更: `src/aidd_fv/services/git_info.py`
- 変更: `tests/conftest.py` (FakeGitInfo の `get_diff` を `*, scope` 受け取りに拡張、`diff_by_scope: dict[DiffScope, str]` を追加)
- テスト: `tests/test_git_info_get_diff_scope.py` (新規)
