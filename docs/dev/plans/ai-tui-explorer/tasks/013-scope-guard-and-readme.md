---
id: "013"
title: "スコープ厳守の静的検査 + README 整備"
status: done
priority: 3
dependencies: ["005", "006", "007", "008", "009", "010", "011", "012"]
estimated_complexity: low
---

# Task: スコープ厳守の静的検査 + README 整備

## Goal

MVP スコープから外れる操作（git 書込・AI 提案の自動適用・ターミナル toolset 利用等）が実装に紛れ込まないことを grep ベースの静的テストで担保する。あわせて README にセットアップ・キーバインド・環境変数を追記する。

## Interfaces

```python
# tests/test_scope_guard.py の例

from pathlib import Path
import re

SRC_ROOT = Path("src/agent_tsumiki")


def _read_all_py() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in SRC_ROOT.rglob("*.py"))


def test_no_git_write_subcommands() -> None:                 # 🔵 FR-405 / AC-024
    body = _read_all_py()
    forbidden = [
        r"\"git\"\s*,\s*\"add\"",
        r"\"git\"\s*,\s*\"commit\"",
        r"\"git\"\s*,\s*\"push\"",
        r"\"git\"\s*,\s*\"reset\"",
        r"\"git\"\s*,\s*\"checkout\"",
        r"\"git\"\s*,\s*\"branch\"\s*,\s*\"-",  # 削除/作成系オプション
    ]
    for pat in forbidden:
        assert not re.search(pat, body), f"forbidden git subcommand: {pat}"


def test_no_shell_true() -> None:                            # 🔵 FR-403 / NFR-103
    body = _read_all_py()
    assert "shell=True" not in body


def test_terminal_toolset_disabled() -> None:                # 🔵 FR-404 / AC-023
    body = (SRC_ROOT / "services" / "ai_agent.py").read_text(encoding="utf-8")
    assert '"terminal"' in body  # disabled_toolsets に含まれる


def test_save_trajectories_false() -> None:                  # 🔵 FR-402 / AC-021
    body = (SRC_ROOT / "services" / "ai_agent.py").read_text(encoding="utf-8")
    assert "FORCED_SAVE_TRAJECTORIES" in body
    assert "= False" in body  # 同行で False になっていることの簡易チェック
```

`README.md` 追記内容（章立て）:

```markdown
## TUI モード（agent-tsumiki tui）

### セットアップ

- Python >= 3.12, uv 必須
- `uv sync` で依存解決
- AI 機能を使う場合は以下のいずれかを環境変数に設定:
  - `ANTHROPIC_API_KEY`
  - `OPENAI_API_KEY`
  - `OPENROUTER_API_KEY`

### 起動

- `agent-tsumiki tui` — カレントディレクトリをルートに起動
- `agent-tsumiki tui ./src` — 指定パスをルートに起動
- `agent-tsumiki tui --no-ai` — AI 機能を無効化して起動
- `agent-tsumiki tui --show-hidden` — 隠しファイルを表示
- `agent-tsumiki tui --model openai/gpt-4o-mini` — モデル切替（hermes-agent 形式）

### キーバインド

| キー | 動作 |
|------|------|
| Enter / クリック | ツリー項目を開く |
| Tab | ペイン切替 |
| Ctrl+S | 保存 |
| Ctrl+R | ファイル再読み込み |
| Ctrl+G | git パネル更新 |
| e | 外部エディタ($EDITOR)起動 |
| Ctrl+A | AI コマンドパレット |
| Ctrl+Q | 終了 |

### 既知の制約（v1）

- 編集は単一ファイルのみ（マルチタブ非対応）
- git は閲覧のみ（add/commit/branch 等の書込操作は非対応）
- AI 提案は手動コピー（自動適用は非対応）
- 非 UTF-8 ファイルは表示・編集スキップ（バイナリ扱い）
- 2MB 超のファイルは表示・編集スキップ
```

## Test Strategy

- [ ] `tests/test_scope_guard.py` の各テストが緑（src 下に禁止パターン無し）
- [ ] `_read_all_py()` で空文字を返さない（テスト基盤の sanity check）
- [ ] README に環境変数 `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` / `EDITOR` の説明節がある
- [ ] README にキーバインド表（PRD 通り 7〜8 行）が含まれる
- [ ] README に「v1 既知の制約」節があり、git 書込非対応 / AI 自動適用非対応 / 2MB 制限が明記されている
- [ ] `uv run ruff check .` がパス
- [ ] `uv run ruff format --check .` がパス
- [ ] `uv run pytest` 全緑

## Implementation Notes

- スコープガードのテストは MVP 違反の早期検出が目的。誤検知が出たら正規表現を絞る。例: `# noqa: scope-guard` のようなマーカーで例外を許す機構は MVP では不要。
- README は CLAUDE.md の「ユーザー出力は `typer.echo()` を使う」等の規約とは独立。プロジェクトトップの `README.md` を更新する。
- 既存 README が短い場合は `## TUI モード` 節を追加するだけ。元のセクションは触らない。
- ruff 設定は変更しない（CLAUDE.md / context.md 準拠）。

## Files

- 新規: `tests/test_scope_guard.py`
- 変更: `README.md`

## 関連要件

- FR-401, FR-402, FR-403, FR-404, FR-405
- NFR-103, NFR-301, NFR-304
- CON-001, CON-005, CON-006, CON-007
- AC-021, AC-022, AC-023, AC-024
