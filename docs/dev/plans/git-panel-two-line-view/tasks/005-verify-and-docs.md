---
id: "005"
title: "実機確認・Lint・既存ドキュメント反映"
status: done
priority: 3
dependencies: ["001", "002", "003", "004"]
estimated_complexity: low
---

# Task: 実機確認・Lint・既存ドキュメント反映

## Goal

PRD §6.1 のフェーズ 3 に対応する仕上げ。`uv run aidd-fv tui` で実機確認、CI 相当の Lint /
フォーマットチェック / 全テスト緑を確認し、必要に応じて関連 plan のドキュメントを更新する。

## Interfaces

該当なし（運用タスク）。

## Test Strategy

### 自動チェック（コマンド実行）

- [ ] `uv run pytest -q` 全件 pass（既存テスト数 + 002 で追加した単体テスト数を満たす）
- [ ] `uv run ruff check .` で警告ゼロ
- [ ] `uv run ruff format --check .` で diff なし
- [ ] `uv run pytest --cov=src/aidd_fv/commands/widgets/git_info_panel
      --cov-report=term-missing` を実行し、`format_changed_file_label` の行・分岐カバレッジ
      が 100%（PRD §10 定量指標）

### 実機確認（`uv run aidd-fv tui`）

実 git リポジトリ（本リポジトリで可）で TUI を起動し、右上ペインで以下を目視確認:

- [ ] **深い階層 2 行表示**: 例えば `src/aidd_fv/commands/widgets/git_info_panel.py` を編集した状態で
      起動し、1 行目に `M  git_info_panel.py`、2 行目に `   src/aidd_fv/commands/widgets`（dim）
      が表示される
- [ ] **ルート直下 1 行表示**: `README.md` を編集した状態で `M  README.md` が **1 行のみ** で
      表示され、空行や `   .` が出ない
- [ ] **色付きステータス**: `M` が黄、`A` が青、`D` が赤、`R` が紫、`??` が緑、`UU` が赤+bold で
      表示される（混在ケースを作って一度に視認）
- [ ] **クリック / Enter で中央ペインが開く**: 既存挙動が維持されている
- [ ] **Ctrl+G で再描画**: 新規ファイル追加 → Ctrl+G → 一覧に追加される
- [ ] **横スクロール**: 1 行目の basename が長い場合の挙動が既存通り（ellipsis で省略 or 横スクロール）
- [ ] **行間 padding**: 2 行 Option 同士の間が必要以上に空かない（PRD §8.1 R-02）。
      もし開く場合、`tui_app.tcss` の `#git-list` 配下に
      `OptionList > .option-list--option { padding: 0; }` を追加検討する。

### ドキュメント更新（任意）

- [ ] `docs/dev/plans/git-panel-enhance/plan.md` の末尾に「後続として
      `git-panel-two-line-view` plan で 2 行表示化を実施」のリンクを追記（任意）
- [ ] `docs/dev/plans/git-panel-two-line-view/reports/verify-2026-04-27.md` を作成し、
      自動チェック結果と目視確認結果を記録する

## Implementation Notes

- 参照すべき既存コード / ドキュメント:
  - `docs/dev/plans/git-panel-enhance/reports/verify-2026-04-27.md`（レポート様式の参考）
  - `src/aidd_fv/commands/tui_app.tcss:78-83`（HEX 真実源）
- 実装のヒント:
  - 実機目視は `uv run aidd-fv tui` を実プロジェクトルートで起動し、適当に何ファイルか編集して
    一覧に並べる。conflict（UU）は再現が手間なので、テストでカバー済として目視は省略可。
  - カバレッジ確認は `--cov-report=term-missing` で未カバー行を可視化し、`format_changed_file_label`
    の全 if 分岐を踏んでいることを確認する。
- 注意事項:
  - 行間 padding が想定外に開く場合のみ CSS 修正を行う。**先に CSS をいじらない**（既存挙動を
    壊しうる）。
  - レポートファイルはユーザーから明示要求があった場合のみ作成。CLAUDE.md の方針
    （docs を勝手に増やさない）に従い、ユーザー確認の上で生成する。

## Files

- 新規（任意）: `docs/dev/plans/git-panel-two-line-view/reports/verify-2026-04-27.md`
- 変更（必要時）: `src/aidd_fv/commands/tui_app.tcss`（行間 padding が問題の場合のみ）
- テスト: 既存テスト全件
