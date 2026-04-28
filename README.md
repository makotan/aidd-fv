# aidd-fv

aidd-fv CLI.

## Requirements

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/)
- [ripgrep](https://github.com/BurntSushi/ripgrep) (`rg` コマンド) — 必須システム依存。
  TUI の View 自動検索機能で利用する。

## Installation

OS ごとの ripgrep インストール例:

```bash
# macOS (Homebrew)
brew install ripgrep

# Linux (Debian / Ubuntu)
apt install ripgrep

# Linux (Fedora / RHEL)
dnf install ripgrep

# Windows (winget)
winget install BurntSushi.ripgrep.MSVC
```

## Setup

```bash
uv sync
```

## Usage

```bash
uv run aidd-fv hello
uv run aidd-fv hello --name tsumiki
```

## Development

```bash
uv run pytest                  # Run tests
uv run ruff check .            # Lint
uv run ruff format .           # Format
uv run ruff format --check .   # Check formatting (CI)
```

## TUI モード（aidd-fv tui）

### セットアップ

- Python >= 3.12, uv 必須
- `uv sync` で依存解決
- AI 機能を使う場合は以下のいずれかを環境変数に設定:
  - `ANTHROPIC_API_KEY`
  - `OPENAI_API_KEY`
  - `OPENROUTER_API_KEY`
- 外部エディタ起動には `EDITOR` 環境変数を設定（未設定時は `vi` にフォールバック）

### 起動

- `aidd-fv tui` — カレントディレクトリをルートに起動
- `aidd-fv tui ./src` — 指定パスをルートに起動
- `aidd-fv tui --no-ai` — AI 機能を無効化して起動
- `aidd-fv tui --show-hidden` — 隠しファイルを表示
- `aidd-fv tui --model openai/gpt-4o-mini` — モデル切替（hermes-agent 形式）

### キーバインド

| キー | 動作 |
|------|------|
| Enter / クリック | ツリー項目を開く |
| Tab | ペイン切替 |
| Ctrl+S | 保存 |
| Ctrl+R | Reload (file + tree + git + search を一括で最新化) |
| Ctrl+G | git パネル更新 |
| e | 外部エディタ($EDITOR)起動 |
| Ctrl+A | AI コマンドパレット |
| Ctrl+B | 右ペイン開閉（AI チャット / Git 情報パネルの表示トグル） |
| Ctrl+[ | ファイル閲覧履歴: 直前のファイルへ戻る |
| Ctrl+] | ファイル閲覧履歴: 進む |
| Ctrl+Q | 終了 |

- ファイル閲覧履歴ナビゲーション (◀ ▶ / `Ctrl+[` / `Ctrl+]`): ブラウザ風に直前のファイルへ戻る・進む。view/diff モードと行カーソル位置が復元される。
- `Ctrl+R` (Reload): 現在開いているファイル本文に加えて、ツリー / git パネル / 検索結果も同時に再読込する。詳細は [docs/dev/plans/tui-full-reload/plan.md](docs/dev/plans/tui-full-reload/plan.md) を参照。

Header 右上の `▶` / `◀` ボタンをクリックしても同等のトグル操作ができる
（表示中は `▶`、非表示中は `◀` を表示）。右ペインの開閉状態と幅は
`config.yaml` (`panes.right_visible` / `panes.right_width`) として永続化され、
次回起動時に復元される。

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

1. `$XDG_CONFIG_HOME/aidd-fv/config.yaml`（`XDG_CONFIG_HOME` 設定時）
2. `~/.config/aidd-fv/config.yaml`（未設定時のフォールバック）

#### YAML スキーマ

```yaml
version: 1                # 整数 (現行は 1 のみ。不一致は既定値で起動 + 警告)
panes:
  tree_width: 30          # 整数 (列数, 下限 15)。null で「比率配分」を意味する
  right_width: 15         # 整数 (列数, 下限 10)。null で「比率配分」を意味する
  right_visible: true     # 真偽値 (省略時 true)。Ctrl+B / Header ボタンで切替
```

- `panes.right_visible` は省略可能。キー無しの旧 config も警告なくデフォルト
  `true`（右ペイン表示）で起動する。
- 右ペイン非表示中の splitter リサイズイベントは `right_width` を破壊しない
  ようガードされる（直前の表示時幅を保持して保存する）。

- `panes.tree_width` / `panes.right_width` は省略可能（または `null`）。指定が無い場合は端末幅から `tree:view:right = 2:4:1` で計算される。
- 値が下限未満の場合は自動的にクランプされ、起動時に AIChatPanel に警告が 1 行表示される。
- ファイル破損（YAML パース失敗）や `version` 不一致時も既定値で起動し、警告が表示される。
- 書込は `os.replace` による atomic write で行われる（クラッシュ時にファイル破損を回避）。
