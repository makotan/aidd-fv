---
id: "006"
title: "Splitter Resized を debounce 保存し on_unmount で flush"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: medium
---

# Task: Splitter Resized を debounce 保存し on_unmount で flush

## Goal

`TuiApp` に `on_splitter_resized` / `_flush_save` / `on_unmount` を実装し、Splitter からのリサイズイベントを 500ms debounce で `save_config()` に流す。アプリ終了時には pending 中の保存を確実に flush する。

## Interfaces

```python
class TuiApp(App[None]):
    # 新規フィールド
    _save_timer: Timer | None = None                          # 🔵
    _pending_config: AppConfig | None = None                  # 🔵
    _SAVE_DEBOUNCE_SEC: float = 0.5                           # 🔵 PRD FR-004

    def on_splitter_resized(self, event: Splitter.Resized) -> None:  # 🔵
        tree_w = self.query_one("#tree").size.width
        right_w = self.query_one("#right").size.width
        self._pending_config = AppConfig(
            version=CURRENT_VERSION,
            tree_width=tree_w,
            right_width=right_w,
        )
        if self._save_timer is not None:
            self._save_timer.stop()
        self._save_timer = self.set_timer(
            self._SAVE_DEBOUNCE_SEC, self._flush_save
        )

    def _flush_save(self) -> None:                            # 🔵
        if self._pending_config is None:
            return
        try:
            save_config(self._pending_config)
        except OSError as exc:
            self._notify_error(f"config.yaml 保存失敗: {exc}")
        finally:
            self._pending_config = None
            self._save_timer = None

    def on_unmount(self) -> None:                             # 🔵
        if self._save_timer is not None:
            self._save_timer.stop()
            self._save_timer = None
        self._flush_save()
```

> Textual のメッセージ命名規則: `Splitter.Resized` は `on_splitter_resized` ハンドラに自動 dispatch される（snake_case 変換）。

## Test Strategy

`tests/test_tui_app_pane_size.py`（005 で作成）に追加。`unittest.mock.patch` で `save_config` を差し替える。

- [ ] Splitter から `Resized` を 1 度 post すると `_pending_config` がセットされ、`_save_timer` が非 None
- [ ] `Resized` を 500ms 内に複数回 post すると、`save_config` は最後の 1 回だけ呼ばれる（`pilot.pause(0.6)` 後 mock の `call_count == 1`）
- [ ] `Resized` 後 500ms 待つと `save_config` が `AppConfig(version=1, tree_width=<#tree.size.width>, right_width=<#right.size.width>)` で呼ばれる
- [ ] `on_unmount` で pending 中の保存が flush される（`Resized` post → 100ms 後にアプリ終了 → `save_config` が 1 回呼ばれる）
- [ ] `on_unmount` で pending 無しの場合 `save_config` は呼ばれない
- [ ] `save_config` が `OSError` を raise すると `_notify_error` が呼ばれ AIChatPanel に保存失敗メッセージが流れる（PRD R-006）
- [ ] roundtrip E2E: アプリ起動 → Splitter ドラッグで tree=50 → アプリ終了 → 設定ファイルを直接読むと `tree_width: 50` が記録されている（XDG_CONFIG_HOME を tmp_path に向けて副作用を分離）

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.py` の既存 `_notify_error`
  - PRD §5.5（擬似コード）, FR-004（debounce 仕様）
- 実装のヒント:
  - `from textual.timer import Timer` を import。`set_timer(delay, callback)` の戻り値が `Timer`
  - 型注釈: `_save_timer: Timer | None = None` をクラス属性として宣言（`__init__` で再初期化）
  - `_pending_config` も `__init__` で `None` に初期化
  - debounce テストは `pilot.pause(0.55)` で 500ms 経過を確認
  - `Splitter.Resized` は実際には `on_mouse_move` で post されるが、テストでは `app.post_message(Splitter.Resized("tree", 50))` で直接送るのが安定
- 注意事項:
  - 005 で追加した import の順序は ruff の `I` ルールでは無効（pyproject.toml `select = ["E", "F"]`）だが、CLAUDE.md ガイドに従って手動で揃える
  - `on_unmount` は Textual の lifecycle hook。アプリの全 widget が unmount される前に呼ばれるため、`query_one` が失敗する可能性がある。`size.width` 系は使わず `_pending_config` のみで保存する設計（既に PRD §5.5 で確定）

## Files

- 変更: `src/agent_tsumiki/commands/tui_app.py`（on_splitter_resized / _flush_save / on_unmount / 関連フィールド追加）
- テスト: `tests/test_tui_app_pane_size.py`（005 で作成済みファイルにテスト追加）
