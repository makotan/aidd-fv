---
id: "004"
title: "on_mount での theme 復元と不正値防御"
status: done
priority: 2
dependencies: ["002"]
estimated_complexity: medium
---

# Task: on_mount での theme 復元と不正値防御

## Goal

`TuiApp.on_mount` で `cfg.theme is not None` のとき `self.theme = cfg.theme` を try/except で適用し、起動時にユーザの選んだ配色を復元する。Textual が知らないテーマ名を渡されて例外が投げられても TUI 起動は継続し、`_notify_error` で警告のみ出す（保存値はそのまま維持）。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py

def on_mount(self) -> None:
    cfg, warnings = load_config()
    # ...既存の幅復元 / right_visible 復元処理...

    # 🔵 新規: theme 復元 (PRD §3.1.4)
    if cfg.theme is not None:
        try:
            self.theme = cfg.theme              # 🔵 Textual reactive
        except Exception as exc:                # 🔵 不正テーマ名を防御
            self._notify_error(f"theme 復元失敗: {exc}")
        # 失敗しても _loaded_cfg.theme は cfg.theme のまま維持する
        # (= ユーザが再度有効なテーマを選ぶまで、yaml 内の不正値を上書きしない)

    # 既存: warnings 通知 / _refresh_tree_git_status はその後
```

`_loaded_cfg` への theme 反映:

```python
# 既存の dataclasses.replace で幅を反映する箇所で theme も含める:
self._loaded_cfg = dataclasses.replace(
    cfg, tree_width=tree_w, right_width=right_w
)
# cfg.theme は dataclasses.replace で自動継承されるため追加変更不要 🔵
```

> 信号機: 🔵（PRD §3.1.4 の受入基準で完全に仕様化）／ try/except の例外型は Textual 実装依存のため Exception で広めに捕捉 🟡

## Test Strategy

- [ ] `config.yaml` に `theme: nord` が保存されていれば、起動後 `app.theme == "nord"` になる
- [ ] `cfg.theme is None` のとき `self.theme` を触らず、Textual 既定テーマが使われる（`app.theme` が Textual デフォルト値のまま）
- [ ] 不正なテーマ名（例: `theme: "this-theme-does-not-exist"`）でも TUI が起動成功し、エラー通知のみ出る（クラッシュしない）
- [ ] 不正テーマでも `_loaded_cfg.theme` は元の不正値のまま保持される（後続 save で勝手に上書きされない）
- [ ] 既存 `on_mount` の幅復元 / right_visible 復元 / warnings 通知の挙動は変わらない（既存テスト全 pass）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:123-151`（`on_mount` 本体）
  - 特に L149-150 の `if warnings: self._notify_error(...)` パターン → theme 失敗時もこれと同じヘルパを使う
  - `tests/test_tui_app_e2e.py`（既存 E2E テストの構造を踏襲）
- 実装のヒント:
  - theme 適用は `_loaded_cfg = dataclasses.replace(...)` よりも後段に置くと、self.theme 設定中の例外が `_loaded_cfg` を不整合にしない
  - `self.theme` 代入は Textual の `App.theme` reactive を発火させるため、本タスク完了後にタスク 005 の `watch_theme` が動くと「起動時の self.theme = cfg.theme」も watch 経由で再保存される循環が起きうる。タスク 005 で同値スキップ等で対処する（本タスクはまず素直に代入する）
  - except 句は `except Exception as exc:` で広めに捕捉（Textual の例外型は内部実装に依存して変動するため）
- 注意事項:
  - `_notify_error` は L290-291 で既存ヘルパ化されている
  - テストで Pilot を使う場合、`Pilot.app.theme` を起動直後に検証する（`pilot.pause()` 後）

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`（`on_mount` のみ）
- テスト: `tests/test_tui_app_e2e.py`（theme 起動復元 / None 既定 / 不正テーマ防御の 3 ケース追加）
