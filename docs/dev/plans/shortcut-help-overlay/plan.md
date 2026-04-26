# Plan: shortcut-help-overlay

PRD: [.dcs/20260427042011_shortcut_help_overlay/prd.md](../../../../.dcs/20260427042011_shortcut_help_overlay/prd.md)

## Requirements Summary

aidd-fv の Textual TUI に「ショートカットヘルプオーバーレイ」を追加する。

- グローバル `?` で `HelpScreen(ModalScreen[None])` を `push_screen` で表示、`esc` で閉じる
- 中央配置の幅 80% / 高さ 80% モーダル
- `TabbedContent` を採用し `"Shortcuts"` タブ1つから開始（将来 Config タブ追加に備える）
- セクション順: **Global → Current pane (tree/view/right) → Other**
- Splitter フォーカス時は「Current pane: なし」フォールバック
- `show=False` のキーは「[隠し]」バッジ付きで表示
- BINDINGS は実行時にクラス属性を走査して動的列挙（手動メンテ不要）
- 表示は「キー + 説明 + 隠しバッジ」のみ（アクション名は出さない）

## Design Overview

### モジュール配置

| 種類 | パス | 役割 |
|------|------|------|
| 新規 | `src/aidd_fv/commands/widgets/help_screen.py` | `HelpScreen` 本体・集約ヘルパー |
| 修正 | `src/aidd_fv/commands/tui_app.py` | `?` バインドと `action_show_help()` 追加 |
| 修正 | `src/aidd_fv/commands/tui_app.tcss` | `HelpScreen` 用 CSS 追記 |
| 新規 | `tests/test_help_screen.py` | ヘルプ画面のスモーク + 機能テスト |

### 主要インターフェース（インターフェースファースト契約）

```python
# src/aidd_fv/commands/widgets/help_screen.py

PANE_IDS: tuple[str, ...] = ("tree", "view", "right")  # 🔵 既存3ペイン id
HELP_KEY: str = "?"                                    # 🔵 PRD F-01
HIDDEN_BADGE: str = "  [隠し]"                          # 🔵 PRD F-07

# 行 = (key, description, hidden) のタプル
Row = tuple[str, str, bool]


class HelpScreen(ModalScreen[None]):                   # 🔵 既存 AICommandPalette 慣習
    BINDINGS = [Binding("escape", "dismiss", "Close")] # 🔵 PRD F-02
    def compose(self) -> ComposeResult: ...            # 🔵 TabbedContent + TabPane("Shortcuts") + VerticalScroll(#help-shortcuts-body)
    def on_mount(self) -> None: ...                    # 🔵 セクション動的生成


# 純関数ヘルパー（モジュールレベル, ユニットテスト可能）
def _resolve_current_pane(app: App) -> Widget | None:  # 🔵 PRD F-05/F-06
def _bindings_of(widget: Widget) -> list[Row]:         # 🔵 子孫含む BINDINGS 列挙
def _global_bindings(app: App) -> list[Row]:           # 🔵 App クラス BINDINGS のみ
def _to_row(b: Binding | tuple) -> Row:                # 🟡 Binding/tuple 両対応の正規化レイヤー
def _format_key(key: str) -> str:                      # 🟡 表示用整形（必要に応じて）
```

### TuiApp 側の差分

```python
# src/aidd_fv/commands/tui_app.py
BINDINGS = [
    ...,
    Binding("?", "show_help", "Help"),  # 🔵 PRD F-01 追加
]

def action_show_help(self) -> None:
    self.push_screen(HelpScreen())       # 🔵 既存 AICommandPalette と同じ呼び出しパターン
```

### セクション組み立てロジック

1. **Global** — `App` クラスの `BINDINGS` を `_to_row` 正規化して列挙
2. **Current pane** — `_resolve_current_pane(app)` で取得した widget を `_bindings_of` で平坦化
   - 取れない場合（Splitter フォーカス等）は「Current pane: なし」見出しのみ
3. **Other** — `PANE_IDS` のうち current 以外を `app.query_one(f"#{pid}")` で取得して集約
4. dedup: `(key, description)` で重複除去（DiffView 等が深い階層を持つ場合の防御）

## Task Dependency Graph

```
001 (HelpScreen skeleton + ? バインド連携)
  └── 003 (on_mount でセクション描画 + CSS)
002 (BINDINGS 集約純関数ヘルパー)
  └── 003 (on_mount でセクション描画 + CSS)
```

001 と 002 は並行可能。003 は両方の完了後。

## Task List

| ID | Title | Complexity | Depends |
|----|-------|------------|---------|
| 001 | HelpScreen の骨組みと `?` での表示／`esc` 閉じる連携 | low | - |
| 002 | BINDINGS 集約ヘルパー（純関数群） | medium | - |
| 003 | セクション動的描画・隠しバッジ・CSS・フォールバック | medium | 001, 002 |

## Cross-Plan Dependencies

なし。プロセス内完結。既存 `AICommandPalette` の `ModalScreen` パターンを参考実装として再利用するのみ。

## Confidence Map (信号機)

| 設計要素 | 信号 | 根拠 |
|----------|------|------|
| `ModalScreen` + `push_screen` パターン | 🔵 | `AICommandPalette` で実績あり |
| `Binding("escape", "dismiss", ...)` | 🔵 | 既存パターン踏襲 |
| `PANE_IDS = ("tree","view","right")` | 🔵 | 既存レイアウト ID と一致 |
| `TabbedContent` + `TabPane` を1タブから始める | 🔵 | PRD で明示採用 |
| `Binding` API（`.key`, `.description`, `.show`）の属性アクセス | 🟡 | Textual バージョン依存 → `_to_row` で正規化吸収 |
| `walk_children(with_self=True)` の使用 | 🟡 | PRD 推奨だが API 名揺れリスクあり → ラッパー局所化 |
| `(key, description)` で dedup | 🟡 | 同一 widget 木の重複防御として妥当 |
| 「[隠し]」バッジの日本語表記 | 🔵 | PRD F-07 明示 |
