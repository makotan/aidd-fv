---
id: "005"
title: "watch_theme 追加と _make_pending_config ヘルパ抽出"
status: done
priority: 2
dependencies: ["003", "004"]
estimated_complexity: medium
---

# Task: watch_theme 追加と _make_pending_config ヘルパ抽出

## Goal

`TuiApp.watch_theme(old: str, new: str)` を実装してテーマ変更時に既存 500ms debounce save パイプラインへ乗せる。さらに `on_splitter_resized` / `_schedule_save_pane_state` の `_pending_config` 構築箇所を `_make_pending_config(...)` ヘルパに集約し、どの保存トリガーからでも `theme=self.theme` が必ず含まれるようにして「片方の保存で theme が消える」事故を防ぐ。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py

def _make_pending_config(
    self,
    *,
    tree_width: int | None,
    right_width: int | None,
    right_visible: bool,
) -> AppConfig:
    """🟡 全 save トリガー共通の AppConfig 構築ヘルパ。
    theme は常に self.theme を採用する（テーマだけ pending 構築箇所で消えるのを防ぐ）。
    """
    return AppConfig(
        version=CURRENT_VERSION,
        tree_width=tree_width,
        right_width=right_width,
        right_visible=right_visible,
        theme=self.theme,
    )


def watch_theme(self, old: str, new: str) -> None:                # 🔵 新規
    """Textual reactive: App.theme が変わったら debounce save をスケジュール。

    base = self._pending_config or self._loaded_cfg を起点に
    theme=new だけを差し替えて pending を組む。
    """
    base = self._pending_config or self._loaded_cfg
    if base is None:
        # compose 直後等で loaded_cfg 未確定の場合の保険
        base = AppConfig(
            version=CURRENT_VERSION,
            tree_width=None,
            right_width=None,
            right_visible=self._right_visible,
            theme=new,
        )
    self._pending_config = dataclasses.replace(base, theme=new)
    self._restart_save_timer()
```

`on_splitter_resized` の置き換え:

```python
# 既存の AppConfig(...) 直接構築を置き換え
self._pending_config = self._make_pending_config(
    tree_width=tree_w,
    right_width=right_w,
    right_visible=self._right_visible,
)
```

`_schedule_save_pane_state` の整合性:

```python
# 既存ロジックは dataclasses.replace で base から right_visible のみ差し替える形で
# theme は base 経由で自然に維持されるため、構造変更不要。
# ただし base が None の場合の AppConfig 直接構築には theme=self.theme を追加する。
```

> 信号機: `_make_pending_config` 抽出 🟡（PRD §6 で「するとよい」と推奨）／ `watch_theme` 🔵（PRD §3.1.5 で完全仕様化）／ `dataclasses.replace` パターン 🔵（既存 `_schedule_save_pane_state` で確立済み）

## Test Strategy

- [ ] `app.theme = "dracula"` 代入後 500ms 経過すると `config.yaml` に `theme: dracula` が書かれる
- [ ] `app.theme` を 100ms 間隔で 5 回連打しても save は 1 回に集約される（debounce 確認）
- [ ] テーマ変更後に splitter をドラッグしても、debounce flush 時に theme が消えていない（`_make_pending_config` 経由で `theme=self.theme` が維持されることを確認）
- [ ] splitter リサイズ → 直後にテーマ変更 → 500ms flush で yaml に最新の tree_width / right_width / theme がすべて含まれる
- [ ] 右ペイントグル（Ctrl+B）→ 500ms flush で theme が消えていない（`_schedule_save_pane_state` の base 経由維持）
- [ ] `on_unmount` の最終 flush で theme が yaml に保存される（既存 `on_unmount` の `_flush_save` で完了することを確認）
- [ ] watch_theme 内の `base` が None になる極端ケース（compose 直後）でも例外なく pending が構築される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:153-171`（`on_splitter_resized` で `AppConfig(...)` を直接構築）
  - `src/aidd_fv/commands/tui_app.py:189-204`（`_restart_save_timer` / `_flush_save`）
  - `src/aidd_fv/commands/tui_app.py:394-413`（`_schedule_save_pane_state`、`dataclasses.replace` パターンの先行例）
- 実装のヒント:
  - `watch_theme` のシグネチャは Textual の reactive 規約に従い `(self, old: str, new: str) -> None`
  - `_make_pending_config` は self.theme を毎回参照する（reactive なので最新値が取れる）
  - `on_splitter_resized` の置き換えだけで「splitter 後に theme が消える」事故を防げる
  - `_schedule_save_pane_state` は既に `dataclasses.replace(base, right_visible=...)` を使っており、base が `_pending_config or _loaded_cfg` のため theme は自然に継承される。`base is None` の `AppConfig(...)` 直接構築箇所のみ `theme=self.theme` を追加する
- 注意事項:
  - タスク 004 で `on_mount` 内の `self.theme = cfg.theme` 代入が watch_theme を発火させ「起動直後に同じ値で save が走る」現象が起きる。実害は小さい（同じ値が再書き込みされるだけで yaml は変わらない）が、気になる場合は `watch_theme` 冒頭で `if old == new: return` で早期 return しても良い（任意）
  - `dataclasses` import は既存ファイルで済んでいる（L20 付近）

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`（`_make_pending_config` 追加 / `watch_theme` 追加 / `on_splitter_resized` の AppConfig 直接構築をヘルパ呼び出しに置換 / `_schedule_save_pane_state` の `base is None` 経路に theme 追加）
- テスト: `tests/test_tui_app_e2e.py` または `tests/test_tui_app_pane_persistence.py`（テーマ変更 save / debounce 集約 / splitter+theme 同居 / トグル+theme 維持 の 4-6 ケース）
