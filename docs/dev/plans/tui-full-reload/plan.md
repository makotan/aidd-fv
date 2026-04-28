# Plan: tui-full-reload

> 元 PRD: `.dcs/20260428170910_directory_full_reload/prd.md`
> モード: Lightweight

## Requirements Summary

`aidd-fv tui` の `Ctrl+R` を「ファイルビューのみ再読込」から「TUI 全体の状態同期」に拡張する。
TUI を再起動せず、外部ツール (git/IDE/スクリプト等) によるファイルシステム変更を反映するための単一キー操作を提供する。

スコープ:

- やる:
  - `Ctrl+R` 一回で以下を同期:
    1. ファイルビュー再読込 (`FileViewPane.reload()`) — 既存動作の維持
    2. ディレクトリツリー再列挙 (`_ExplorerTree.reload()`)
    3. ツリー git ステータス更新 (`_ExplorerTree.refresh_git_status()`)
    4. git パネル更新 (`GitInfoPanel.refresh_status()`)
    5. 検索結果パネルのクリア (`SearchResultPanel.clear()`、新メソッド)
  - ツリー展開状態の best-effort 保持と、`current_path` 選択の復元
  - reload 中に外部で削除されたパスは黙って無視 (例外を投げない)
- やらない:
  - `e` (外部エディタ) 復帰後の同等処理拡張 (現状維持)
  - watchdog 等によるファイル監視・自動リロード
  - 別キーバインド (F5, Ctrl+Shift+R 等) の追加

## Design Overview

### 影響箇所

- `src/aidd_fv/commands/tui_app.py` — `action_reload()` を拡張
- `src/aidd_fv/commands/widgets/search_result_panel.py` — `clear()` メソッド新設
- 新規 (任意): `src/aidd_fv/commands/tui_full_reload.py` — フローを切り出し
  - 既存 `tui_worktree_switch.py` の委譲パターンに揃える
- ヘルパ: `_collect_expanded_paths()` を `tui_app.py` または新規モジュールに追加

### 新規/変更インターフェース (信号機付き)

```python
# 🔵 SearchResultPanel に追加 (PRD §5.3 に明示)
class SearchResultPanel(Vertical):
    def clear(self) -> None:
        """検索結果を初期表示 (空セクション + error 非表示) に戻す。

        - _file_hits_by_idx / _grep_hits_by_idx をクリア
        - #files / #matches の OptionList を clear_options() で空に
        - #keyword-header を空文字に
        - _set_error_visible(False) / _set_results_visible(False) を呼ぶ
        """
```

```python
# 🟡 helper (配置先は tui_app.py 直下 or 新規 tui_full_reload.py に切り出し)
def _collect_expanded_paths(tree: _ExplorerTree) -> list[Path]:
    """現在展開されているノードのパス一覧を返す。サブツリーも再帰的に列挙する。"""
```

```python
# 🔵 拡張: TuiApp.action_reload (PRD §5.3 疑似コード参照)
def action_reload(self) -> None:
    # 1. ファイルビュー再読込
    # 2. ツリー展開状態を退避
    # 3. ツリー再列挙 (非同期 worker) → 完了後に展開復元 + current_path reveal
    #    + tree.refresh_git_status()
    # 4. GitInfoPanel.refresh_status()
    # 5. SearchResultPanel.clear()
```

### データフロー

```
Ctrl+R
  └─> TuiApp.action_reload()
        ├─ FileViewPane.reload()          (sync)
        ├─ _collect_expanded_paths(tree)  (sync, snapshot)
        ├─ run_worker(_restore_tree())    (async)
        │     ├─ await tree.reload()
        │     ├─ for p in expanded: tree.reveal_path(p)  # suppress Exception
        │     ├─ tree.reveal_path(current_path)          # suppress Exception
        │     └─ tree.refresh_git_status()
        ├─ GitInfoPanel.refresh_status()  (sync)
        └─ SearchResultPanel.clear()      (sync)
```

ツリー再列挙は Textual の `DirectoryTree.reload()` が非同期のため worker 内で完結させる。
file/git/search の同期処理は worker の完了を待たずに即時実行される (UI 応答性のため)。

### 信号機

- 🔵 `SearchResultPanel.clear()` API 形状 — PRD §5.3 で具体的に指示
- 🔵 `action_reload` の 5 ステップ構成 — PRD §5.3 疑似コードで指示
- 🟡 `_collect_expanded_paths` の配置先 — PRD §6.1 タスク 2 で「`tui_app.py` または `explorer_tree.py`」と幅がある
- 🟡 ヘルパファイル切り出し (`tui_full_reload.py`) — PRD §4.4 で「推奨」だが必須ではない
- 🔴 reload worker の `exclusive` 指定 — PRD 疑似コードは `exclusive=False`。連打時の挙動は best-effort で許容する想定

## Task Dependency Graph

```
001 (SearchResultPanel.clear)         ──┐
                                        ├─> 003 (action_reload 拡張) ─> 004 (テスト) ─> 005 (ドキュメント)
002 (_collect_expanded_paths helper)  ──┘
```

| Task | Title | Deps |
|------|-------|------|
| 001 | `SearchResultPanel.clear()` を追加 | — |
| 002 | ツリー展開ノード列挙ヘルパ追加 | — |
| 003 | `TuiApp.action_reload` を全体リロードに拡張 | 001, 002 |
| 004 | Pilot 統合テスト追加 | 003 |
| 005 | README / context.md のドキュメント更新 | 003 |

## Cross-Plan Dependencies

なし。既存 Plan (`view-diff-header-bar`, `pane-arrow-toggle-fix` 等) の API は使用するが変更しない。

## Notes

- 後方互換: `Ctrl+R` キーバインド自体は不変。挙動が「ファイルのみ」→「全体」に拡大される非破壊的変更。
- 将来検討: FS イベント駆動の自動リロード、リロード進捗の通知 (PRD §3.2 フェーズ2)。
