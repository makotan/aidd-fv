---
id: "002"
title: "ツリー展開ノード列挙ヘルパを追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: ツリー展開ノード列挙ヘルパを追加

## Goal

`_ExplorerTree` の現在展開中ノードのパス一覧を収集する純粋関数 `_collect_expanded_paths` を実装する。
Task 003 で reload 前のスナップショットとして使用し、reload 後に `reveal_path` で再展開するための入力になる。

## Interfaces

```python
# 🟡 配置先: src/aidd_fv/commands/tui_full_reload.py (新規) を推奨
#    既存 委譲パターン (tui_worktree_switch.py) と揃える
from pathlib import Path
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree

def collect_expanded_paths(tree: _ExplorerTree) -> list[Path]:
    """ツリーで現在展開中のノードのパス一覧を返す。

    - ルートは含めない (reveal_path の対象は子孫のみ)
    - 再帰的にサブツリーも巡回し、is_expanded == True のノード data.path を収集
    - data.path が None / 不正な場合は黙ってスキップ
    - 展開順序を保つことで、reveal_path を上から順に適用できるようにする
    - tree が None の場合は空リストを返す
    """
```

> 信号機: 🟡 PRD §6.1 タスク 2 で配置先に幅がある。Textual `TreeNode.is_expanded` / `node.data.path` の利用は既存 `_ExplorerTree` のコードから 🔵 で確定可能。

## Test Strategy

`tests/test_tui_full_reload_helpers.py` (新規):

- [ ] tmp ディレクトリ (子・孫を含む) をルートにマウントし、すべて折り畳まれた初期状態で `collect_expanded_paths(tree)` が空リストを返す
- [ ] ルート直下の子ディレクトリを展開した状態で `collect_expanded_paths` が当該ディレクトリの `Path` を 1 件含む
- [ ] 複数階層 (孫まで) を展開した状態で `collect_expanded_paths` が浅い順 (DFS or BFS どちらでも一貫) に収集する
- [ ] 展開順序の検証は「親ノードが子ノードより先に出現する」 invariant を満たすこと
- [ ] `data.path` が `None` の合成ノードがあっても例外を投げず、当該ノードはスキップされる
- [ ] 戻り値の各要素が `Path` 型である

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/explorer_tree.py:42` (`_ExplorerTree`) — Textual `DirectoryTree` 派生、ノードは `node.data: DirEntry` 互換 (Textual 提供)
  - `src/aidd_fv/commands/widgets/explorer_tree.py:156` (`reveal_path`) と `:194` (`_reveal_step`) — 既存ツリー巡回パターン
  - `src/aidd_fv/commands/tui_worktree_switch.py` — 委譲モジュールの命名/構造の前例
- 実装のヒント:
  - Textual の `Tree.root` から DFS で子孫ノードを巡回する。`for child in node.children:` で再帰
  - `node.is_expanded` (bool) で展開判定。`node.data` から `path` (Path) を取得 (DirectoryTree の DirEntry は `path: Path` 属性を持つ)
  - 親→子の順序でリストに追加することで、Task 003 の `reveal_path` ループが「親を先に展開→子を展開」と自然に動く
- 注意事項:
  - Task 003 でルート起点の reveal_path を呼ぶため、ルートノード自体は結果に含めない
  - Textual バージョンによる `node.data` 構造の揺れに備え、`getattr(node.data, "path", None)` 等で防御的にアクセス

## Files

- 新規: `src/aidd_fv/commands/tui_full_reload.py`
- 変更: なし (このタスク時点では `tui_app.py` への呼び出し追加は Task 003 で行う)
- テスト: `tests/test_tui_full_reload_helpers.py` (新規)
