---
id: "004"
title: "永続化連携と splitter リサイズガード"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: 永続化連携と splitter リサイズガード

## Goal

トグル時に `right_visible` を `_pending_config` に反映し、500ms debounce で `config.yaml` に保存する。右ペイン非表示中の `on_splitter_resized` で `right_width` が誤って 0 や狭小値で上書きされないようガードする。

## Interfaces

```python
# 🔵 _schedule_save_pane_state（T003 のスタブを本実装に差し替え）
def _schedule_save_pane_state(self) -> None:
    base = self._pending_config or self._loaded_cfg
    self._pending_config = dataclasses.replace(
        base,
        right_visible=self._right_visible,
    )
    self._restart_save_timer()  # 既存ヘルパ名に合わせる

# 🔵 on_splitter_resized のガード
def on_splitter_resized(self, event: Splitter.Resized) -> None:
    if not self._right_visible and event.target_id == "splitter-right":
        # 右ペイン非表示中の右 splitter リサイズイベントは無視
        return
    # ... 既存ロジック ...
    # _pending_config を構築する箇所で必ず right_visible を含める
    self._pending_config = AppConfig(
        version=...,
        tree_width=new_tree_w,
        right_width=new_right_w if self._right_visible else self._loaded_cfg.right_width,
        right_visible=self._right_visible,
    )
```

## Test Strategy

- [ ] トグル → 500ms 待機 → `config.yaml` に `panes.right_visible: false` が書かれている
- [ ] トグル直後（debounce 中）に再トグル → 最終状態のみ保存（既存 debounce の挙動継承）
- [ ] 非表示状態でアプリ正常終了 → 起動時に `cfg.right_visible == False` 復元、右ペイン非表示
- [ ] 表示状態で splitter ドラッグ → `right_width` 更新 + `right_visible: true` 維持
- [ ] 非表示状態で（仮に）splitter リサイズイベントが発火しても `right_width` は変更されない
- [ ] `_loaded_cfg.right_width=40` を初期値にロードし閉→開を行うと、`_last_right_width` に保持された 40 で再表示

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` の `_pending_config`, `_save_timer`, `_schedule_save_config`, `_flush_save`, `on_splitter_resized`
  - `src/aidd_fv/services/config.py` の `AppConfig` (frozen) — `dataclasses.replace` で更新
- 実装のヒント:
  - `AppConfig` が `frozen=True` のため必ず `dataclasses.replace` を使う
  - `_loaded_cfg` を `__init__` または `on_mount` で参照可能な属性として保持しておくと `_schedule_save_pane_state` の base 候補が増えて安全
  - 既存 `_schedule_save_config` を流用できるなら統合する（重複実装を避ける）
- 注意事項:
  - `display=False` の widget は通常 resize イベントを発火しないが、防御的にガードを入れることでエッジケース耐性を確保
  - debounce のタイマーは既存と共有（複数タイマー作らない）

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_pane_size.py` または `tests/test_tui_app_toggle.py`
- テスト: `tests/test_config_service.py`（roundtrip ケースは task-001 でカバー済み、ここでは追加不要）
