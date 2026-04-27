---
id: "006"
title: "docs/dev/context.md に theme schema 追記"
status: done
priority: 4
dependencies: ["005"]
estimated_complexity: low
---

# Task: docs/dev/context.md に theme schema 追記

## Goal

`docs/dev/context.md` の Config Service 説明箇所に「`theme: str | None` トップレベルキー（v1 後方互換）」の 1〜2 行を追記する。将来の dev-context 再生成や別 PRD 作成時に AppConfig スキーマ拡張の経緯が分かるようにする。

## Interfaces

該当なし（ドキュメントのみ）。

## Test Strategy

- [ ] `docs/dev/context.md` に "theme" の文字列が含まれる
- [ ] AppConfig フィールド一覧（または Config Service 説明）に theme が追加されている
- [ ] 既存の Config Service 章の他項目（tree_width / right_width / right_visible）の記述スタイルと整合する
- [ ] `uv run pytest` / `uv run ruff check .` / `uv run ruff format --check .` がすべて pass する（最終確認、本タスクの動作確認も兼ねる）

## Implementation Notes

- 参照すべき既存コード:
  - `docs/dev/context.md:102`（Config Service エントリ）
  - `docs/dev/context.md:140-170`（TUI レイアウトと右ペイン制御フロー — 永続化挙動の言及あり）
- 実装のヒント:
  - L102 の Config Service 行末 or 直下に「`theme: str | None`（Textual 配色名、None=既定）」の追記が最小変更
  - ユーザ向けノート（README やヘルプ）への追記は PRD §11.3 で「任意」とされているのでスコープ外
- 注意事項:
  - context.md は dev-context が自動生成する想定なので、手書き追記を残すには本ファイル内の "Additional Notes" 等の固定セクションに書く方が安全という選択肢もあるが、既に手書き追記が混在しているため Config Service 行への直接追記で問題ない

## Files

- 変更: `docs/dev/context.md`
