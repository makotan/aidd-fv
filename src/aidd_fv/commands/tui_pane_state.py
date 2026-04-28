"""TuiApp の右ペイン状態 / config 永続化ロジックを集約するヘルパーモジュール。

🔵 Intent: `tui_app.py` の行数肥大を抑え、右ペイン状態と debounce save を
1 箇所に凝集する。
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

from textual.widget import Widget
from textual.widgets import Button

from aidd_fv.services.config import (
    CURRENT_VERSION,
    MIN_RIGHT_WIDTH,
    AppConfig,
    clamp_heights,
    clamp_widths,
    save_config,
)

if TYPE_CHECKING:
    from aidd_fv.commands.tui_app import TuiApp
    from aidd_fv.commands.widgets.splitter import Splitter


def make_pending_config(
    app: TuiApp,
    *,
    tree_width: int | None,
    right_width: int | None,
    right_visible: bool,
    git_height: int | None,
) -> AppConfig:
    """🟡 全 save トリガー共通の AppConfig 構築ヘルパ。

    theme は常に app.theme を採用し、splitter / トグル等どの保存トリガーから
    でも yaml の `theme` キーが消えないようにする。ai は `_loaded_cfg.ai` を
    維持して theme と同パターンで消失を防ぐ。
    """
    return AppConfig(
        version=CURRENT_VERSION,
        tree_width=tree_width,
        right_width=right_width,
        right_visible=right_visible,
        theme=app.theme,
        ai=app._loaded_cfg.ai if app._loaded_cfg is not None else None,
        git_height=git_height,
    )


def resolved_right_width(app: TuiApp) -> int:
    """🟡 非表示中に save する際の right_width 解決順。

    last_right_width (直近表示時の幅) > loaded_cfg.right_width >
    initial_right_width > MIN_RIGHT_WIDTH の優先で取得する。
    """
    if app._last_right_width is not None:
        return app._last_right_width
    if app._loaded_cfg is not None and app._loaded_cfg.right_width is not None:
        return app._loaded_cfg.right_width
    if app._initial_right_width is not None:
        return app._initial_right_width
    return MIN_RIGHT_WIDTH


def restart_save_timer(app: TuiApp) -> None:
    """🔵 既存 timer をリセットして 500ms debounce を再開する共通ヘルパ。"""
    if app._save_timer is not None:
        app._save_timer.stop()
    app._save_timer = app.set_timer(app._SAVE_DEBOUNCE_SEC, app._flush_save)


def flush_save(app: TuiApp) -> None:
    if app._pending_config is None:
        return
    try:
        save_config(app._pending_config)
    except OSError as exc:
        app._notify_error(f"config.yaml 保存失敗: {exc}")
    finally:
        app._pending_config = None
        app._save_timer = None


def handle_splitter_resized(app: TuiApp, event: Splitter.Resized) -> None:
    # 🔵 右ペイン非表示中に発火した「右ペインを target とする」Resized は
    # #right.size.width=0 を読み込んでしまい right_width を破壊する。
    # その経路でのみ早期 return する (左 splitter の resize は通常通り処理)。
    if not app._right_visible and event.target_id == "right":
        return
    tree_w = app.query_one("#tree").size.width
    # 🔵 非表示中は実 size.width=0 になるため、loaded_cfg / 退避値を採用する。
    if app._right_visible:
        right_w = app.query_one("#right").size.width
    else:
        right_w = resolved_right_width(app)
    # 🔵 Y 軸 splitter (#splitter-vertical-right) は target_id="git" で
    # git_height を更新する。それ以外 (tree/right) は base から git_height を維持。
    git_h = _resolve_git_height(app, event)
    # 🟡 ヘルパ経由で theme=app.theme が必ず含まれるようにする。
    app._pending_config = make_pending_config(
        app,
        tree_width=tree_w,
        right_width=right_w,
        right_visible=app._right_visible,
        git_height=git_h,
    )
    restart_save_timer(app)


def _resolve_git_height(app: TuiApp, event: Splitter.Resized) -> int | None:
    """🔵 Y 軸 splitter なら event.new_width、それ以外は base 維持。"""
    if event.target_id == "git":
        return event.new_width
    base = app._pending_config or app._loaded_cfg
    return base.git_height if base is not None else None


def handle_theme_changed(app: TuiApp, old: str, new: str) -> None:
    """🔵 Textual reactive。テーマ変更を debounce save に乗せる。

    - 同値再代入は no-op（on_mount での self.theme = cfg.theme が即時に
      watch_theme を発火させ、起動直後に同値で save が走る現象を回避）。
    - base = _pending_config or _loaded_cfg を起点に theme=new を replace。
    - 両方 None の compose 直後等では theme を含む最小 AppConfig を保険として構築。
    """
    if old == new:
        return
    base = app._pending_config or app._loaded_cfg
    if base is None:
        base = AppConfig(
            version=CURRENT_VERSION,
            tree_width=None,
            right_width=None,
            right_visible=app._right_visible,
            theme=new,
        )
    app._pending_config = dataclasses.replace(base, theme=new)
    restart_save_timer(app)


def toggle_right_pane(app: TuiApp) -> None:
    """🔵 Intent: タスク仕様の Ctrl+B / Header ボタンから呼ばれるトグル本体。

    - 表示中 → 現在幅を `_last_right_width` に退避し、`#right` と
      `#splitter-right` を `display=False` に。
    - 非表示中 → 直前幅 / 初期幅でクランプ復元し再表示。
    - 状態変更後、Header ボタンラベルを更新し、保存をスケジュール。
    """
    safely_blur_right_pane(app)
    right = app.query_one("#right")
    splitter = app.query_one("#splitter-right")
    if app._right_visible:
        app._last_right_width = right.size.width
        right.display = False
        splitter.display = False
        app._right_visible = False
    else:
        right.display = True
        splitter.display = True
        terminal_w = app.size.width
        tree_w = app.query_one("#tree").size.width
        restore = app._last_right_width or app._initial_right_width or 0
        _, restore = clamp_widths(tree_w, restore, terminal_w)
        right.styles.width = restore
        app._right_visible = True
    update_header_button_label(app)
    schedule_save_pane_state(app)


def safely_blur_right_pane(app: TuiApp) -> None:
    """🟡 Intent: AIChatPanel Input にフォーカスがある状態で Ctrl+B を
    押した際、focus 配下の widget が消えるとクラッシュ要因になり得る。
    フォーカスを App ルートへ退避することで安全に倒す。
    """
    focused = app.focused
    if focused is None:
        return
    right = app.query_one("#right")
    if right in focused.ancestors_with_self:
        app.set_focus(None)


def update_header_button_label(app: TuiApp) -> None:
    """🔵 Intent: トグルボタン #toggle-right のラベルを現状態に同期。"""
    btn = app._try_query_id("#toggle-right", Button)
    if btn is None:
        return
    btn.label = "▶" if app._right_visible else "◀"


def schedule_save_pane_state(app: TuiApp) -> None:
    """🔵 Intent: トグルで変化した状態を pending に反映し 500ms debounce で
    永続化する。

    - 既に pending があるなら base にして replace、無ければ loaded_cfg を base。
    - loaded_cfg も未確定 (compose 直後等) なら CURRENT_VERSION の最小 cfg。
    - tree_width / right_width はトグルで変更しないため、base を維持する。
    """
    base = app._pending_config or app._loaded_cfg
    if base is None:
        base = AppConfig(
            version=CURRENT_VERSION,
            tree_width=None,
            right_width=None,
            right_visible=app._right_visible,
            theme=app.theme,
        )
    app._pending_config = dataclasses.replace(
        base,
        right_visible=app._right_visible,
    )
    restart_save_timer(app)


def restore_git_height(app: TuiApp) -> None:
    """🔵 起動時に cfg.git_height を `#git.styles.height` に反映する。

    cfg.git_height が None または `#git` 未マウントなら no-op。
    `clamp_heights` を経由して terminal_h との整合をとる。
    """
    cfg = app._loaded_cfg
    if cfg is None or cfg.git_height is None:
        return
    git = app._try_query_id("#git", Widget)
    if git is None:
        return
    git.styles.height = clamp_heights(cfg.git_height, app.size.height)
