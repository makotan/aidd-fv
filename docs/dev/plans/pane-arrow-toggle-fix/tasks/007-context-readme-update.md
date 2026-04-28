---
id: "007"
title: "context.md / README の記述を更新"
status: pending
priority: 4
dependencies: ["006"]
estimated_complexity: low
---

# Task: context.md / README の記述を更新

## Goal

`docs/dev/context.md` と必要なら `README.md` の右ペイン制御フロー解説を、新しい
3 ステート機械モデルに合わせて書き直す。旧 collapse-* ボタンの記述を削除し、
`#pane-arrow-up` / `#pane-arrow-down` の意味と F9/F10 のキーバインド説明を更新する。

## Test Strategy

- [ ] context.md の「右ペイン内部レイアウト (ai-pane-resize-collapse)」セクションが
      新ボタン ID と 3 ステート遷移表を反映している
- [ ] 旧 `#collapse-git` / `#collapse-ai` の文字列がドキュメントから消えている
- [ ] F9/F10 のラベルが「Git collapse / AI collapse」から「Pane ▲ / Pane ▼」相当に
      更新されている

## Implementation Notes

- 参照: `docs/dev/context.md:175-205`（右ペイン内部レイアウト）
- README の TUI 説明（あれば）も同様に更新
- 関連テストファイル一覧（context.md 末尾）も新規 `test_pane_state_machine.py` /
  `test_arrow_button_state.py` を追記し、旧 `test_pane_collapse_state.py` の説明を
  3 ステート機械観点に書き直す

## Files

- 変更: `docs/dev/context.md`
- 変更（必要時）: `README.md`
