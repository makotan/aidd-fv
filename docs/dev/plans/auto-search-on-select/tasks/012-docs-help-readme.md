---
id: "012"
title: "ヘルプ画面とREADMEへのドキュメント追加"
status: done
priority: 4
dependencies: ["011"]
estimated_complexity: low
---

# Task: ドキュメント反映

## Goal

ヘルプ画面（`help_screen.py`）に「View選択での自動検索」機能の説明と無効化方法を追記し、`README.md` で `ripgrep` を必須システム依存として案内する。フィーチャフラグの存在もヘルプに記載する。

## Interfaces

ドキュメント追加内容（テキスト）:

- ヘルプ画面（`help_screen.py` の表示内容）:
  - 「View で文字列を選択すると 250ms 後に自動でプロジェクト検索を実行し、
     右ペインに結果を表示します（ファイル名 / 内容）。選択を解除すると元に戻ります。」
  - 「無効化したい場合: 環境変数 `AIDD_FV_AUTO_SEARCH=0` で起動」
- README.md の "Requirements" / "Installation" セクション:
  - `ripgrep` を必須システム依存として記載（`brew install ripgrep` 等）

## Test Strategy

- [ ] ヘルプ画面に「自動検索」の語を含む説明文が表示される（`tests/test_help_screen.py` に1ケース追加 or 新規）
- [ ] ヘルプ画面に `AIDD_FV_AUTO_SEARCH` の語が含まれる
- [ ] README.md に "ripgrep" / "rg" の文字列が含まれ、インストール手順 lint（簡単な markdown grep）
- [ ] 既存ヘルプE2E（`test_help_screen_e2e.py`）が壊れない

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/help_screen.py`（ヘルプ本文テキスト定義箇所）
- 実装のヒント:
  - ヘルプ本文がコード内テキストならそのまま追記。markdown ファイル化されているなら該当ファイルを編集
  - README は `## Requirements` 等の既存セクションを優先利用
- 注意事項: ドキュメントのみのタスクなので Lint/型チェックを必ず通す（`uv run ruff check . && uv run ruff format --check .`）

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/help_screen.py`, `README.md`
- テスト: `tests/test_help_screen.py`（既存ファイルにケース追加）
