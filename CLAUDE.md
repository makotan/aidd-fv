# Project Overview

agent-tsumiki: Python製のCLIツール。Typer + uv で構築。

## Development Commands

```bash
uv sync                         # 依存インストール
uv run agent-tsumiki hello      # CLI実行
uv run pytest                   # テスト実行
uv run pytest --cov             # カバレッジ付きテスト
uv run ruff check .             # Lint
uv run ruff format .            # フォーマット
uv run ruff format --check .    # フォーマット確認(CI用)
uv add <package>                # 依存追加
uv add --dev <package>          # 開発依存追加
```

## Code Style

- 命名: 関数・変数は `snake_case`、クラス・型は `PascalCase`、定数は `UPPER_SNAKE`、ファイルは `snake_case.py`
- 型ヒントを常に付ける（戻り値含む）。`def foo() -> None:` のように戻り値も明示
- インポート順: 標準ライブラリ → サードパーティ → 自プロジェクト（Ruffの `I` ルールに準拠）
- 文字列は double quote 統一（Ruffで自動整形）
- 行長は88文字
- 絶対インポートを使う（`from agent_tsumiki.cli import app`）

## Project Rules

- CLIエントリは `src/agent_tsumiki/cli.py` の `app` (Typer)。サブコマンドは `@app.command()` で追加
- 新規サブコマンドは `src/agent_tsumiki/commands/<name>.py` に配置し、`cli.py` で `app.add_typer()` または直接登録
- ユーザー向け出力は `typer.echo()` を使う（`print` を直接使わない）
- エラーは `typer.echo(..., err=True)` で stderr に出し、`raise typer.Exit(code=1)` で終了
- テストは `tests/test_<module>.py` に配置。`typer.testing.CliRunner` を使う
- 各CLIコマンドにスモークテストを最低1本書く（exit_code と出力を検証）
- 依存は `uv add` 経由で追加し、pyproject.toml を直接手編集しない
- `pyproject.toml` の `[project.scripts]` に CLI エントリを登録済み（変更時は `uv sync` で反映）
- 詳細な技術コンテキストは `docs/dev/context.md` を参照

## Language

日本語でコミュニケーションする。
