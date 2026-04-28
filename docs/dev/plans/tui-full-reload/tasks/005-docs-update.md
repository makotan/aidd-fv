---
id: "005"
title: "README / context.md のドキュメント更新"
status: done
priority: 3
dependencies: ["003"]
estimated_complexity: low
---

# Task: README / context.md のドキュメント更新

## Goal

`Ctrl+R` の挙動拡張を README と (必要なら) `docs/dev/context.md` の TUI 節に反映し、利用者と次の開発者向けに周知する。

## Interfaces

ドキュメント更新のため API なし。ただし以下の文言整合を要件とする:

- README:
  - `Ctrl+R` の説明を「ファイルビューを再読込」相当から「Reload (file + tree + git + search)」相当に更新
- `docs/dev/context.md`:
  - TUI レイアウト節 or キーバインド一覧があれば `Ctrl+R` の動作説明を更新
  - 該当節がない場合は無理に追記しない (Plan 設計判断 🟡)
- TUI フッター表示は既存ラベル `Reload` のまま (PRD §6.1 タスク 5 に明示)

> 信号機: 🔵 README 更新は必須。🟡 context.md 更新は該当節の有無に依存。

## Test Strategy

ドキュメントタスクのため自動テストなし。レビュー観点:

- [ ] README の `Ctrl+R` 行が新仕様 (file + tree + git + search) を表現している
- [ ] `docs/dev/context.md` に既存の `Ctrl+R` 説明があれば最新化されている。なければ追記不要
- [ ] フッターラベル変更が **行われていない** ことを目視確認 (`Binding("ctrl+r", "reload", "Reload")` が `tui_app.py:77` のままであること)
- [ ] `docs/dev/plans/tui-full-reload/plan.md` への相対リンクを README または context.md のいずれかから (任意で) 設置

## Implementation Notes

- 参照すべき既存コード:
  - `README.md` のキーバインド一覧
  - `docs/dev/context.md` の "TUI レイアウトと右ペイン制御フロー" 節 (`docs/dev/context.md:118` 以降)
- 実装のヒント:
  - 既存 README にキーバインド一覧テーブルがあればその行を上書き、なければ近くの動作説明文に「+ ツリー / git / 検索結果も同時に最新化」を追記
  - 過剰に詳細化せず 1〜2 行で要点のみ (利用者向けドキュメント)
- 注意事項:
  - PRD `.dcs/.../prd.md` への参照リンクは README に貼らない (ドラフト扱い)
  - 変更箇所が README 1ファイルのみの場合は PR description で言及するだけでも可

## Files

- 新規: なし
- 変更: `README.md` (必須), `docs/dev/context.md` (該当節がある場合のみ)
- テスト: なし
