---
id: 004
name: update-docs
status: done
complexity: low
depends_on: []
affects:
  - README.md
  - CLAUDE.md
  - docs/dev/context.md
---

# 004: ドキュメント類のプロジェクト名更新

## ゴール

ドキュメントから `agent-tsumiki` / `agent_tsumiki` 表記を `aidd-fv` / `aidd_fv` に揃える。

## 変更内容

### README.md

- L1 タイトル: `# agent-tsumiki` → `# aidd-fv`
- L3 説明文: `agent-tsumiki CLI.` → `aidd-fv CLI.`
- L19, L20: `uv run agent-tsumiki hello [...]` → `uv run aidd-fv hello [...]`
- L32: `## TUI モード（agent-tsumiki tui）` → `## TUI モード（aidd-fv tui）`
- L46-50: `agent-tsumiki tui ...` の各サブコマンド例 → `aidd-fv tui ...`
- L81-82: 設定ファイルパスの `agent-tsumiki/config.yaml` → `aidd-fv/config.yaml`

### CLAUDE.md

- L3: `agent-tsumiki: Python製のCLIツール。` → `aidd-fv: Python製のCLIツール。`
- L9: `uv run agent-tsumiki hello` → `uv run aidd-fv hello`
- L26: `from agent_tsumiki.cli import app` → `from aidd_fv.cli import app`
- L30, L31: `src/agent_tsumiki/...` パス → `src/aidd_fv/...`

### docs/dev/context.md

- L32 ツリー: `│   └── agent_tsumiki/` → `│   └── aidd_fv/`
- 「Key Entry Points」テーブル内の `src/agent_tsumiki/...` パス（複数行） → `src/aidd_fv/...`
- L98: `agent-tsumiki tui` サブコマンド名の表記 → `aidd-fv tui`
- L111: `uv run agent-tsumiki` → `uv run aidd-fv`
- L121: `agent-tsumiki = "agent_tsumiki.cli:app"` → `aidd-fv = "aidd_fv.cli:app"`

実装手順: 各ファイルで `agent-tsumiki` を `aidd-fv` に、`agent_tsumiki` を `aidd_fv` に置換する。
ハイフン形式を先に置換すると `agent_tsumiki` のうち `agent-` を含まないものは影響を受けないので順序は問わない。

## 範囲外

- `.dcs/` 配下のスナップショット文書（過去の作業記録のため触らない）
- `docs/dev/plans/` 配下の他 Plan ドキュメント（既存記録のため触らない）

## テスト方針

- ドキュメントのみのため自動テストなし
- 005 で grep による残存チェックを行う

## 信号機

- 🔵 全箇所: 識別子・CLI 名のリネームに伴う自然な追従
