# Plan: pane-arrow-toggle-fix

> Mode: Lightweight
> Created: 2026-04-28
> Source: 「サイドバーの▲と▼の動きが想定とだいぶ異なります。たとえば▼でAIペインを一番小さくしてその後に▲を押すともとに戻る。みたいなイメージでしたがちゃんと動きませんでした」

## Requirements Summary

`#splitter-vertical-right` 内に並ぶ ▲ / ▼ ボタンの挙動が、ユーザーのメンタルモデル
（境界を上下に押し下げる方向操作）と乖離しているため、3 ステート機械として再設計する。

### 現在の挙動（バグ扱い）

| ボタン | id | 押下時 | ラベル |
|--------|----|--------|--------|
| 左 | `#collapse-git` | `toggle_pane_collapse(app, "git")` — git の collapse をトグル | git collapsed=▲ / expanded=▼ |
| 右 | `#collapse-ai` | `toggle_pane_collapse(app, "ai")` — ai の collapse をトグル | ai collapsed=▼ / expanded=▲ |

- 各ボタンは「自分が指す側を collapse する」独立トグル
- 相互排他（mutual exclusion）で他方が collapsed なら自動展開
- 結果として ▼ を押すと AI が **拡大** され（git が collapsed されるため）、ユーザーの
  「▼ で AI を縮める」期待と逆。▼→▲ の対称性も成立しない。

### 望ましい挙動（3 ステート境界モデル）

```
状態: [git-collapsed] ⇄ [default] ⇄ [ai-collapsed]

▲ ボタン: 状態を 1 つ「上」へ動かす
   ai-collapsed → default → git-collapsed
▼ ボタン: 状態を 1 つ「下」へ動かす
   git-collapsed → default → ai-collapsed
```

- `▼ → ▲` は default に戻り、`▲ → ▼` も default に戻る（対称性 ✓）
- 端で押した場合は no-op（ボタンを `disabled` にして dim 表示）

## Design Overview

### コンポーネント構成（Splitter 内部）

```
#splitter-vertical-right (Splitter axis="y", target="git")
 ├─ Button#pane-arrow-up    (左 dock, label="▲", 固定)
 └─ Button#pane-arrow-down  (右 dock, label="▼", 固定)
```

旧 `#collapse-git` / `#collapse-ai` は廃止する（ID と意味が一致しないため）。
config.yaml スキーマ (`git_collapsed` / `ai_collapsed` / `git_height`) は変更しない —
3 ステートはこの 2 フラグの組合せで表現可能（両方 True は不正のため矯正、
それ以外で default / git-collapsed / ai-collapsed を一意に表現）。

### 主要インターフェース変更点

1. **`tui_pane_state.py`**
   - 新規: `PaneState = Literal["git-collapsed", "default", "ai-collapsed"]`
   - 新規: `current_pane_state(app) -> PaneState` — 既存 collapse クラスから派生
   - 新規: `step_pane_state(app, direction: Literal["up", "down"]) -> None`
     - `up`: ai-collapsed → default → git-collapsed
     - `down`: git-collapsed → default → ai-collapsed
     - 端なら no-op、内部で `expand_pane`/`collapse_pane` を組み立てる
   - 削除: `toggle_pane_collapse` （3 ステート機械が置き換える。callers も更新）
   - 改名: `update_collapse_button_labels` → `update_arrow_button_state`
     - 固定ラベル（`▲` / `▼`）。両端で `disabled = True`、それ以外 `disabled = False`

2. **`tui_layout.py`**
   - Splitter 内の Button を新 ID で yield する順を `▲` → `▼`（左→右）にする
   - `id="pane-arrow-up"` (label `▲`) / `id="pane-arrow-down"` (label `▼`)

3. **`widgets/splitter.py`**
   - `on_mouse_down` のドラッグ抑止 ID リストを `("pane-arrow-up", "pane-arrow-down")` に更新

4. **`tui_app.py`**
   - `on_button_pressed`: 新 ID 分岐（`pane-arrow-up` / `pane-arrow-down`）→ `step_pane_state`
   - `action_toggle_git_collapse` / `action_toggle_ai_collapse` →
     `action_pane_arrow_up` / `action_pane_arrow_down` にリネーム、F9/F10 もそれぞれ
     上ステップ/下ステップにマップ（キーボードでも対称操作）

5. **`tui_app.tcss`**
   - `#splitter-vertical-right Button#collapse-git` 等のセレクタを新 ID へ更新
   - 新規: `#splitter-vertical-right Button:disabled { color: $text-muted; }` で
     端の dim 表現

### 状態遷移詳細（step_pane_state）

| 現状態 | direction="up" | direction="down" |
|--------|----------------|------------------|
| ai-collapsed | expand(ai) → default | no-op |
| default | collapse(git) → git-collapsed | collapse(ai) → ai-collapsed |
| git-collapsed | no-op | expand(git) → default |

実装では既存の `expand_pane` / `collapse_pane` を組み合わせる。
mutual-exclusion の自動展開ロジックは `step_pane_state` 経由では発生しない
（隣接ステートへの遷移なので、必要な相手側の処理は明示的に実行する）。

### 永続化

- 既存 `make_pending_config` の経路をそのまま使う（`git_collapsed` / `ai_collapsed`
  は `_resolve_collapsed_flags` で `.collapsed` クラスから派生される）
- `git_height` 退避ロジック（`_last_git_height`）も既存のまま — `default` 状態で
  Splitter ドラッグした高さが退避され、`ai-collapsed`/`git-collapsed` から
  `default` に戻る際にこの値で復元される

### 信号機サマリ

- 🔵 既存 `expand_pane` / `collapse_pane` / `make_pending_config` パターンの再利用
- 🔵 config.yaml スキーマ無変更（旧 config から完全互換）
- 🟡 端でのボタン `disabled` 化（Textual `Button.disabled` の振る舞いはサポート済みだが
  splitter 内 dock 配置との CSS 干渉があれば調整）
- 🟡 旧 ID `#collapse-git` / `#collapse-ai` を削除するため、これらを参照する既存テストは
  更新対象（廃止／書き換え）

## Task Dependency Graph

```
[Phase A: 状態機械]
  001-pane-state-machine          (依存: なし) — step_pane_state + current_pane_state

[Phase B: レイアウト / ID 変更]
  002-arrow-button-layout         (依存: 001) — tui_layout.py + splitter mouse guard

[Phase C: ラベル / disabled]
  003-arrow-button-labels         (依存: 001, 002) — 固定ラベル + 端で disabled

[Phase D: アプリ統合]
  004-tui-app-integration         (依存: 001, 002) — on_button_pressed / F9 / F10

[Phase E: テスト・ドキュメント]
  005-pane-state-machine-tests    (依存: 001) — 単体テスト
  006-arrow-toggle-e2e-tests      (依存: 002, 003, 004) — Pilot E2E（▼▲ 対称性）
  007-context-readme-update       (依存: 006) — context.md / README 更新
```

## Cross-Plan Dependencies

- 既存 Plan `ai-pane-resize-collapse` を上書き再設計する形になる。同 Plan の
  `expand_pane` / `collapse_pane` / `make_pending_config` / `_resolve_collapsed_flags`
  / `restore_pane_collapse_state` は引き続き利用する（変更しない）。
- `ai-pane-resize-collapse` の永続化フィールド (`git_collapsed` / `ai_collapsed` /
  `git_height`) はそのまま、互換性を維持する。

## References

- 旧 Plan: `docs/dev/plans/ai-pane-resize-collapse/plan.md`
- 状態管理: `src/aidd_fv/commands/tui_pane_state.py`
- レイアウト: `src/aidd_fv/commands/tui_layout.py`
- Splitter: `src/aidd_fv/commands/widgets/splitter.py`
- App: `src/aidd_fv/commands/tui_app.py`
- スタイル: `src/aidd_fv/commands/tui_app.tcss`
