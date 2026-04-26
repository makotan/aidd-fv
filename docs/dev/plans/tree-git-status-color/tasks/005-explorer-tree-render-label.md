---
id: "005"
title: "_ExplorerTree.render_label を override して色を適用"
status: done
priority: 2
dependencies: ["003", "004"]
estimated_complexity: medium
---

# Task: _ExplorerTree.render_label を override して色を適用

## Goal

`_ExplorerTree` の `render_label` を override し、`_status_map` (ファイル) /
`_dirty_dirs` (ディレクトリ集約) のルックアップ結果に基づいて Rich `Text` に
component class スタイルを適用する。色 (HEX) は CSS 側に閉じ込め、Python 側は
class 名のみ参照する。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_app.py の _ExplorerTree に追加

from rich.style import Style                    # 🔵 既存依存 (Textual 経由)
from rich.text import Text
from textual.widgets._directory_tree import DirEntry        # 🟡 内部 API
from textual.widgets._tree import TreeNode

# StatusCode → component class 名 (定数 dict)
_GIT_STATUS_CLASS: dict[StatusCode, str] = {            # 🔵 PRD §5.3
    "untracked": "directory-tree--git-untracked",
    "modified":  "directory-tree--git-modified",
    "staged":    "directory-tree--git-staged",
    "deleted":   "directory-tree--git-deleted",
    "renamed":   "directory-tree--git-renamed",
    "conflict":  "directory-tree--git-conflict",
}
_GIT_DIR_DIRTY_CLASS: str = "directory-tree--git-dir-dirty"   # 🔵 PRD §5.3


class _ExplorerTree(DirectoryTree):

    def render_label(                                  # 🔵 PRD FR-01/02
        self,
        node: TreeNode[DirEntry],
        base_style: Style,
        style: Style,
    ) -> Text:
        """親クラスの render_label で得た Text に対し、ノードのパスを
        _status_map / _dirty_dirs と照合して該当する component class の
        スタイルを stylize する。クリーンファイル (lookup ヒットなし) は
        親クラスの返値そのまま。"""
```

> 信号機: シグネチャ 🔵 (Textual 公式 API)、`DirEntry` import パスは 🟡
> (Textual 内部モジュール経由になる可能性あり、実装時に確認)。

## Test Strategy

タスク 007 の pilot 統合テストでも検証するが、本タスクでは可能な範囲で単体寄りの
テストを書く。

- [ ] `_status_map` に該当ファイルが入っていれば、返値 `Text` の span に
      対応 component class の Style が含まれる:
  - untracked → `directory-tree--git-untracked` の style が適用される
  - modified  → `directory-tree--git-modified`
  - staged    → `directory-tree--git-staged`
  - deleted   → `directory-tree--git-deleted`
  - renamed   → `directory-tree--git-renamed`
  - conflict  → `directory-tree--git-conflict` (bold 含む)
- [ ] `_dirty_dirs` に含まれるディレクトリノード → `directory-tree--git-dir-dirty`
      の style が適用される
- [ ] `_status_map` / `_dirty_dirs` のいずれにもヒットしないノード →
      git 用 class のスタイルが **適用されない** (親クラスの結果のみ)
- [ ] ディレクトリノードでも `_dirty_dirs` に無ければ git 用 class なし
- [ ] file ノードが `_dirty_dirs` 検索に誤ヒットしない (file は `_status_map`
      経由のみ判定)
- [ ] スタイル取得は `self.get_component_rich_style("directory-tree--git-modified")`
      経由で行う (CSS 側の値を反映するため)
- [ ] 大量ノード (1000+) で 1 ノードあたりの追加処理が dict / set ルックアップ
      1〜2 回に収まっている (NFR-01 / 性能ベンチは pilot で確認可)

検証方法のヒント: pilot を起動して `tree.render_label(node, base_style, style)` を
直接呼び、返値 `Text` の `_spans` を検査する。または span に含まれる Style と
`tree.get_component_rich_style(class_name)` の同一性を確認する。

## Implementation Notes

- 参照すべき既存コード:
  - Textual `DirectoryTree.render_label` 実装 (Textual のバージョンによりシグネチャ
    が `(node, base_style, style) -> Text` であることを実装時に確認)
  - 親実装は `super().render_label(node, base_style, style)` で呼べる
- 実装のヒント:
  - 大枠:
    1. `text = super().render_label(node, base_style, style)`
    2. ノードがファイルかディレクトリかを `node.data` (= `DirEntry`) の `path` /
       `path.is_dir()` で判定
    3. ファイルなら `self._status_map.get(path)` で StatusCode を引く →
       存在すれば対応 class 名を `_GIT_STATUS_CLASS` から取得
    4. ディレクトリなら `path in self._dirty_dirs` で判定 → True なら
       `_GIT_DIR_DIRTY_CLASS`
    5. 取得した class 名で `self.get_component_rich_style(class_name)` を呼び、
       `text.stylize(style, 0, len(text))` で全体に適用
    6. ヒットなしなら `text` をそのまま返す
  - パス比較は **絶対パス** で揃える: `node.data.path.resolve()` を使う
    (`get_status_map` 側も `resolve()` 済み)。
- 注意事項:
  - `node.data` が `None` のケース (ルートなど) では git lookup を skip。
  - `DirectoryTree` の `path` 属性のセマンティクスを誤らないよう、必ず
    `node.data.path` を使う (DirectoryTree 自身の `self.path` ではない)。
  - 既存の `filter_paths` override の動作を変更しないこと (NFR-03)。
  - パフォーマンス: `render_label` は描画毎に呼ばれるため、`_GIT_STATUS_CLASS` は
    モジュール定数 (関数内で再生成しない)。

## Files

- 新規: -
- 変更:
  - `src/agent_tsumiki/commands/tui_app.py` (`_ExplorerTree.render_label` 追加)
- テスト:
  - タスク 007 の pilot 統合テストでカバー (本タスクのテストはあくまで単位確認)
  - 既存 `tests/test_tui_app_tree.py` への単体テスト追記でも可
