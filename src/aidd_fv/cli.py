"""aidd-fv CLI entry point."""

import typer

from aidd_fv.commands.tui import tui_app

app = typer.Typer(
    name="aidd-fv",
    help="aidd-fv CLI",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """aidd-fv CLI."""


@app.command()
def hello(name: str = "world") -> None:
    """Print a greeting."""
    typer.echo(f"Hello, {name}!")


app.add_typer(tui_app, name="tui")


if __name__ == "__main__":
    app()
