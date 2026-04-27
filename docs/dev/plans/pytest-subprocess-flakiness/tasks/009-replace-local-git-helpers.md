---
id: "009"
title: "影響 6 ファイルの local git helper を conftest API に置換"
status: done
priority: 2
dependencies: ["008"]
estimated_complexity: medium
---

# Task: 影響 6 ファイルの local git helper を conftest API に置換

## Goal

各テストファイルが個別に持つ `_run_git` / `_make_repo_with_changes` / `git_repo_full` 等の重複ヘルパを 008 の `make_git_repo` / `git_repo` / `git_repo_full` に置き換え、subprocess 起動回数を減らす。

## Interfaces

対象 6 ファイル:

1. `tests/test_tui_app_git_panel.py`
2. `tests/test_tui_app_e2e.py`
3. `tests/test_tui_app_perf.py`
4. `tests/test_tui_app_tree_git_wiring.py`
5. `tests/test_tui_tree_git_color.py`
6. `tests/test_vscode_like_file_view_e2e.py`

```python
# 旧:
def _run_git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

def _make_repo_with_changes(tmp_path: Path) -> Path: ...

# 新:
from tests.conftest import make_git_repo  # 🔵
# テスト本文では fixture (git_repo / tmp_git_repo / git_repo_full) を直接受け取る
```

> 🟡 既に subprocess を直接呼んでいる箇所が多いため、置換のスコープは「git init / 初期コミット」までに限定する。テスト固有の `git checkout -b feature` 等のローカル操作は subprocess.run のまま残してよい。

## Test Strategy

- [ ] 6 ファイル各々の single-file 実行が pass を維持（`uv run pytest tests/test_tui_app_git_panel.py` など）
- [ ] 6 ファイル合算実行が pass を維持
- [ ] `grep -n "subprocess.run\(\[\"git\", \"init\"" tests/` の出現箇所が 6 ファイルでは 0 件（conftest のみに集約）
- [ ] テスト個別の git 操作（branch 作成・dirty 化など）の意味が変わっていないこと

## Implementation Notes

- 参照すべき既存コード: 上記 6 ファイル内の `_run_git`, `_make_repo_with_changes`, `git_repo_full` 等
- 実装のヒント: 1 ファイルずつ置換し、その都度 single-file テストを回す。差分が大きくなりすぎる場合は別 PR に分けてもよい
- 注意事項: `test_git_info_extra.py` 等は対象外（影響リストに含まれていないため）。範囲を勝手に広げないこと

## Files

- 新規: なし
- 変更: 上記 6 ファイル
- テスト: 各ファイル single-file 実行 + 6 ファイル合算
