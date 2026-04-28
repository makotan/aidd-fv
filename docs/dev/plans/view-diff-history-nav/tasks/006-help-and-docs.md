---
id: "006"
title: "help 画面 + README の更新"
status: done
priority: 3
dependencies: ["003"]
estimated_complexity: low
---

# Task: help 画面 + README の更新

## Goal

`Ctrl+[` / `Ctrl+]` キーバインドを `?` で開く `HelpScreen` の Shortcuts タブで参照可能にする (BINDINGS が `show=False` なので Shortcuts セクションには出ないが、機能ノート枠で利用方法を案内する)。`README.md` の機能リスト・使い方セクションに履歴ナビゲーション機能を追記する。`docs/dev/context.md` の「Key Entry Points」テーブルに新規モジュール `tui_file_history.py` の行を追加する。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py — _render_shortcuts() 内 notes に追加
notes: list[tuple[str, list[str]]] = [
    # ... 既存の GitInfoPanel / View 自動検索ノート ...
    (
        "## ファイル閲覧履歴ナビゲーション",
        [
            "  view/diff パネルのヘッダ右端 ◀ ▶ ボタン または "
            "Ctrl+[ / Ctrl+] でブラウザ風に直前ファイルへ戻る／進む",
            "  当時の view/diff モードと行カーソル位置が復元されます",
            "  履歴は最大50件、worktree 切替で自動クリア",
        ],
    ),
]
```

```markdown
<!-- README.md — 機能セクションに追記 -->
- ファイル閲覧履歴ナビゲーション (◀ ▶ / `Ctrl+[` / `Ctrl+]`): ブラウザ風に直前のファイルへ戻る・進む。view/diff モードと行カーソル位置が復元される。
```

```markdown
<!-- docs/dev/context.md — Key Entry Points 表に1行追加 -->
| File History | `src/aidd_fv/commands/tui_file_history.py` | 履歴 back/forward スタック (UI 非依存純粋ロジック) 🔵 |
```

## Test Strategy

- [ ] `tests/test_help_screen.py` — 既存の機能ノート検証パターンに 1 ケース追加: HelpScreen を開いて `Static`/`Label` の text 中に "ファイル閲覧履歴" or "Ctrl+[" を含む行が存在することを確認
- [ ] `uv run pytest tests/test_help_screen.py` が pass
- [ ] `README.md` の Markdown 構文が崩れていないこと (lint 任意)
- [ ] `docs/dev/context.md` のテーブル整列を維持

## Implementation Notes

- `Binding(... show=False)` のままにする (キーをショートカット一覧に出すと `Ctrl+[` の表記が端末によって読みにくいため。機能ノート文中に表記する方針)。
- 既存の `notes` リストは `_render_shortcuts` 内に直書きされている。同じパターンで 3 番目のエントリを追加する。
- README の構成を確認し、既存「TUI 機能」リストの末尾に追加する形にする。位置が見当たらない場合は適切なセクションを 1 つ作る。
- `docs/dev/context.md` の更新は dev-context が次回上書きする可能性があるため、テーブル末尾追加の最小差分に留める (該当ファイルが存在することの記録目的)。

## Files

- 変更: `src/aidd_fv/commands/widgets/help_screen.py`
- 変更: `tests/test_help_screen.py`
- 変更: `README.md`
- 変更: `docs/dev/context.md`
