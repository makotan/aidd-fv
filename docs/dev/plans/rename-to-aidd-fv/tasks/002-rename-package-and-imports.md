---
id: 002
name: rename-package-and-imports
status: done
complexity: medium
depends_on: []
affects:
  - src/agent_tsumiki/  # → src/aidd_fv/ へリネーム（ディレクトリごと）
  - src/aidd_fv/**/*.py
  - tests/**/*.py
---

# 002: パッケージディレクトリのリネームと import 一括置換

## ゴール

Python パッケージのディレクトリ名と全モジュールの import パスを `agent_tsumiki` → `aidd_fv` に置換する。

## 変更内容

### 1. ディレクトリリネーム

```bash
cd "$(git rev-parse --show-toplevel)"
git mv src/agent_tsumiki src/aidd_fv
```

git mv を使うことでファイル履歴を保つ。

### 2. import 文の一括置換

対象範囲: `src/aidd_fv/` 配下と `tests/` 配下の全 `*.py` ファイル

置換ルール（**識別子としての** `agent_tsumiki` のみ。文字列リテラル `"agent-tsumiki"` は 003 で扱う）:

| 旧 | 新 |
|----|----|
| `from agent_tsumiki` | `from aidd_fv` |
| `import agent_tsumiki` | `import aidd_fv` |
| `agent_tsumiki.` (ドットアクセス) | `aidd_fv.` |

実装手順: 各ファイルを Read → Edit (`replace_all=true`) で `agent_tsumiki` → `aidd_fv` を一括置換。
（識別子と文字列リテラル `"agent_tsumiki"` の両方を一括置換して問題ない。アンダースコア形式の文字列リテラル参照はディレクトリ名の旧表記であり、新表記に揃えるのが正しい。）

### 3. 影響ファイル一覧（参考）

src/aidd_fv/ 配下（リネーム後パス）:
- `__init__.py`, `cli.py`
- `commands/__init__.py`, `commands/tui.py`, `commands/tui_app.py`, `commands/tui_layout.py`, `commands/tui_default_services.py`, `commands/tui_ai_context.py`
- `commands/widgets/*.py`（7 ファイル）
- `services/*.py`（5 ファイル）

tests/ 配下: 27 ファイル（`test_*.py` + `conftest.py`）

## テスト方針

- このタスク完了直後に `uv run python -c "import aidd_fv; import aidd_fv.cli"` で import が解決することを確認する
- 完全なテスト実行は 005-verify に委ねる

## 信号機

- 🔵 ディレクトリリネームと import 置換: ユーザー指示と言語仕様上の必然
