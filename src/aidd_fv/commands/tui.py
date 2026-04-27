"""Typer subcommand for launching the AI-assisted TUI file explorer."""

from __future__ import annotations

from pathlib import Path

import typer

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.services.ai_agent import DEFAULT_MODEL, create_ai_agent
from aidd_fv.services.config import get_config_path, load_config

tui_app = typer.Typer(
    name="tui",
    help="AI-assisted TUI file explorer.",
    no_args_is_help=False,
    invoke_without_command=True,
)


@tui_app.callback(invoke_without_command=True)
def tui(
    ctx: typer.Context,
    path: Path = typer.Argument(
        Path("."),
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
        help="Root directory.",
    ),
    # 🔵 Intent: タスク007 案 A — `--model` のデフォルトを None にし、
    # 未指定時は model_override=None として ai_config 側のデフォルトを尊重する。
    model: str | None = typer.Option(
        None,
        "--model",
        help="AI model (provider/name).",
    ),
    no_ai: bool = typer.Option(
        False,
        "--no-ai",
        help="Disable AI features.",
    ),
    show_hidden: bool = typer.Option(
        False,
        "--show-hidden",
        help="Show dotfiles in tree.",
    ),
    # 🔵 Intent: タスク007 — provider 種別を CLI から override (config 値より優先)。
    ai_provider: str | None = typer.Option(
        None,
        "--ai-provider",
        help="local | cloud (overrides config)",
    ),
    # 🔵 Intent: タスク007 — local LLM の base URL を CLI から override。
    ai_base_url: str | None = typer.Option(
        None,
        "--ai-base-url",
        help="Override local LLM base URL",
    ),
) -> None:
    """Launch the TUI explorer at PATH."""
    # 🔵 Intent: タスク007 — config を読み出して警告を stderr に流す。
    cfg, warnings = load_config()
    for w in warnings:
        typer.echo(w, err=True)

    # 🔵 Intent: タスク007 — AppConfig.ai (None 可能) を create_ai_agent に渡す。
    # CLI override は provider_override / base_url_override / model_override 経由。
    # TuiApp への ai_config / config_path 引き渡しはタスク008 に委ねる (TuiApp
    # 側の __init__ 拡張が未実施のため、本タスクでは引き渡さない)。
    ai_cfg = cfg.ai
    agent = create_ai_agent(
        ai_cfg,
        enabled=not no_ai,
        provider_override=ai_provider,
        base_url_override=ai_base_url,
        model_override=model,
    )
    # 🔵 Intent: タスク008 — HelpScreen の AI タブで設定値 / config パスを
    # 表示するため、ai_config と config_path を TuiApp に引き渡す。
    app = TuiApp(
        root_path=path,
        agent=agent,
        show_hidden=show_hidden,
        ai_config=ai_cfg,
        config_path=get_config_path(),
    )
    app.run()


# 🔵 Intent: 旧 import 互換 — タスク005 の DEFAULT_MODEL 再公開を維持。
__all__ = ["tui_app", "DEFAULT_MODEL"]
