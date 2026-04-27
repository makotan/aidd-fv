---
id: "007"
title: "tui サブコマンドに --ai-provider / --ai-base-url を追加"
status: done
priority: 2
dependencies: ["002", "005"]
estimated_complexity: medium
---

# Task: tui サブコマンドに --ai-provider / --ai-base-url を追加

## Goal

`commands/tui.py` の `tui` Typer コマンドに `--ai-provider {local|cloud}` と `--ai-base-url URL` オプションを追加し、`load_config` の `AppConfig.ai` と組み合わせて `create_ai_agent` を呼び出す。`TuiApp` に `ai_config` と `config_path` を引き渡す。

## Interfaces

```python
@tui_app.callback(invoke_without_command=True)
def tui(
    ctx: typer.Context,
    path: Path = typer.Argument(...),
    model: str = typer.Option(DEFAULT_MODEL, "--model"),                 # 🔵 既存
    no_ai: bool = typer.Option(False, "--no-ai"),                        # 🔵 既存
    show_hidden: bool = typer.Option(False, "--show-hidden"),            # 🔵 既存
    ai_provider: str | None = typer.Option(                              # 🔵 新規
        None, "--ai-provider", help="local | cloud (overrides config)",
    ),
    ai_base_url: str | None = typer.Option(                              # 🔵 新規
        None, "--ai-base-url", help="Override local LLM base URL",
    ),
) -> None:
    cfg, warnings = load_config()
    for w in warnings:
        typer.echo(w, err=True)
    ai_cfg = cfg.ai                                                       # 🔵 None 可能
    agent = create_ai_agent(
        ai_cfg,
        enabled=not no_ai,
        provider_override=ai_provider,
        base_url_override=ai_base_url,
        model_override=model if model != DEFAULT_MODEL else None,         # 🟡 cli 既定値=未指定として扱う
    )
    app = TuiApp(
        root_path=path,
        agent=agent,
        show_hidden=show_hidden,
        ai_config=ai_cfg,                                                 # 🔵 (タスク 008 で追加)
        config_path=get_config_path(),                                    # 🔵 (タスク 008 で追加)
    )
    app.run()
```

## Test Strategy

- [ ] `CliRunner` で `aidd-fv tui --ai-provider local` 実行時、`create_ai_agent` に `provider_override="local"` が渡る（monkeypatch で確認）
- [ ] `--ai-base-url http://x:1/v1` が `base_url_override` に渡る
- [ ] オプション未指定時、`provider_override is None` / `base_url_override is None`
- [ ] `--no-ai` 指定で `enabled=False` が渡る（既存挙動維持）
- [ ] `--ai-provider invalid` の場合、Typer で受理してから `create_ai_agent` 内のバリデーションに委ねる（あるいは Typer の `Choice` で弾く）
- [ ] `load_config` の警告が stderr に出る
- [ ] 既存 `tests/test_cli.py` のスモークテストが引き続き PASS（`uv run aidd-fv hello` 等）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui.py:1-51`（既存 `tui` 実装）
- `load_config` / `get_config_path` を `services.config` からインポート
- `model_override` の扱い: 既存 `--model` のデフォルトが `DEFAULT_MODEL` なので、ユーザが明示指定したかどうかの判定が難しい。**シンプルに `model_override=model`（常に渡す）にしてしまうと、cloud 既定値と local 既定値の使い分けが効かなくなる**。対策案:
  - 案 A: `--model` のデフォルトを `None` に変更し、`model_override=model` を常に渡す（既存 `--help` 出力が変わるが破壊的でない）
  - 案 B: `model != DEFAULT_MODEL` の場合のみ override（既存仕様残しつつ実利重視）
  - **推奨は案 A**（シンプル）。dev-impl 時に最終判断
- Typer の `--ai-provider` は `str | None` で受け、`create_ai_agent` 側でバリデーションする（CLI レベルでも `typer.Option(..., click_type=click.Choice(["local","cloud"]))` を使うとより堅牢）
- 行長 88 文字、絶対インポート

## Files

- 変更: `src/aidd_fv/commands/tui.py`
- テスト: `tests/test_tui_cli.py`（新規 or 既存に追加）
