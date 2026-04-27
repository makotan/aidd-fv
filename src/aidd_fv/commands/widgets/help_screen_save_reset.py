"""🔵 ai-settings-edit-ui task 007: Save / Reset ハンドラの本体。

`HelpScreen` から肥大化を避けるためロジックを切り出した純粋ヘルパ群。
HelpScreen のインスタンスを引数として受け取り、内部状態と Widget を
更新する。HelpScreen 側からは `apply_save` / `apply_reset` を呼ぶ。

PRD: F3 / F4 / F6 / §5.3 / §5.4 / NFR-004。
"""

from __future__ import annotations

import dataclasses
from dataclasses import astuple
from pathlib import Path
from typing import TYPE_CHECKING

from textual.widgets import Checkbox, Input, RadioSet

from aidd_fv.commands.widgets.help_screen_ai_form import (
    build_ai_config_for_runtime,
    build_ai_config_for_save,
)
from aidd_fv.services.config import (
    get_config_path,
    load_config,
    save_config,
)

if TYPE_CHECKING:  # pragma: no cover - 循環 import 回避
    from aidd_fv.commands.widgets.help_screen import HelpScreen


def apply_save(screen: "HelpScreen", status_initial: str) -> None:
    """🔵 task 007 / PRD F3 / F4 / §5.3: Save ボタン押下時の処理本体。

    - 直前の Test で同一フォーム値が成功している場合のみ実行 (防御 no-op)
    - api_key opt-in に応じて YAML 用 / ランタイム用の AIConfig を構築
    - AppConfig は AI 以外フィールドを破壊せず ai のみ差し替え
    - 保存後に TuiApp._ai_config 更新 + replace_ai_agent で agent 再生成
    - 失敗時は status に `Save failed: <type>` を出し生 api_key を漏らさない
    """
    # status_initial は Reset で利用する (Save 経路では不使用)。
    del status_initial

    values = screen._current_form_values()
    # 🔵 防御的 no-op: Save ボタンは Test 成功後のみ enable される想定だが、
    # _on_save_pressed を直接呼ばれた場合や race を考慮して厳密に再判定する。
    if screen._test_ok_for_values is None or screen._test_ok_for_values != astuple(
        values
    ):
        return

    ai_for_save = build_ai_config_for_save(values)
    ai_for_runtime = build_ai_config_for_runtime(values)

    # 🔵 app_config 未指定時は load_config()[0] にフォールバック (PRD F3)。
    if screen._app_config is not None:
        base_cfg = screen._app_config
    else:
        base_cfg, _warnings = load_config()

    new_cfg = dataclasses.replace(base_cfg, ai=ai_for_save)

    try:
        save_config(new_cfg)
    except OSError as exc:
        # 🔵 NFR-004: 生 api_key を含めない汎用文言で status を更新。
        screen._set_status(f"Save failed: {type(exc).__name__}")
        return

    # 🔵 状態を更新: Help 内の AppConfig / 初期スナップショット。
    screen._app_config = new_cfg
    # 🔵 Save 後の Reset は「最後に保存した値」へ戻したいので
    # _initial_ai_config を新値で更新する (タスク説明の意図)。
    screen._initial_ai_config = ai_for_runtime
    # 🔵 同フォーム値で Save した直後は再 Test を要求するため Save は disabled。
    screen._set_save_enabled(False)

    # 🔵 TuiApp 側のランタイム値と _loaded_cfg を同期し、replace_ai_agent
    # で再生成された agent が最新値で動作するようにする。
    try:
        app = screen.app
        setattr(app, "_loaded_cfg", new_cfg)
        setattr(app, "_ai_config", ai_for_runtime)
        replace_fn = getattr(app, "replace_ai_agent", None)
        if callable(replace_fn):
            replace_fn()
    except Exception:  # noqa: BLE001
        # 🔵 TuiApp 以外 (テスト環境など) では静かに無視する。
        pass

    # 🔵 status 行: 生 api_key を含めず保存先パスのみ表示。
    try:
        saved_path = get_config_path()
    except Exception:  # noqa: BLE001
        saved_path = Path("config.yaml")
    screen._set_status(f"Saved to {saved_path}")


def apply_reset(screen: "HelpScreen", status_initial: str) -> None:
    """🔵 task 007 / PRD F6: フォームを _initial_ai_config に戻し、
    Save disabled, _test_ok_for_values=None, status を中立文言に戻す。"""
    cfg = screen._initial_ai_config
    try:
        base_url = screen.query_one("#ai-form-local-base-url", Input)
        model = screen.query_one("#ai-form-local-model", Input)
        api_key = screen.query_one("#ai-form-local-api-key", Input)
        save_cb = screen.query_one("#ai-form-save-api-key", Checkbox)
        radio = screen.query_one("#ai-form-provider", RadioSet)
    except Exception:  # noqa: BLE001
        return
    base_url.value = cfg.local.base_url
    model.value = cfg.local.model
    api_key.value = cfg.local.api_key
    # 🔵 _initial_ai_config に api_key が残っていたとしても、Reset 時の
    # チェック状態は保存対象/対象外を判断する材料が無いため OFF に倒す。
    save_cb.value = False
    # 🔵 RadioSet の選択を _initial の provider に戻す。
    for rb_id, expected in (
        ("#ai-form-radio-local", "local"),
        ("#ai-form-radio-cloud", "cloud"),
    ):
        try:
            rb = radio.query_one(rb_id)
        except Exception:  # noqa: BLE001
            continue
        rb.value = cfg.provider == expected  # type: ignore[attr-defined]
    # 🔵 入力変更イベントで _on_form_changed が走るため _test_ok_for_values
    # は None に倒っているはずだが明示的にも初期化する。
    screen._test_ok_for_values = None
    screen._set_save_enabled(False)
    screen._set_status(status_initial)
