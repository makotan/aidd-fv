---
id: "001"
title: "Worktree dataclass + list_worktrees サービス関数を実装"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: Worktree dataclass + list_worktrees サービス関数を実装

## Goal

`services/git_info.py` に `Worktree` dataclass と `list_worktrees(cwd) -> list[Worktree]` を追加し、
`git worktree list --porcelain` 出力をパースして全 worktree（bare 除外）を返す純粋関数を提供する（PRD FR-02）。

## Interfaces

```python
# src/aidd_fv/services/git_info.py
@dataclass(frozen=True)
class Worktree:                      # 🔵 PRD §5.2
    path: Path
    branch: str
    is_detached: bool
    is_main: bool


def list_worktrees(cwd: Path) -> list[Worktree]:   # 🔵 PRD §5.3
    """`git worktree list --porcelain` をパースして全 worktree を返す。

    - 非 git / git バイナリ不在 → 空リスト（例外を投げない）
    - bare worktree は除外
    - is_main 降順 → path 昇順でソート
    - branch が無い (`detached` 行のみ) → is_detached=True / branch=DETACHED_MARKER
    - main 判定は `_run_git(cwd, ["rev-parse", "--git-common-dir"])` を起点にした絶対パス比較
      もしくは porcelain 1 件目 = main の慣習 (要設計判断)
    """
```

## Test Strategy

`tests/test_git_info_worktrees.py` を新設。`monkeypatch` で `_run_git` を差し替え、porcelain 出力をモック。

- [ ] main worktree 単独: 1 件返り `is_main=True, is_detached=False`
- [ ] main + linked 複数: 全件返り、main が先頭、linked は path 昇順
- [ ] linked が detached HEAD: `is_detached=True`, `branch == DETACHED_MARKER`
- [ ] bare worktree が含まれる: bare 行はスキップされる
- [ ] 非 git ディレクトリ (`is_git_repo` が False): 空リストを返す（例外無し）
- [ ] `git` バイナリ不在 (`FileNotFoundError`): 空リストを返す
- [ ] porcelain 出力空: 空リストを返す
- [ ] ソート順: is_main=True が先頭、同じ is_main の中で path が辞書順昇順

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py` の `_run_git`, `is_git_repo`, `get_worktree_kind`,
    `DETACHED_MARKER`
  - `git_info.py` の既存パターン（`get_status_map` の try/except FileNotFoundError）
- 実装のヒント:
  - porcelain v1 は 1 worktree あたり以下のブロック（空行区切り）:
    ```
    worktree /abs/path
    HEAD <sha>
    branch refs/heads/<name>     (or "detached")
    bare                          (bare の場合のみ存在)
    ```
  - `branch refs/heads/<name>` から prefix `refs/heads/` を除去
  - `detached` キーワードがある行 → `is_detached=True`, `branch=DETACHED_MARKER`
  - `bare` キーワードがある worktree はリストから除外
  - main 判定: porcelain 仕様上は明示されないため、`get_worktree_kind` と同様に
    `--git-common-dir` ベースの比較で判定する。実装簡素化として「porcelain 1 件目を main と仮定」も
    可能だが 🟡 推測のためコメントで信号機を明記すること。
- 注意事項:
  - 既存 `get_branch` / `get_worktree_kind` / `get_status_map` は無変更（後方互換）
  - 例外を絶対に外に漏らさない（NFR: Select 表示が壊れない）

## Files

- 新規:（無し）
- 変更: `src/aidd_fv/services/git_info.py`
- テスト: `tests/test_git_info_worktrees.py` (新規)
