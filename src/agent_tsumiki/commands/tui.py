"""Typer subcommand for launching the AI-assisted TUI file explorer."""

from __future__ import annotations

from pathlib import Path

import typer

from agent_tsumiki.commands.tui_app import TuiApp
from agent_tsumiki.services.ai_agent import DEFAULT_MODEL, create_ai_agent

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
    model: str = typer.Option(
        DEFAULT_MODEL,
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
) -> None:
    """Launch the TUI explorer at PATH."""
    agent = create_ai_agent(model=model, enabled=not no_ai)
    app = TuiApp(root_path=path, agent=agent, show_hidden=show_hidden)
    app.run()
