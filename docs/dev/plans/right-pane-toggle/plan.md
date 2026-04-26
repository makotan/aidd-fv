# Plan: right-pane-toggle

> Mode: Lightweight
> Source PRD: [.dcs/20260426195116_right_pane_toggle/prd.md](../../../../.dcs/20260426195116_right_pane_toggle/prd.md)
> Created: 2026-04-26

## Requirements Summary

`aidd-fv` の TUI 右ペイン (`#right` = `GitInfoPanel` + `AIChatPanel`) と隣接 Splitter (`#splitter-right`) を、**Header 右端のトグルボタン** または **`Ctrl+B`** で開閉できるようにする。

- 閉じる前の幅を `_last_right_width` で記憶し、再表示時に `clamp_widths` 経由で復元
- 開閉状態は `config.yaml` の `panes.right_visible: bool` に永続化（既存 `_save_timer` の 500ms debounce を再利用）
- AIChatPanel フォーカス中の `Ctrl+B` でクラッシュしないようフォーカス退避
- 既存 `config.yaml`（`right_visible` キー無し）でも警告なし＝後方互換

## Design Overview

### コンポーネント構成

```
TuiApp (App)
 ├─ AppHeader (NEW: Header サブクラス, widgets/app_header.py)
 │   └─ Button#toggle-right (▶/◀, dock: right)
 ├─ Horizontal
 │   ├─ #tree
 │   ├─ #splitter-left
 │   ├─ #view
 │   ├─ #splitter-right   ← display で表示制御
 │   └─ #right            ← display で表示制御
 └─ Footer (BINDINGS から ^B Right pane を自動表示)
```

### インターフェース

`AppConfig`（services/config.py）に **bool フィールド追加**（🔵 既存 frozen dataclass パターン踏襲）:

```python
@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True   # NEW
```

`TuiApp` の追加:

```python
# 🔵 instance fields
self._last_right_width: int | None = None
self._right_visible: bool = True

# 🔵 BINDINGS
Binding("ctrl+b", "toggle_right_pane", "Right pane")

# 🔵 action
def action_toggle_right_pane(self) -> None: ...

# 🔵 button click handler
def on_button_pressed(self, event: Button.Pressed) -> None:
    if event.button.id == "toggle-right":
        self.action_toggle_right_pane()
```

`AppHeader`（widgets/app_header.py、新規 🔵）:

```python
class AppHeader(Header):
    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Button("▶", id="toggle-right")
```

### データフロー

```
[起動]
load_config() → AppConfig(right_visible=保存値 or True)
  ↓
on_mount: 幅初期化 → self._right_visible = cfg.right_visible
  ↓
非表示なら #right.display=False, #splitter-right.display=False, ボタン◀

[トグル: クリック / Ctrl+B]
  ↓
focused が #right 配下なら view または App root にフォーカス退避
  ↓
表示中: _last_right_width 退避 → display=False
非表示中: display=True → clamp_widths で幅復元
  ↓
self._right_visible 反転 + Header ボタンラベル更新
  ↓
_schedule_save_pane_state() → AppConfig 新規生成 → _pending_config 差し替え → 500ms debounce で save_config
```

### 信号機サマリ

| 設計要素 | 確信度 |
|---|---|
| `AppConfig.right_visible` 追加（既存 frozen 構造踏襲） | 🔵 |
| `Ctrl+B` バインディング・action_* 命名 | 🔵 |
| `display=False` での非表示 | 🔵 |
| `clamp_widths` による幅復元 | 🔵 |
| `Header.compose` のオーバーライド | 🟡（Textual 内部 API、フォールバック必要） |
| AIChatPanel フォーカス退避先 | 🟡（`set_focus(None)` を第一選択） |
| 型不正時の bool 厳格チェック | 🟡（PRD 未定義、既存 `_is_strict_int` 設計と一貫させる） |

## Task Dependency Graph

```
T001 (config schema) ─┬─→ T003 (toggle action + on_mount + binding) ─→ T004 (persist + resize guard) ─→ T005 (E2E + docs)
                      │
T002 (AppHeader + layout) ─┘
```

- **T001 と T002 は並列実行可**
- **T003 は T001 + T002 完了後**
- **T004 は T003 完了後**
- **T005 は T004 完了後**

## Tasks

| ID | Title | Priority | Complexity | Depends |
|---|---|---|---|---|
| 001 | Config schema に `right_visible` を追加 | 1 | low | — |
| 002 | AppHeader ウィジェット新設と layout 差し替え | 1 | medium | — |
| 003 | TuiApp トグルアクション・キーバインド・起動時復元 | 2 | medium | 001, 002 |
| 004 | 永続化連携と splitter リサイズガード | 2 | low | 003 |
| 005 | E2E テストとドキュメント更新 | 3 | medium | 004 |

## Cross-Plan Dependencies

なし。`pane-size-config` プランで導入済みの `AppConfig` / `_save_timer` / `clamp_widths` 基盤の拡張のみ。

## Open Questions（実装中に判断する）

1. `Header.compose` のオーバーライドが現行 Textual バージョンで動作するか → T002 で Pilot 検証。動作しない場合は `Horizontal` ベースの自作ヘッダーへフォールバック。
2. AIChatPanel の `Input` フォーカス時の `Ctrl+B` で実際にクラッシュするか → T005 の E2E でクラッシュ再現確認の上、`set_focus(None)` で防御。
3. `bool` 厳格チェックで `int(1)` を受けるか → 既存の `_is_strict_int` と一貫して **拒否+警告+True フォールバック**。
