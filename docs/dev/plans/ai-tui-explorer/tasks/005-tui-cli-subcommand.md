---
id: "005"
title: "tui Typer サブコマンド + cli 登録"
status: done
priority: 2
dependencies: ["001", "004"]
estimated_complexity: low
---

# Task: tui Typer サブコマンド + cli 登録

## Goal

`commands/tui.py` に Typer サブコマンドを定義し、`cli.py` から `app.add_typer(tui_app, name="tui")` で登録する。`--help` / 引数バリデーション / `TuiApp` への引数受け渡しを担い、`TuiApp.run()` 自体はテストでモックする。

## Interfaces

```python
# src/agent_tsumiki/commands/tui.py
from __future__ import annotations

from pathlib import Path

import typer

from agent_tsumiki.commands.tui_app import TuiApp           # 🟡 後続 TASK-006
from agent_tsumiki.services.ai_agent import (
    DEFAULT_MODEL,
    create_ai_agent,
)

tui_app = typer.Typer(                                       # 🔵
    name="tui",
    help="AI-assisted TUI file explorer.",
    no_args_is_help=False,
    invoke_without_command=True,
)


@tui_app.callback(invoke_without_command=True)
def tui(                                                     # 🔵 FR-001/002/301/302/303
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
        DEFAULT_MODEL, "--model", help="AI model (provider/name)."
    ),
    no_ai: bool = typer.Option(
        False, "--no-ai", help="Disable AI features."
    ),
    show_hidden: bool = typer.Option(
        False, "--show-hidden", help="Show dotfiles in tree."
    ),
) -> None:
    """Launch the TUI explorer at PATH (defaults to current directory)."""
    agent = create_ai_agent(model=model, enabled=not no_ai)
    app = TuiApp(root_path=path, agent=agent, show_hidden=show_hidden)
    app.run()
```

`cli.py` への追加（1 行ブロック）:

```python
from agent_tsumiki.commands.tui import tui_app  # 🔵

app.add_typer(tui_app, name="tui")              # 🔵
```

## Test Strategy

- [ ] `CliRunner().invoke(app, ["tui", "--help"])` で `exit_code == 0`
- [ ] ヘルプ出力に `--model`, `--no-ai`, `--show-hidden`, `PATH` が含まれる
- [ ] 存在しないパスを引数で渡すと `exit_code == 2`（Typer 標準）
- [ ] `monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)` で `TuiApp` を差し替え、`run()` が呼ばれること、`root_path`/`agent`/`show_hidden` が引数として伝搬すること
- [ ] `--no-ai` 指定時に `create_ai_agent` が `enabled=False` で呼ばれる（spy）
- [ ] 既存 `test_cli.py` の `hello` テストが緑のまま
- [ ] `CliRunner().invoke(app, ["--help"])` のトップレベルヘルプに `tui` サブコマンドが列挙される

## Implementation Notes

- Typer のサブコマンドは `app.add_typer(sub, name="tui")` パターンで登録（CLAUDE.md 準拠）。
- `invoke_without_command=True` + `@tui_app.callback(invoke_without_command=True)` を使うと、`agent-tsumiki tui` 単体（追加サブコマンドなし）でも callback が呼ばれる。
- `TuiApp` のインポートは循環参照を避けるためモジュールトップで実施するが、テストでの差し替えやすさを意識して `from ... import TuiApp` の形を維持する。
- `create_ai_agent` を呼ぶことで API キー未設定時でも `None` が返ってくる → `TuiApp` 側で AI 無効化を扱う。例外は投げない（NFR-201, AC-020）。
- 既存 `cli.py` の `hello` コマンドは触らない。

## Files

- 新規: `src/agent_tsumiki/commands/tui.py`
- 新規: `tests/test_tui_cli.py`
- 変更: `src/agent_tsumiki/cli.py`（`add_typer` の 2 行）

## 関連要件

- FR-001, FR-002, FR-110, FR-301, FR-302, FR-303
- NFR-201, NFR-302
- CON-001, CON-003
- AC-001, AC-002, AC-009, AC-019, AC-020
