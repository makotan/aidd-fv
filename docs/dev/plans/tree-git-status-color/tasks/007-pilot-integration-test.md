---
id: "007"
title: "pilot による統合テスト (色付け + Ctrl+G リフレッシュ)"
status: done
priority: 3
dependencies: ["005", "006"]
estimated_complexity: medium
---

# Task: pilot による統合テスト (色付け + Ctrl+G リフレッシュ)

## Goal

`textual.pilot.Pilot` で `TuiApp` を起動し、一時 git リポジトリ上で各ステータス
ファイル / ディレクトリのラベルに正しい component class スタイルが適用されること、
および `Ctrl+G` 押下で `_status_map` が更新されることを統合的に検証する。
PRD §10 の受け入れ基準 (S1: 7 種類すべて緑) を満たす。

## Interfaces

```python
# tests/test_tui_tree_git_color.py (新規)

import pytest
from pathlib import Path
from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """一時 git repo を構築:
    - clean.txt        : commit 済み・変更なし
    - new.txt          : untracked
    - modified.txt     : commit 済み + work tree 変更
    - staged.txt       : git add 済み
    - deleted.txt      : git rm 後
    - renamed-new.txt  : git mv 元 → 新
    - sub/dirty.txt    : sub ディレクトリ配下の modified
    - sub/clean.txt    : sub ディレクトリ配下の clean
    """


async def test_untracked_color_applied(git_repo: Path) -> None: ...
async def test_modified_color_applied(git_repo: Path) -> None: ...
async def test_staged_color_applied(git_repo: Path) -> None: ...
async def test_deleted_color_applied(git_repo: Path) -> None: ...
async def test_renamed_color_applied(git_repo: Path) -> None: ...
async def test_conflict_color_applied(git_repo_with_conflict: Path) -> None: ...
async def test_dir_dirty_color_applied(git_repo: Path) -> None: ...
async def test_clean_file_no_color(git_repo: Path) -> None: ...
async def test_ctrl_g_refreshes_status_map(git_repo: Path) -> None: ...
async def test_non_git_dir_no_crash(tmp_path: Path) -> None: ...
```

> 信号機: 全テストケース 🔵 (PRD §7.2 / §10 受入基準で明示)

## Test Strategy

実装する具体テストケース:

- [ ] **untracked**: `tmp/new.txt` のラベル `Text` の span に
      `tree.get_component_rich_style("directory-tree--git-untracked")` の Style が
      含まれる
- [ ] **modified**: 既コミットファイルを書き換え後、`Ctrl+G` 押下で modified 色
- [ ] **staged**: `git add` 後、`Ctrl+G` で staged 色
- [ ] **deleted**: `git rm` 後、`Ctrl+G` で deleted 色
- [ ] **renamed**: `git mv a.txt b.txt` 後、b.txt が renamed 色
- [ ] **conflict**: 別 fixture でマージ衝突を作り、`UU` ファイルが conflict 色
      (bold 含む)
- [ ] **dir-dirty**: `sub/dirty.txt` が modified のとき、`sub/` ディレクトリラベル
      に `directory-tree--git-dir-dirty` 色が付く
- [ ] **クリーンファイル**: `clean.txt` のラベルに git 系 component class が
      **付かない** (親クラス標準色のみ)
- [ ] **Ctrl+G リフレッシュ**: 起動後にファイルを変更し、`pilot.press("ctrl+g")`
      で `_status_map` の中身が更新されることを確認
- [ ] **MM の優先順位**: index と work tree 両方変更したファイルが staged 色
      (FR-05)
- [ ] **非 git**: `tmp_path` で `git init` せずに `TuiApp` を起動しても
      クラッシュせず、ラベルに git 系 class が付かない (NFR-03 / R 系)
- [ ] **on_mount 初回**: pilot 起動直後 (ユーザー操作なし) に `_status_map` が
      埋まっており、初期表示で色が出ている

検証ヘルパ (案):

```python
def has_git_class(text, tree, class_name: str) -> bool:
    target = tree.get_component_rich_style(class_name)
    return any(span.style == target for span in text.spans)
```

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_e2e.py` / `tests/test_tui_app_tree.py` の pilot fixture
  - `tests/conftest.py` のテスト共通設定
- 実装のヒント:
  - `subprocess.run(["git", "init"], cwd=tmp_path, check=True)` で fixture 構築
  - `git config user.email` / `user.name` を fixture 内で設定 (CI で必須)
  - merge conflict 用 fixture は別関数。2 ブランチで同一行を変更してマージ
  - `TuiApp(root_path=git_repo, agent=None, show_hidden=True)` で起動
  - `pilot.app.query_one(_ExplorerTree)` で tree を取得
  - 各ノードの取得は `tree.root.children` を辿る、または `tree.get_node_at_line(...)`
  - `render_label` を直接呼んで返値の `Text._spans` を検査するのが確実
  - パスは必ず `Path.resolve()` で正規化して比較
- 注意事項:
  - **CI 環境差**: git の global config が無いと commit が失敗するので、fixture 内で
    `git -c user.email=t@t -c user.name=t commit ...` の形で渡す
  - macOS の tmp_path は symlink (`/var` → `/private/var`) なので、テスト側でも
    `Path.resolve()` を使ってパス比較する
  - 1 万ファイル性能テストは services 層 (タスク 001) で済んでいるため、
    本タスクでは性能ベンチを再度書かない

## Files

- 新規:
  - `tests/test_tui_tree_git_color.py`
- 変更: -
- テスト: 上記新規ファイル
