---
id: "001"
title: "subprocess.run 直呼びを make_git_repo fixture に移行"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: subprocess.run 直呼びを make_git_repo fixture に移行

## Goal

テスト本体から `subprocess.run(["git", ...])` の直呼びを排除し、`tests/conftest.py::make_git_repo` fixture（または同等ヘルパ）に統一する。fork-after-thread の発火面を減らし、SIGSEGV の確率を下げる。

## Interfaces

```python
# tests/conftest.py (既存・変更なし)
def make_git_repo(  # 🔵 既存ヘルパを再利用
    path: Path,
    files: Mapping[str, str] | None = None,
    *,
    initial_commit: bool = True,
    branch: str = "main",
) -> Path: ...

# 必要に応じて拡張するヘルパ (このタスクで追加してよい)
def add_worktree(repo: Path, branch: str, worktree_path: Path) -> None:  # 🟡 test_tui_app_git_panel で使用
    """git worktree add を fixture 経由で行う薄いラッパ。"""

def commit_files(repo: Path, files: Mapping[str, str], message: str = "update") -> None:  # 🟡
    """既存 repo に追加コミットするヘルパ (複数コミットを必要とするテスト用)。"""
```

> 信号機: 既存 fixture (🔵) の利用は確実。新規ヘルパ (🟡) は call site の重複度合いを見て採用判断。

## Test Strategy

棚卸し対象は `grep -rn "subprocess.run" tests/` で抽出済み。**以下は fixture 化すべき call site のリスト**（mock/patch 用途は除外）:

- [ ] `tests/test_diff_view_e2e.py:43` を make_git_repo に置換 → 既存テストが pass する
- [ ] `tests/test_tui_tree_git_color.py:45,116` を make_git_repo に置換 → 既存テストが pass する
- [ ] `tests/test_git_info_panel.py:416` を make_git_repo に置換 → 既存テストが pass する
- [ ] `tests/test_git_info_get_diff_scope.py:32` を make_git_repo に置換 → 既存テストが pass する
- [ ] `tests/test_git_info_service.py:99,107` を make_git_repo + commit_files に置換 → 既存テストが pass する
- [ ] `tests/test_git_info_changed_lines.py:29` を make_git_repo + commit_files に置換 → 既存テストが pass する
- [ ] `tests/test_git_info_status_map.py` の **mock ではない** subprocess.run (52, 67, 82, 96, 117, 130) を make_git_repo に置換
- [ ] `tests/test_tui_app_git_panel.py:118` (worktree add) は `add_worktree` ヘルパを新設して移行
- [ ] **対象外 (mock 用途で残す)**: `test_file_io_service.py`、`test_git_info_worktrees.py`、`test_git_info_status_map.py` の `monkeypatch.setattr` 系
- [ ] **対象外 (helper 自身のテスト)**: `tests/test_conftest_helpers.py:26,39` は make_git_repo helper の振る舞いを検証する目的なので残す

### 検証

- [ ] `grep -rn "subprocess.run" tests/ | grep -v "patch\|monkeypatch\|test_conftest_helpers\|test_file_io_service\|test_git_info_worktrees\|test_git_info_status_map.*monkeypatch"` の結果が空（または conftest.py の make_git_repo 内のみ）
- [ ] `uv run pytest -n auto --dist=loadfile -p no:cacheprovider` が baseline (783 passed) と同じ pass 数
- [ ] SIGSEGV 件数が baseline (平均 2.7) を上回らない（1 ランで判定）

## Abort criteria

- フルラン所要時間が xdist baseline (約 27s) + 50% (≈ 41s) を超えたら次タスクに進まない
- SIGSEGV 件数が baseline 最悪値 (8) を超えたら即時リバート
- failed + errors の合計が baseline (4 + 19) を超えたら一時停止して原因調査

## Implementation Notes

- 参照すべき既存コード: `tests/conftest.py:48-95` (make_git_repo)、`tests/test_tui_app_git_panel.py:115-120` (worktree add の意図的直呼びコメント)
- 実装のヒント:
  - 既存テストの fixture 引数を `tmp_path` から `git_repo` / `multi_commit_repo` などの既存 fixture に差し替え可能ならそれを優先する
  - 既存 fixture で間に合わない場合に limited に make_git_repo を call sites で直呼びする (helper 関数のため fixture 経由でなくても OK)
  - `add_worktree` / `commit_files` は重複が 2 件以上ある場合のみ新設する。1 件しかなければインライン展開で済ませる
- 注意事項:
  - `_git_env()` の環境変数（GIT_AUTHOR_NAME 等）を make_git_repo は内部で設定する。テスト本体で別途設定していたものは削除可能
  - 旧 Plan で確立した「conftest 集約 = fixture 経由」というポリシーを破らない

## Files

- 新規: なし（必要なら `tests/conftest.py` に `add_worktree` / `commit_files` を追加）
- 変更: `tests/conftest.py` (ヘルパ追加が必要な場合)
- テスト: 上記 8 ファイル
