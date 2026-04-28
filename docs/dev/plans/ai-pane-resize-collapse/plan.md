# Plan: ai-pane-resize-collapse

> Source PRD: `.dcs/20260428111106_ai_pane_resize_collapse/prd.md`
> Mode: Lightweight
> Created: 2026-04-28

## Requirements Summary

`aidd-fv` の TUI 右ペイン (`#right`) 内部の `#git` (GitInfoPanel) と `#ai` (AIChatPanel) について、

1. 既存 `Splitter` を Y 軸対応に拡張し、`#git` と `#ai` の間にドラッグ可能な水平 Splitter を新設する
2. Splitter 内部に折りたたみボタン (▼/▲) を配置し、ワンクリックで対象ペインをタイトル 1 行に縮小／元のサイズに復元する
3. 折りたたみは `#git` / `#ai` 相互排他 (mutual exclusion)
4. `#git` の高さと両ペインの折りたたみ状態を `config.yaml` (`panes` セクション直下) に永続化し、起動時に `clamp_heights` 経由で復元する
5. F9 / F10 のキーボードショートカットで同操作を提供
6. 既存 `Ctrl+B` (右ペイン全体トグル) との整合は親 `display` 連動で自動成立

## Design Overview

### コンポーネント構成 (右ペイン拡張部分)

```
#right (Vertical)
 ├─ #git (GitInfoPanel)              height 可変 / .collapsed 制御
 ├─ #splitter-vertical-right         NEW: Splitter axis="y" (height: 1)
 │   ├─ Button#collapse-git (左 dock, ▼/▲)
 │   └─ Button#collapse-ai  (右 dock, ▼/▲)
 └─ #ai (AIChatPanel)                1fr / .collapsed 制御
     ├─ #ai-header (NEW: Static "AI", height: 1)
     ├─ #ai-log
     └─ #ai-input
```

### 主要インターフェース変更点

1. **`Splitter`** (`commands/widgets/splitter.py`)
   - `__init__` に `axis: Literal["x", "y"] = "x"` 引数を追加
   - `axis="y"` 時は `screen_y` 差分で `target.styles.height` を更新
   - DEFAULT_CSS は axis 応じて `width: 1fr; height: 1` に切替

2. **`AIChatPanel`** (`commands/widgets/ai_chat_panel.py`)
   - compose 先頭に `Static("AI", id="ai-header", classes="pane-title")` を yield

3. **`services/config.py`**
   - `AppConfig` に `git_height: int | None = None` / `git_collapsed: bool = False` / `ai_collapsed: bool = False` を追加
   - 定数 `MIN_GIT_HEIGHT = 4` / `MIN_AI_HEIGHT = 6` を追加
   - `clamp_heights(git_h: int, terminal_h: int) -> int` を追加
   - 警告定数 `_WARN_GIT_HEIGHT_INVALID` / `_WARN_GIT_COLLAPSED_INVALID` / `_WARN_AI_COLLAPSED_INVALID` を追加
   - `load_config` / `save_config` の panes セクション拡張

4. **`tui_pane_state.py`**
   - 新規: `toggle_pane_collapse(app, target: Literal["git", "ai"]) -> None`
   - 新規: `collapse_pane(app, target) -> None` / `expand_pane(app, target) -> None`
   - 新規: `update_collapse_button_labels(app) -> None`
   - 既存 `make_pending_config` の引数に `git_height` / `git_collapsed` / `ai_collapsed` を追加し、全 save トリガで本ヘルパを通すパターンを維持

5. **`tui_app.py`**
   - `BINDINGS` に F9 / F10 を追加し `action_toggle_git_collapse` / `action_toggle_ai_collapse` を実装
   - `on_button_pressed` に `#collapse-git` / `#collapse-ai` 分岐を追加
   - `on_mount` で `cfg.git_height` を `clamp_heights` 経由で `#git.styles.height` に反映、`cfg.git_collapsed` / `cfg.ai_collapsed` で `.collapsed` 付与、両方 True なら `ai_collapsed` を False に矯正
   - `_last_git_height` / `_last_ai_height` を保持

6. **`tui_layout.py`**
   - `#right` Vertical 内、`#git` と `#ai` の間に `Splitter(axis="y", target_id="git", id="splitter-vertical-right")` を yield し、内部に Button 2 つを配置

7. **`tui_app.tcss`**
   - `#git.collapsed`, `#ai.collapsed` 内の子要素 `display: none`
   - 折りたたみペイン高さ 3 行 (border 込) 固定
   - `#ai-header`, `.pane-title` のスタイル
   - Splitter axis Y 用スタイル (`width: 1fr; height: 1`)

### `config.yaml` スキーマ拡張

```yaml
version: 1
panes:
  tree_width: 30
  right_width: 40
  right_visible: true
  git_height: 12          # NEW (int | None, None=未保存=1fr 等分)
  git_collapsed: false    # NEW (bool)
  ai_collapsed: false     # NEW (bool)
theme: gruvbox
ai: { ... }
```

### 永続化フロー

- Splitter ドラッグ完了 / 折りたたみトグル後、`make_pending_config` 経由で 500ms debounce save
- 全 save トリガが `make_pending_config` を通る既存パターンを維持

### 信号機サマリ

- 🔵: 既存 Splitter / Config / pane_state パターンに沿った変更（大半のタスク）
- 🟡: `MIN_AI_HEIGHT = 6` の根拠（border 2 + ai-header 1 + ai-input 3 = 6）。実機検証で調整余地あり
- 🟡: F9 / F10 が一部ターミナルで送信されない可能性 → ボタン併設で代替手段あり

## Task Dependency Graph

```
[Phase A: Splitter Y 軸対応]
  001-splitter-axis-y         (依存: なし)

[Phase B: Config 拡張]
  002-config-fields           (依存: なし)
  003-config-load-save        (依存: 002)
  004-clamp-heights           (依存: 002)

[Phase C: Layout / Widget 変更]
  005-ai-header-widget        (依存: なし)
  006-tcss-collapsed-styles   (依存: 005)
  007-layout-vertical-splitter (依存: 001, 005)

[Phase D: アクション / 状態管理]
  008-pane-collapse-helpers   (依存: 003, 004, 006)
  009-make-pending-config-extension (依存: 003, 008)
  010-tui-app-actions-bindings (依存: 008, 009)
  011-tui-app-on-mount-restore (依存: 008, 009)

[Phase E: テスト・ドキュメント]
  012-pane-collapse-state-test (依存: 008, 010, 011)
  013-pane-collapse-e2e-test  (依存: 010, 011)
  014-context-readme-update   (依存: 013)
```

## Cross-Plan Dependencies

- 既存 `right-pane-toggle` / `theme-persistence` / `pane-size-config` で確立された
  `make_pending_config` 経由 500ms debounce save パターンを継承する。
- 既存 `view-diff-header-bar` の `Static("...", classes="pane-title")` の慣行に沿って
  新規 `#ai-header` を実装する。

## References

- PRD: `.dcs/20260428111106_ai_pane_resize_collapse/prd.md`
- 既存 Splitter: `src/aidd_fv/commands/widgets/splitter.py`
- 既存 pane_state: `src/aidd_fv/commands/tui_pane_state.py`
- 既存 config: `src/aidd_fv/services/config.py`
- レイアウト: `src/aidd_fv/commands/tui_layout.py`
