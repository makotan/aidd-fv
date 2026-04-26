# agent-tsumiki

agent-tsumiki CLI.

## Requirements

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync
```

## Usage

```bash
uv run agent-tsumiki hello
uv run agent-tsumiki hello --name tsumiki
```

## Development

```bash
uv run pytest                  # Run tests
uv run ruff check .            # Lint
uv run ruff format .           # Format
uv run ruff format --check .   # Check formatting (CI)
```

## TUI モード（agent-tsumiki tui）

### セットアップ

- Python >= 3.12, uv 必須
- `uv sync` で依存解決
- AI 機能を使う場合は以下のいずれかを環境変数に設定:
  - `ANTHROPIC_API_KEY`
  - `OPENAI_API_KEY`
  - `OPENROUTER_API_KEY`
- 外部エディタ起動には `EDITOR` 環境変数を設定（未設定時は `vi` にフォールバック）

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

### 設定ファイル

TUI のペイン幅などは終了時に YAML として永続化され、次回起動時に復元される。

#### 保存パス

優先順位は次の通り。

1. `$XDG_CONFIG_HOME/agent-tsumiki/config.yaml`（`XDG_CONFIG_HOME` 設定時）
2. `~/.config/agent-tsumiki/config.yaml`（未設定時のフォールバック）

#### YAML スキーマ

```yaml
version: 1                # 整数 (現行は 1 のみ。不一致は既定値で起動 + 警告)
panes:
  tree_width: 30          # 整数 (列数, 下限 15)。null で「比率配分」を意味する
  right_width: 15         # 整数 (列数, 下限 10)。null で「比率配分」を意味する
```

- `panes.tree_width` / `panes.right_width` は省略可能（または `null`）。指定が無い場合は端末幅から `tree:view:right = 2:4:1` で計算される。
- 値が下限未満の場合は自動的にクランプされ、起動時に AIChatPanel に警告が 1 行表示される。
- ファイル破損（YAML パース失敗）や `version` 不一致時も既定値で起動し、警告が表示される。
- 書込は `os.replace` による atomic write で行われる（クラッシュ時にファイル破損を回避）。
