---
id: "014"
title: "docs/dev/context.md と README にレイアウト・ショートカットを追記"
status: done
priority: 4
dependencies: ["013"]
estimated_complexity: low
---

# Task: docs/dev/context.md と README にレイアウト・ショートカットを追記

## Goal

`docs/dev/context.md` の TUI レイアウト節に水平 Splitter (`#splitter-vertical-right`) と折りたたみフロー (`▼`/`▲` ボタン, F9/F10) を追記する。`README.md` にショートカット F9/F10 を追加する。

## Interfaces

`docs/dev/context.md` への追記項目:

```
### 右ペイン内部レイアウト (ai-pane-resize-collapse)

- #right Vertical 内の #git と #ai の間に水平 Splitter `#splitter-vertical-right`
  (axis="y", target=#git) を配置。Y 軸ドラッグで `#git.styles.height` を更新する。
- Splitter 1 行内に左 dock の `Button#collapse-git` (▼/▲) と右 dock の
  `Button#collapse-ai` (▲/▼) を配置。クリックで対象ペインを `.collapsed` クラスで
  3 行 (border 2 + コンテンツ 1) に折りたたむ。`#ai-header` (Static "AI") を
  AIChatPanel の compose 先頭に追加し、折りたたみ中もタイトルが見える。
- 相互排他: `tui_pane_state.toggle_pane_collapse` が他方を自動展開。両方 True
  状態は `load_config` 時 `ai_collapsed=False` に矯正。
- 永続化: `panes.git_height: int | None` / `panes.git_collapsed: bool` /
  `panes.ai_collapsed: bool` を `config.yaml` に常に書く。500ms debounce で
  `make_pending_config` 経由保存。下限値 `MIN_GIT_HEIGHT = 4` /
  `MIN_AI_HEIGHT = 6` と `clamp_heights(git_h, terminal_h)` で境界保証。
- ショートカット: F9 (Git collapse) / F10 (AI collapse)。Ctrl+B (右ペイン全体)
  との整合は親 #right の display 連動で自動成立。

### 関連テスト
- tests/test_pane_collapse_state.py — 状態遷移ヘルパ単体
- tests/test_pane_collapse_e2e.py — Pilot シナリオ (クリック/F9/F10/ドラッグ/再起動)
- tests/test_splitter_axis.py — Splitter axis="x"/"y" の挙動
```

`README.md` への追記項目: TUI ショートカット表に `F9 Git collapse` / `F10 AI collapse` を追加。

> 信号機: 🔵 (実装が確定した内容を記録するのみ)

## Test Strategy

- [ ] `docs/dev/context.md` に水平 Splitter / 折りたたみフロー / 永続化キー / ショートカットの記載がある
- [ ] `README.md` に F9 / F10 のショートカットが記載されている
- [ ] Markdown のリンク (関連テスト等) が壊れていない (相対パス確認)

## Implementation Notes

- 参照すべき既存コード:
  - `docs/dev/context.md:118-181` (TUI レイアウト節 既存記述)
  - `README.md` (現ショートカット表)
- 実装のヒント:
  - 既存 `### 右ペイン制御フロー` の直後に `### 右ペイン内部レイアウト (ai-pane-resize-collapse)` を追加
  - `#splitter-vertical-right` のような ID には backtick を付ける
- 注意事項: 実装が完全に終わってから書く (PRD やタスクの内容と乖離が出ないようにする)

## Files

- 変更: `docs/dev/context.md`
- 変更: `README.md`
