"""Smoke tests for agent-tsumiki CLI."""

from typer.testing import CliRunner

from agent_tsumiki.cli import app

runner = CliRunner()


def test_hello_default() -> None:
    result = runner.invoke(app, ["hello"])
    assert result.exit_code == 0
    assert "Hello, world!" in result.stdout


def test_hello_with_name() -> None:
    result = runner.invoke(app, ["hello", "--name", "tsumiki"])
    assert result.exit_code == 0
    assert "Hello, tsumiki!" in result.stdout
