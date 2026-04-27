---
id: "007"
title: "tui_app.tcss にヘッダ/リストのスタイルを追加し HelpScreen / README を更新する"
status: done
priority: 3
dependencies: ["006"]
estimated_complexity: low
---

# Task: tui_app.tcss にヘッダ/リストのスタイルを追加し HelpScreen / README を更新する

## Goal

GitInfoPanel の新構造に合わせて CSS を追記し、ユーザ可視機能（クリック連動・worktree アイコン）を HelpScreen と README に反映する（PRD §5.4.4 / §6.1 フェーズ4）。

## Interfaces

CSS 追加（`src/aidd_fv/commands/tui_app.tcss`）:

```css
/* 🔵 PRD §5.4.4 */
#git-header {
    height: 2;        /* アイコン + branch 1 行 + 区切り */
    padding: 0 1;
}

#git-list {
    height: 1fr;
}
```

> 既存 `#git { height: 1fr; border: solid $primary; }` はそのまま維持する。

ドキュメント追加（`HelpScreen` 該当タブ・READMEの GitInfoPanel 言及箇所）:
- 「右上の更新ファイル一覧で Enter / クリックすると中央ペインで開き、Tree が該当ノードまで自動展開される」
- 「main worktree は 🌿 / linked worktree は 🌴 でヘッダに表示される」

> 信号機: 🔵（CSS 値は PRD §5.4.4 で明記、HelpScreen / README はユーザ可視機能の追記のみ）

## Test Strategy

CSS 単体のテストは作らない（Textual の rendering 検証は既存統合テストで担保される）。ドキュメント更新の正確性のみ目視で確認する。

- [ ] `uv run aidd-fv tui` を起動し、GitInfoPanel のヘッダ高さ 2 行 + 一覧領域が `1fr` で表示されることを目視確認
- [ ] HelpScreen の Git 関連タブ（既存タブ構成を確認のうえ適切な場所）にクリック連動 / worktree アイコンの説明が追記されている
- [ ] README に GitInfoPanel への言及がある場合、新仕様に合わせて表記が更新されている（言及がなければ追加不要）
- [ ] `uv run ruff format --check .` / `uv run ruff check .` 通過

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss:23-26`（既存 `#git` 定義）
  - HelpScreen 実装: `src/aidd_fv/commands/widgets/`（`help_screen.py` 等の存在を確認のうえ追記。なければ HelpScreen の該当箇所をテキスト検索で特定する）
  - README: `README.md` ルート直下
- 実装のヒント:
  - CSS は既存の `#ai`, `#ai-log`, `#ai-input` スタイルブロックの近くに配置すると一貫する。
  - HelpScreen への追記は最小限の 1-2 行追記で十分（情報過多にしない）。
  - ヘルプタブが既存の `Bindings` を自動生成する仕組みなら、追記は不要 — 既存の生成ロジックを確認してから判断する。
- 注意事項:
  - PRD R-03 のとおり絵文字 `🌿` `🌴` は端末によって 2 セル幅扱いされる可能性があるため、CSS で固定幅を強制しない（`#git-header` の `padding: 0 1` で吸収）。
  - 本タスクは「動作変更なし・スタイルとドキュメントのみ」のためテストファイル追加は不要。

## Files

- 新規: なし
- 変更:
  - `src/aidd_fv/commands/tui_app.tcss`
  - HelpScreen 該当ファイル（実装時に特定）
  - `README.md`（GitInfoPanel への言及がある場合のみ）
- テスト: なし（既存統合テストで担保）
