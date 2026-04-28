---
id: "011"
title: "TuiApp.on_mount で git_height / collapsed 状態を復元"
status: done
priority: 2
dependencies: ["008", "009"]
estimated_complexity: medium
---

# Task: TuiApp.on_mount で git_height / collapsed 状態を復元

## Goal

起動時に `cfg.git_height` を `clamp_heights` 経由で `#git.styles.height` に反映し、`cfg.git_collapsed` / `cfg.ai_collapsed` で `.collapsed` クラスを付与する。両方 True の不正状態は `ai_collapsed` を False に矯正してログ警告する。

## Interfaces

```python
class TuiApp(App):
    _last_git_height: int | None = None  # 🔵 NEW
    _last_ai_height: int | None = None   # 🔵 NEW

    def on_mount(self) -> None:
        """🔵 既存処理に追加。"""
        # ... 既存: cfg load, theme, right_visible 復元 ...
        cfg = self._loaded_cfg
        if cfg is None:
            return

        # 🔵 git_height 復元
        if cfg.git_height is not None:
            terminal_h = self.size.height
            git = self.query_one("#git")
            git.styles.height = clamp_heights(cfg.git_height, terminal_h)
            self._last_git_height = cfg.git_height

        # 🔵 mutual exclusion 矯正 (両方 True → ai_collapsed=False)
        git_collapsed = cfg.git_collapsed
        ai_collapsed = cfg.ai_collapsed
        if git_collapsed and ai_collapsed:
            self.log.warning(
                "config.yaml の git_collapsed と ai_collapsed が両方 True。"
                "ai_collapsed を False に矯正します。"
            )
            ai_collapsed = False

        # 🔵 .collapsed 付与
        if git_collapsed:
            self.query_one("#git").add_class("collapsed")
        if ai_collapsed:
            self.query_one("#ai").add_class("collapsed")

        # 🔵 ボタンラベル更新
        update_collapse_button_labels(self)
```

> 信号機: 全 🔵

## Test Strategy

- [ ] `cfg.git_height = 12` で起動時に `#git.styles.height` が 12 (端末高さに対し clamp 済み) になる
- [ ] `cfg.git_height = None` で起動時に `#git` の高さは CSS デフォルト (1fr 等分相当) のまま
- [ ] `cfg.git_collapsed = True` で起動時に `#git.has_class("collapsed") == True`、ボタンが ▲
- [ ] `cfg.ai_collapsed = True` で起動時に `#ai.has_class("collapsed") == True`、ボタンが ▼
- [ ] `cfg.git_collapsed = True, ai_collapsed = True` で起動すると `ai_collapsed` が False に矯正、警告ログが出る
- [ ] 端末高さが小さい (例: 10 行) 場合でも `clamp_heights` でクランプされクラッシュしない
- [ ] 旧 `config.yaml` (新キー無し) でも回帰なく起動できる

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` の `on_mount` (現実装の右ペイン復元処理)
  - `src/aidd_fv/services/config.py` の `clamp_heights` (Task 004)
  - `src/aidd_fv/commands/tui_pane_state.py` の `update_collapse_button_labels` (Task 008)
- 実装のヒント:
  - `_last_git_height` を `cfg.git_height` で初期化しておくと、後の collapse → expand で復元できる
  - `self.size.height` は compose 直後はゼロのことがある → `on_mount` 内で取得するか `call_after_refresh` を活用
- 注意事項: 警告ログは `self.log` (Textual の logger) を使うか `logging` 標準モジュールか統一する (既存パターン踏襲)

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_pane_collapse_state.py` または `tests/test_pane_collapse_e2e.py` (Task 012/013) で復元シナリオを検証
