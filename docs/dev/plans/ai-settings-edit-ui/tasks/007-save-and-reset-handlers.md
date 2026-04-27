---
id: "007"
title: "Save/Reset ハンドラと replace_ai_agent 連携"
status: done
priority: 2
dependencies: ["003", "005", "006"]
estimated_complexity: medium
---

# Task: Save/Reset ハンドラと replace_ai_agent 連携

## Goal

Save / Reset ボタンのハンドラを実装し、`config.yaml` 永続化と動的 agent 差し替えのループを完成させる (PRD F3 / F4 / F6 / §5.3)。Save 時は **直前の Test で同一フォーム値が成功している場合のみ**実行し、`AppConfig` の AI 以外フィールド (version / panes / theme) を破壊しない。Reset は `_initial_ai_config` のスナップショットへフォームを戻し、Test 成功フラグもクリアする。`TuiApp._ai_config` も Save 後に更新し、その後の `replace_ai_agent` で最新値が再生成に使われるようにする。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py (HelpScreen クラスへ追加)

def _on_save_pressed(self) -> None:
    """🔵 PRD F3:
    1. _test_ok_for_values が現フォーム値タプルと一致しなければ no-op (Save は disabled のはずだが防御的に)
    2. values = self._current_form_values()
    3. ai_for_save = build_ai_config_for_save(values)         # api_key opt-in
       ai_for_runtime = build_ai_config_for_runtime(values)   # api_key 常時保持
    4. base_cfg = self._app_config or load_config()[0]
    5. new_cfg = dataclasses.replace(base_cfg, ai=ai_for_save)
    6. save_config(new_cfg)
    7. self._app_config = new_cfg
    8. self.app._ai_config = ai_for_runtime  # type: ignore[attr-defined]
    9. self.app.replace_ai_agent()
    10. status 行 "Saved to <config_path>"
    """

def _on_reset_pressed(self) -> None:
    """🔵 PRD F6: フォームを _initial_ai_config に戻し、_test_ok_for_values=None,
    Save disabled, status 行を "テスト未実行" 等の中立文言に戻す。"""
```

> 信号機: すべて 🔵 (PRD F3 / F6 / §5.3 で挙動を明示)。

## Test Strategy

- [ ] **Save 正常系**: Test 成功直後のフォーム値そのままで Save → `save_config` が 1 回呼ばれる
- [ ] **YAML 内容**: チェック ON で `local_api_key="my-key"` を入力 → YAML 上 `ai.local.api_key: my-key` が出力される
- [ ] **YAML 内容**: チェック OFF で `local_api_key="my-key"` を入力 → YAML 上 `ai.local.api_key` キーが省略される (`save_config` 既存仕様: 空文字なら省略)
- [ ] **AppConfig 保持**: 既存 `version` / `tree_width` / `right_width` / `right_visible` / `theme` は Save 前後で破壊されない (`AIConfig` 部分のみ差し替わる)
- [ ] **Test 後の編集で Save 再 disabled**: Test 成功 → Input 編集 → Save ボタン押下 → no-op (タスク 005 の `_on_form_changed` で disabled になっていることをテスト側で確認)
- [ ] **agent 再生成**: Save 成功後、`TuiApp.replace_ai_agent` が呼ばれる → `TuiApp._agent` が新インスタンスに差替、`AIChatPanel.set_agent` 呼出 (タスク 003 と連動)
- [ ] **チェック OFF でもセッションは効く**: チェック OFF で `local_api_key="my-key"` 入力 → Save → `TuiApp._ai_config.local.api_key == "my-key"` (ランタイム値) になっており、再生成された agent はその key で動く
- [ ] **status 行**: Save 成功で `Saved to <config_path>` を表示。生 api_key を含めない
- [ ] **Reset**: 編集後に Reset → `#ai-form-local-base-url` などのフォーム値が `_initial_ai_config` の値に戻る、`#ai-form-save` が disabled、status 行が `テスト未実行`
- [ ] **app_config フォールバック**: `HelpScreen(app_config=None)` で Save → `load_config()[0]` がベースに使われ、それでも `version` / `panes` 系が破壊されない
- [ ] **HelpScreen 閉じても破棄**: 編集中に ESC で閉じる → `config.yaml` は変更されない (PRD F7)
- [ ] **api_key マスキング**: Save 失敗時のエラーメッセージに生 api_key を含めない (NFR-004)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:396-463` (`save_config` の atomic write 経路 / `api_key` 空省略仕様)
  - `src/aidd_fv/services/config.py:309-393` (`load_config` の戻り値構造)
  - `src/aidd_fv/commands/tui_app.py:88-123` (`_ai_config` 保持位置 / `_loaded_cfg`)
  - タスク 004 で新設した `build_ai_config_for_save` / `build_ai_config_for_runtime`
  - タスク 003 で新設した `TuiApp.replace_ai_agent`
- 実装のヒント:
  - `import dataclasses` 経由で `dataclasses.replace(base_cfg, ai=ai_for_save)` を構築
  - `self.app` は `TuiApp` を返す。`self.app._ai_config = ai_for_runtime` の代入で型エラーが出る場合は `cast(TuiApp, self.app)._ai_config = ...` か `setattr` で
  - `OSError` は `save_config` が re-raise するため、try/except で捕捉して status 行に `Save failed: <type>` を表示 (生 api_key を含めない汎用文言)
  - `_app_config` 更新後は `_loaded_cfg` も同期しておく（次回 Save 時のベースとして整合させる）
- 注意事項:
  - **CLI override は再生成では使わない**: `TuiApp.replace_ai_agent` (タスク 003) が `provider_override=None / base_url_override=None / model_override=None` で再生成するため、`self.app._ai_config` を更新するだけでよい (PRD F5)
  - `_test_ok_for_values` の比較は **現フォーム値タプル**との完全一致で判定。Save 押下時点でユーザが編集していれば一致しないので no-op (防御的)
  - `_loaded_cfg` の同期: `TuiApp._loaded_cfg = new_cfg` も合わせて更新するとペイン状態 save 経路 (`tui_pane_state`) との整合性が取れる。ただし `tui_pane_state.make_pending_config` は `_loaded_cfg.theme` を参照するので、`new_cfg` で上書きしても `theme` は維持されている (`replace(base_cfg, ai=...)` のため) — 安全
  - Save 直後の `_initial_ai_config` 更新: 仕様上は次回 Reset で「最後に保存した値」へ戻すべきか「最初に開いた値」へ戻すべきか曖昧だが、PRD §5.4 のフローでは Save 後に閉じる流れなので、本タスクでは **Save 後は `_initial_ai_config` を新値で更新する** ことで Reset の挙動を直感的にする (Save 後に編集 → Reset で Save 値に戻る)

## Files

- 新規: なし
- 変更:
  - `src/aidd_fv/commands/widgets/help_screen.py`
- テスト:
  - `tests/test_help_screen.py` (Reset 単体)
  - `tests/test_help_screen_save.py` (新規 — Save の YAML ラウンドトリップ + replace_ai_agent 呼出)
