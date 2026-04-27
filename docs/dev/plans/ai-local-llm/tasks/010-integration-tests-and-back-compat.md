---
id: "010"
title: "統合テスト追加と既存テスト互換確認"
status: done
priority: 3
dependencies: ["001", "002", "003", "004", "005", "006", "007", "008", "009"]
estimated_complexity: medium
---

# Task: 統合テスト追加と既存テスト互換確認

## Goal

PRD §7.2 のテストカテゴリを満たす統合テストを追加し、既存テスト（`tests/test_ai_chat_panel.py`, `tests/test_help_screen.py`, `tests/test_config_*.py`, `tests/test_tui_app_*.py`, `tests/test_cli.py`）が引き続き PASS することを保証する。`uv run pytest` / `uv run ruff check .` / `uv run ruff format --check .` を全件 PASS させる。

## Interfaces

新規テストファイル群（または既存への追加）:

```
tests/
  test_config_ai_io.py        # Config I/O ラウンドトリップ・後方互換
  test_ai_agent_local.py      # create_ai_agent(provider="local") の env キー無し起動
  test_ai_agent_last_error.py # _HermesAdapter.last_error の例外時保存
  test_help_screen_ai_tab.py  # AI タブの存在・表示内容・赤字エラー
  test_tui_cli_ai_options.py  # --ai-provider / --ai-base-url の認識と override
```

> 既存ファイルへ追記でもよい。新規分割は責務の見やすさ優先。

## Test Strategy

### Config I/O（タスク 001/002 検証）
- [ ] `ai` セクション付き YAML をラウンドトリップ（save → load）して `AppConfig.ai` が一致
- [ ] `ai` セクション欠落の旧 YAML が読める（`ai is None`、警告なし）
- [ ] `ai.provider` 不正値で警告 + 既定 AIConfig
- [ ] `save_config(ai=None)` で出力 YAML に `ai:` キーが含まれない

### AIAgent（タスク 003/004/005 検証）
- [ ] `_HermesAdapter` の `provider`/`base_url`/`last_error` property が読める
- [ ] `chat()` 失敗時、`AICallError` が raise される **かつ** `last_error` が保存される（連続失敗で上書き）
- [ ] `create_ai_agent(provider="local")` が env API キー無しで `_HermesAdapter` を返す
- [ ] `create_ai_agent(provider="cloud")` が env API キー無しで `None` を返す
- [ ] `provider_override` / `base_url_override` / `model_override` が反映される

### HelpScreen（タスク 006 検証）
- [ ] `HelpScreen()` 引数なし生成・mount で既存 Shortcuts タブが表示される（後方互換）
- [ ] `query_one("#help-tab-ai")` が成功する
- [ ] `agent.last_error` 値が AI タブに赤字表示される（markup or class）
- [ ] API Key 欄に生キーが含まれない（snapshot/正規表現で確認）

### CLI（タスク 007 検証）
- [ ] `CliRunner` で `--ai-provider local --ai-base-url http://x/v1` 実行時、`create_ai_agent` 呼び出し引数が期待値（monkeypatch）
- [ ] `--no-ai` で `enabled=False` が渡る

### 既存互換
- [ ] `uv run pytest` が全件 PASS
- [ ] `uv run ruff check .` 警告ゼロ
- [ ] `uv run ruff format --check .` PASS
- [ ] `tests/test_tui_app_*.py` が `TuiApp(root_path=..., agent=...)` の既存呼び出し形で PASS
- [ ] `tests/test_help_screen.py` が `HelpScreen()` の既存呼び出し形で PASS
- [ ] `tests/test_ai_chat_panel.py` が既存挙動（`agent=None` disabled、空文字 no-op、`AICallError` 表示）で PASS

### 手動検証（PRD §7.3、自動化外）
- [ ] LM Studio 起動状態で `aidd-fv tui` 実行 → AI チャット往復が成功
- [ ] LM Studio 停止状態で chat → AI タブの `last_error` に赤字でタイムスタンプ付き表示
- [ ] `unset ANTHROPIC_API_KEY && aidd-fv tui --ai-provider cloud` → AI タブで `(missing)` 表示
- [ ] `?` キーから AI タブが描画され、5 秒以内に表示

## Implementation Notes

- `CliRunner` は `typer.testing.CliRunner`、TUI 動作確認は Textual `App.run_test()` の `Pilot` を使う
- hermes-agent の実モジュールに依存するテストは `monkeypatch` で `_create_hermes` を差し替える（既存パターン）
- env API キーのテストは `monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)` 等で隔離
- 失敗時の `AIErrorInfo.timestamp` 検証は `re` で ISO 8601 形式を確認すれば十分（厳密な値は固定しない）
- tests ディレクトリ構造の慣習に従い、各テストモジュールに既存と同じ命名規則（`test_*.py`）

## Files

- 新規: `tests/test_config_ai_io.py`, `tests/test_ai_agent_local.py`, `tests/test_ai_agent_last_error.py`, `tests/test_help_screen_ai_tab.py`, `tests/test_tui_cli_ai_options.py`（または既存ファイルへ追加）
- 変更（必要に応じ）: 既存テストの import 文・引数形のメンテ
