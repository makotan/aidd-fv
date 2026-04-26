"""agent-tsumiki CLI entry point."""

import typer

from agent_tsumiki.commands.tui import tui_app

app = typer.Typer(
    name="agent-tsumiki",
    help="agent-tsumiki CLI",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """agent-tsumiki CLI."""


@app.command()
def hello(name: str = "world") -> None:
    """Print a greeting."""
    typer.echo(f"Hello, {name}!")


app.add_typer(tui_app, name="tui")


if __name__ == "__main__":
    app()
