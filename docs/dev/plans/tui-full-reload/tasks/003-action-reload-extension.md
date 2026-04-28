---
id: "003"
title: "TuiApp.action_reload を全体リロードに拡張"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: TuiApp.action_reload を全体リロードに拡張

## Goal

`TuiApp.action_reload` を、ファイルビュー再読込のみから「ファイル + ツリー + git + 検索結果」の全体同期に拡張する。
ツリー再列挙は worker で非同期実行し、UI スレッドをブロックしない。

## Interfaces

```python
# 🔵 src/aidd_fv/commands/tui_app.py の既存メソッド差し替え
# 委譲先 (推奨): src/aidd_fv/commands/tui_full_reload.py の apply_full_reload(app)

# tui_app.py 側
class TuiApp(App[None]):
    def action_reload(self) -> None:
        # 委譲: tui_full_reload.apply_full_reload(self)
        ...
```

```python
# 🔵 src/aidd_fv/commands/tui_full_reload.py
from pathlib import Path
import contextlib
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel

def apply_full_reload(app) -> None:  # app: TuiApp (循環 import 回避のため型注釈は緩く)
    """Ctrl+R 全体リロードのオーケストレーション (PRD §5.3)。

    実行順:
      1. FileViewPane.reload()              (sync)
      2. expanded = collect_expanded_paths(tree)  (sync, スナップショット)
      3. app.run_worker(_restore(...), exclusive=False)
            - await tree.reload()
            - reveal_path(p) for p in expanded   (例外サイレント)
            - reveal_path(app.current_path)      (例外サイレント)
            - tree.refresh_git_status()
      4. GitInfoPanel.refresh_status()      (sync)
      5. SearchResultPanel.clear()          (sync)

    各 widget の取得は app._try_query() で None セーフに行う。
    widget が見つからない (mount 前 / トグルで非表示) 場合は当該ステップをスキップ。
    """
```

> 信号機: 🔵 PRD §5.3 の疑似コードでフロー全体が指示済み。🟡 worker の `exclusive=False` 指定 (連打時の挙動は best-effort で OK)。🟡 委譲ファイル `tui_full_reload.py` の採用 (Plan 設計判断)。

## Test Strategy

ロジック単体テスト (Pilot 不要部分) は Task 004 と統合する。本タスクでは以下の "Green ガード" を満たすことに注力する:

- [ ] `apply_full_reload(app)` が、空のアプリ状態 (widget が未マウント等) でも例外を投げずに終了する
- [ ] `apply_full_reload(app)` が、各 widget が存在する状態で 5 ステップを呼び分ける (Mock または Spy で検証可能)
- [ ] worker のクロージャが `expanded` のスナップショット (リストのコピー) を保持し、後続の状態変化に影響を受けない
- [ ] reload 中に `tree.reveal_path(p)` が `Exception` を投げても worker 全体がクラッシュしない
- [ ] `app.current_path is None` の場合、current_path の reveal_path 呼び出しがスキップされる

> 結合動作 (Ctrl+R を実際に押して反映を確認) は Task 004 の Pilot テストでカバーする。

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:274` — 既存 `action_reload` (差し替え対象)
  - `src/aidd_fv/commands/tui_app.py:303` — 既存 `_refresh_tree_git_status` (再利用候補)
  - `src/aidd_fv/commands/tui_worktree_switch.py` — 委譲モジュールの実装参考
  - `src/aidd_fv/commands/widgets/explorer_tree.py:97` — `refresh_git_status`
  - `src/aidd_fv/commands/widgets/explorer_tree.py:156` — `reveal_path`
- 実装のヒント:
  - Textual の `App.run_worker(coro, exclusive=False)` で非同期再展開を実行。`exclusive=True` だと連打時に前 worker がキャンセルされ、reveal_path が中途半端になる可能性 → `False` を選ぶ
  - `_collect_expanded_paths` の結果はメソッド冒頭でスナップショット取得し、worker クロージャに `list(...)` でコピーして渡す
  - ループ内 `with contextlib.suppress(Exception): tree.reveal_path(p)` で失敗を握りつぶす (PRD §8.1 リスク対策)
  - `app._try_query(WidgetCls)` のヘルパは既存 `tui_app.py` で多用されており、`None` を返すパターンに揃える
- 注意事項:
  - 既存 `action_reload` を直接差し替える際、外部エディタ復帰時の `pane.reload()` 呼び出し (`tui_app.py:338`) は **対象外** (PRD §3.1 除外スコープ)
  - `tree.refresh_git_status()` は worker の中で呼ぶ (既存 `_refresh_tree_git_status` は同期文脈なのでこの場面では使わない)
  - `GitInfoPanel.refresh_status()` は worker 外でも内でも良いが、PRD 疑似コードに合わせ worker 外 (sync) で呼ぶ

## Files

- 新規: `src/aidd_fv/commands/tui_full_reload.py` (Task 002 で作成済みなら追記)
- 変更: `src/aidd_fv/commands/tui_app.py` (`action_reload` を委譲版に差し替え)
- テスト: `tests/test_tui_full_reload.py` (新規; Task 004 の Pilot テストと別ファイルでも統合でも可)
