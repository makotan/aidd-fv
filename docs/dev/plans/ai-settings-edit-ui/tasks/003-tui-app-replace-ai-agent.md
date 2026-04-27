---
id: "003"
title: "TuiApp.replace_ai_agent と action_show_help 拡張"
status: done
priority: 2
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: TuiApp.replace_ai_agent と action_show_help 拡張

## Goal

`TuiApp` に `replace_ai_agent() -> None` を新設し、Save 後の動的 agent 差し替え経路を完成させる (PRD F4 / F5 / §5.3)。同時に `action_show_help()` から `HelpScreen` 生成時に `app_config=self._loaded_cfg` を伝搬する。`replace_ai_agent` は **CLI override を渡さず純粋に `self._ai_config` から再生成**する (PRD F5: CLI override は初期 agent 生成にのみ適用)。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py
class TuiApp(App[None]):
    def replace_ai_agent(self) -> None:
        """🔵 self._ai_config から create_ai_agent(enabled=True) で AIAgent を再生成し、
        self._agent と AIChatPanel._agent を差し替える。

        - CLI override は適用しない (provider_override / base_url_override / model_override 全て None)
        - 再生成結果が None (cloud 経路で env キー無し等) の場合は AIChatPanel.set_agent(None) で
          disabled モードへ遷移
        - メインスレッドから呼ぶこと (set_agent の前提に従う)
        """

    def action_show_help(self) -> None:
        """🔵 既存実装に app_config=self._loaded_cfg を追加伝搬 (PRD §5.3)。"""
```

- 信号機: 上記すべて 🔵 (PRD で明示)。

## Test Strategy

- [ ] `replace_ai_agent` 呼出で `create_ai_agent(self._ai_config, enabled=True)` が呼ばれる (`provider_override=None`, `base_url_override=None`, `model_override=None`)
- [ ] `replace_ai_agent` 呼出後、`self._agent` が新インスタンスに差し替わる (返り値が `None` でも反映される)
- [ ] `replace_ai_agent` 呼出後、`AIChatPanel.set_agent` が新 agent を引数として呼ばれる
- [ ] `create_ai_agent` が `None` を返した場合、`AIChatPanel.set_agent(None)` が呼ばれ Input が disabled になる (cloud 切替で env キー無しのケース)
- [ ] `AIChatPanel` がマウントされていない (`_try_query` が None) ケースでも `replace_ai_agent` がクラッシュしない
- [ ] `?` 押下 → `HelpScreen` が `app_config=self._loaded_cfg` を受け取って push される (Pilot で `query_one(HelpScreen)._app_config is app._loaded_cfg`)
- [ ] エッジケース: `self._ai_config is None` のとき `create_ai_agent(None, enabled=True)` が呼ばれ既定 AIConfig() で local 経路が試行される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:343-356` (`action_show_help`)
  - `src/aidd_fv/commands/tui_app.py:88-123` (`__init__` の `_ai_config` / `_loaded_cfg` 保持箇所)
  - `src/aidd_fv/services/ai_agent.py:231-304` (`create_ai_agent` シグネチャ)
- 実装のヒント:
  - `replace_ai_agent` は `_try_query(AIChatPanel)` で取得し `set_agent` を呼ぶ
  - `create_ai_agent` の引数は `(self._ai_config, enabled=True)` のみ。override は **意図的に渡さない**
  - `self._loaded_cfg` は `on_mount` 内で必ず代入されるため `action_show_help` 時点では非 None を期待してよいが、念のため `app_config=self._loaded_cfg` (None でも HelpScreen 側が受領可能) を渡すだけでよい
- 注意事項:
  - `replace_ai_agent` は **メインスレッドから呼ばれる前提**。Save 経路 (タスク 007) で `self.app.replace_ai_agent()` を `Button.Pressed` ハンドラ内から直接呼べばよい
  - 現行の `_call_agent_worker` は古い `self._agent` を参照したまま完走する (PRD §8 リスク表)。本タスクで worker キャンセル等は導入しない

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_help.py` (`action_show_help` で `app_config` 伝搬), `tests/test_tui_app_replace_ai_agent.py` (新規 — `replace_ai_agent` 単体)
