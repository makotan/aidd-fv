---
id: "005"
title: "_ExplorerTree.reveal_path で指定パスまで段階展開し選択する"
status: done
priority: 2
dependencies: ["004"]
estimated_complexity: medium
---

# Task: _ExplorerTree.reveal_path で指定パスまで段階展開し選択する

## Goal

`_ExplorerTree` に `reveal_path(path)` メソッドを追加し、ルート → 子方向に段階的に `expand()` した上で最終ノードを `select_node` する（FR-08）。GitInfoPanel.FileChosen 受信時の Tree 同期に使う。

## Interfaces

```python
# 🔵 PRD §5.3.4
def reveal_path(self, path: Path) -> None:
    """指定パスまで Tree を段階展開し、最終ノードを select_node する。

    実装方針:
      1. path = path.resolve()
      2. self._root_resolved を起点に path の祖先を root → 子の順に列挙
      3. 各祖先ノードを line-by-line に検索し、見つかれば expand()
      4. 最終ノード（path 自身）を select_node する
      5. 任意ステップでノードが見つからない場合は静かに return（best-effort）

    制約:
      - Textual の公開 API（expand / select_node / TreeNode.children）のみ使用
      - 内部 _paths_to_nodes 等の private state には触らない
    """
```

> 信号機:
> - 🟡 `reveal_path` 全体（Textual 内部のリロードタイミングに依存するため best-effort）
> - 🔵 メソッド signature・root 起点の `path.parents` 探索アルゴリズム（PRD §5.3.4 で明記）

## Test Strategy

`tests/test_tui_app_git_panel.py`（新規）に統合テストとして含める方針。Tree 単体テストは依存が大きく不安定になりやすいため、以下は最低限のスモーク + 統合で担保する。

- [ ] **Tree 単体スモーク**（`tests/test_explorer_tree_reveal.py` を新規）:
  - `tmp_path` 配下に `a/b/c.txt` を作成 → `_ExplorerTree(tmp_path)` を `Pilot` でマウント
  - `tree.reveal_path(tmp_path / "a" / "b" / "c.txt")` 呼び出し後、`tree.cursor_node` の `data.path` が同パスを指す
  - `a` ノードと `b` ノードが `is_expanded` である
- [ ] **存在しないパス**: `tree.reveal_path(tmp_path / "no" / "such" / "file")` で例外を出さず静かに return（途中で `None` になっても落ちない）
- [ ] **ルート外のパス**: `tree.reveal_path(Path("/etc/passwd"))` 等、root 配下でないパスを渡しても例外を出さず static にスキップ
- [ ] **既に展開済みのケース**: 1 度展開したのち再度 `reveal_path` を呼んでも cursor が正しく移動する（ノードの再走査が破壊的でないこと）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/explorer_tree.py`（全 135 行）
  - `src/aidd_fv/commands/widgets/explorer_tree.py:70`（`self._root_resolved` で root を保持済 — 起点に再利用可能）
  - Textual 公式 `Tree` API: `TreeNode.expand()`, `TreeNode.children`, `Tree.select_node(node)`
- 実装のヒント:
  - 階層走査の擬似コード:
    ```python
    def reveal_path(self, path: Path) -> None:
        try:
            target = path.resolve()
        except OSError:
            return
        try:
            rel = target.relative_to(self._root_resolved)
        except ValueError:
            return  # root 外
        node = self.root
        cur = self._root_resolved
        for part in rel.parts:
            cur = cur / part
            node.expand()
            child = self._find_child_node(node, cur)
            if child is None:
                return  # best-effort フォールバック
            node = child
        self.select_node(node)
    ```
  - `_find_child_node` は `node.children` を線形検索し `child.data.path` を `Path` 化して比較する。
  - `expand()` 後の子ロードは Textual が同期的にエントリを生成する（DirectoryTree の挙動）が、`watch` 機構を使う場合は `await tree.run_action("expand")` 形式が必要になる可能性がある。実装時に確認し、`work` 化が必要なら `@work` で async ラップしてもよい。
- 注意事項:
  - `_paths_to_nodes` 等の **private 属性に触れない**（PRD §5.3.4 制約 / R-02）。
  - ノードが見つからない場合の return は **静か**（`logger` 等は出さない）— 上位の `TuiApp` で別途トーストする方針。
  - `filter_paths` で hidden（dotfile）が除外されている場合、`reveal_path(.git/...)` 等は `_find_child_node` がヒットせず途中で return する（仕様通り）。

## Files

- 新規: `tests/test_explorer_tree_reveal.py`
- 変更: `src/aidd_fv/commands/widgets/explorer_tree.py`
- テスト: `tests/test_explorer_tree_reveal.py`
