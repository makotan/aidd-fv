---
id: "006"
title: "TuiApp の 3 つのフックから tree.refresh_git_status を呼ぶ"
status: done
priority: 3
dependencies: ["004"]
estimated_complexity: low
---

# Task: TuiApp の 3 つのフックから tree.refresh_git_status を呼ぶ

## Goal

既存の `on_mount` / `action_refresh_git` / `on_file_view_pane_saved` の各フック
末尾に `_ExplorerTree.refresh_git_status()` 呼び出しを 1 行ずつ追加し、起動時 /
Ctrl+G / 保存後の 3 経路で tree の色が更新されるようにする (FR-03)。

## Interfaces

```python
# src/agent_tsumiki/commands/tui_app.py の TuiApp に対する差分

def on_mount(self) -> None:                              # 🔵 既存メソッド
    # ... 既存処理 (load_config / 幅設定) はそのまま ...

    # 🔵 PRD §5.3: 起動時から git 色を反映させる。
    self._refresh_tree_git_status()

def action_refresh_git(self) -> None:                    # 🔵 既存メソッド
    # ... 既存処理 (panel.refresh_status) はそのまま ...

    # 🔵 PRD FR-03
    self._refresh_tree_git_status()

def on_file_view_pane_saved(self, event: FileViewPane.Saved) -> None:  # 🔵 既存
    # ... 既存処理 (panel.refresh_status) はそのまま ...

    # 🔵 PRD FR-03
    self._refresh_tree_git_status()

def _refresh_tree_git_status(self) -> None:              # 🟡 ヘルパ
    """3 経路から共通で呼ぶ薄いヘルパ。tree が未マウントの場合は無視。"""
    try:
        tree = self.query_one(_ExplorerTree)
    except Exception:
        return
    tree.refresh_git_status()
```

> 信号機: 既存メソッドへの 1 行追加は 🔵 (PRD §5.3 で経路明示)。
> `_refresh_tree_git_status` のヘルパ化は 🟡 (重複削減のための妥当な抽出)。

## Test Strategy

- [ ] `on_mount` 完了後、`_ExplorerTree._status_map` が初期 `{}` から
      実 git status の内容に置き換わっている (一時 git リポで pilot)
- [ ] `action_refresh_git` 呼出後、`tree.refresh_git_status` が呼ばれることを
      `monkeypatch` でアサート (既存 `panel.refresh_status` 呼出も維持されている)
- [ ] `on_file_view_pane_saved` (FileViewPane.Saved post 後) に
      `tree.refresh_git_status` が呼ばれる
- [ ] tree が未マウント時 (compose 完了前) は例外を投げず無音で抜ける
      (既存 `action_refresh_git` の `try/except` パターンと同じ防御)
- [ ] 既存テスト (`tests/test_tui_app_layout.py`, `test_tui_app_pane_size.py`,
      `test_tui_app_e2e.py`) が緑のまま (NFR-03)
- [ ] 非 git ディレクトリで `agent-tsumiki tui` 起動しても落ちない
      (タスク 001 で空辞書を返すため、本タスクでは追加防御不要)

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py:210-220` `on_mount`
  - `src/agent_tsumiki/commands/tui_app.py:302-307` `action_refresh_git`
  - `src/agent_tsumiki/commands/tui_app.py:310-315` `on_file_view_pane_saved`
- 実装のヒント:
  - 既存の `action_refresh_git` / `on_file_view_pane_saved` の `try/except` ガード
    パターンに揃える。
  - `on_mount` は既存処理 (load_config + 幅設定) を全て実行した **後** に呼ぶ
    (config 読込で例外が出ても tree color が出ない方が良いため)。
- 注意事項:
  - `_ExplorerTree` クラスは tui_app.py の同一モジュール内にあるので import 不要。
  - `tree.refresh_git_status()` は同期呼出。Textual の async タスクとして wrap
    しない (タスク 001 で内部的に subprocess を呼ぶが、1 万ファイルでも 1 秒以内の
    NFR-01 を満たすので UI ブロックは許容)。
  - **既存挙動を変えない**: 既存処理を移動・削除しないこと。

## Files

- 新規: -
- 変更:
  - `src/agent_tsumiki/commands/tui_app.py` (TuiApp の 3 メソッド + ヘルパ)
- テスト:
  - 既存 `tests/test_tui_app_layout.py` または `tests/test_tui_app_e2e.py` に
    追記、または新規 `tests/test_tui_app_tree_git_wiring.py`
