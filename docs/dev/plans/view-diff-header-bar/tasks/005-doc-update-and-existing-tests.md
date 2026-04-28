---
id: "005"
title: "ドキュメント更新と既存テストの新レイアウト追従"
status: done
priority: 4
dependencies: ["002", "003", "004"]
estimated_complexity: low
---

# Task: ドキュメント更新と既存テストの新レイアウト追従

## Goal

`docs/dev/context.md` の TUI レイアウト記述を新方式に書き換え、既存テスト (`test_file_view_pane_layout.py` / `test_file_view_pane_history_buttons.py` / `test_file_view_pane_tabs_visible.py`) のアサートを新レイアウトに合わせて更新する。lint / format / 全テスト green を達成する。

## Interfaces

ドキュメント更新箇所 (`docs/dev/context.md` 134-141 行付近、現行は以下のような記述):

```markdown
- `FileViewPane` の履歴ナビゲーションボタン (◀ `#history-back` / ▶ `#history-forward`)
  は View/Diff タブ行の右端に同じ行で配置される (Plan: view-diff-nav-position)。
  ...
- 履歴ボタンは `#file-view-header` の `layers: base nav` の **nav レイヤー**で
  `dock: top` + `align: right top` の overlay として配置され...
```

→ 新レイアウト記述に置換 (案):

```markdown
- `FileViewPane` は 2 段構成。上段の `#file-view-titlebar` (height: 1) に
  ファイル名表示用 `Static#file-view-path` (cwd 相対パス、左省略) と
  履歴ナビゲーションボタン (◀ `#history-back` / ▶ `#history-forward`) を
  横並びで配置する (Plan: view-diff-header-bar)。下段の `TabbedContent#tabs` は
  `width: 100%` で `#view` ペインの全幅を占有し、View/Diff タブと
  本文 (TextArea / DiffView) を内包する。
```

既存テスト更新方針:

| テスト | 変更内容 |
|------|------|
| `tests/test_file_view_pane_layout.py:28` | `_USE_TITLEBAR_ROW = True` (False から切替) |
| `tests/test_file_view_pane_layout.py:55-89` | `_USE_TITLEBAR_ROW = True` 分岐を有効化。`#file-view-header` 参照を `#file-view-titlebar` に置換。`back.region.y < tabs_y` を assert |
| `tests/test_file_view_pane_history_buttons.py` | `test_tabbed_content_uses_full_view_pane_width` の許容を strict 化 (`tabs.region.width >= view.content_region.width - 1`)。`_HISTORY_BUTTONS_MAX_WIDTH` ベースの緩和があれば撤去 |
| `tests/test_file_view_pane_tabs_visible.py` | X 軸非重複 → Y 軸非重複に書換 (`back.region.y != tabs_header.region.y`) |

> 信号機: 全要素 🔵 (機械的な書換)。

## Test Strategy

- [ ] `uv run pytest` が全件 Green
- [ ] `uv run ruff check .` が clean
- [ ] `uv run ruff format --check .` が clean
- [ ] `docs/dev/context.md` の TUI レイアウト節の記述が新方式と一致 (`#file-view-titlebar` / `#file-view-path` / `#tabs` の役割が読み取れる)
- [ ] 過去 Plan への言及 (`view-diff-full-width` / `view-diff-tab-restore` / `view-diff-nav-position`) が context.md から消えている、もしくは「過去 Plan の経緯参照」として簡潔にまとめられている

## Implementation Notes

- 参照すべき既存コード:
  - `docs/dev/context.md:118-178` — TUI レイアウト節全体
  - `tests/test_file_view_pane_layout.py:28-95` — `_USE_TITLEBAR_ROW` 分岐
  - `tests/test_file_view_pane_history_buttons.py` — `test_tabbed_content_uses_full_view_pane_width`
  - `tests/test_file_view_pane_tabs_visible.py` — X 軸非重複アサート
- 実装のヒント:
  - context.md は事実の記述に留める。Plan の意思決定理由は `docs/dev/plans/view-diff-header-bar/plan.md` 側で完結している。
  - 既存テストの書換時は **緩和ではなく strict 化** の方向で書く (Plan: `view-diff-tab-restore` で導入された緩和を撤回するのが今回の目的)。
- 注意事項:
  - `tests/test_file_view_pane_titlebar.py` (Task 001 で新規作成) は本タスクで触らない。
  - `_USE_TITLEBAR_ROW = True` への切替で過去の `False` 分岐コードはまるごと不要になる。`if _USE_TITLEBAR_ROW: ... else: ...` の構造自体を撤廃して True 一択に直すのも可 🔵 (フィーチャーフラグ的に残す必要はない)。

## Files

- 変更:
  - `docs/dev/context.md`
  - `tests/test_file_view_pane_layout.py`
  - `tests/test_file_view_pane_history_buttons.py`
  - `tests/test_file_view_pane_tabs_visible.py`
- 新規: なし
