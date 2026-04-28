---
plan_name: view-diff-history-nav
mode: lightweight
source_prd: .dcs/20260428060821_view_diff_history_nav/prd.md
created: 2026-04-28
---

# Plan: view-diff-history-nav

## Requirements Summary

aidd-fv の TUI 中央ペインの View/Diff (`FileViewPane`) に、ブラウザ風の「戻る／進む」相当のファイル閲覧履歴ナビゲーションを追加する。

- ヘッダ右端に `◀` / `▶` ボタン、`Ctrl+[` / `Ctrl+]` キーバインドの 2 系統で操作可能
- 履歴は `(file_path, mode, cursor_line)` を最大 50 件、`collections.deque` ベースの back/forward スタックで管理
- 同一ファイルは上書き、新規 push で forward 破棄、worktree 切替時は履歴クリア
- 永続化なし（プロセス終了で消失）
- 履歴端では UI 側ボタン disabled、キー操作はノーオペ
- 削除済みファイルへのジャンプは notification 表示か無操作にフォールバック

詳細仕様は `.dcs/20260428060821_view_diff_history_nav/prd.md` を参照。

## Design Overview

### モジュール構成

```
TuiApp (tui_app.py)
  - BINDINGS: ctrl+[ / ctrl+]   ← 既存に2行追加
  - _file_history: FileHistory  ← 履歴本体を保持
  - _navigating: bool           ← 履歴ナビ中フラグ（watch の二重pushを抑止）
  - watch_current_path           ← 旧 path を _file_history.push
  - on_tabbed_content_tab_activated ← mode 変更を update_current
  - action_history_back / action_history_forward
  - _navigate_to(entry)          ← ファイルロード + タブ切替 + カーソル復元
  - _refresh_history_buttons()
  - reset_history()              ← worktree 切替フックから呼ぶ公開 API

         ↓ 委譲

FileHistory (tui_file_history.py) — UI 非依存・純粋ロジック
  - back_stack: deque[HistoryEntry] (maxlen=50)
  - forward_stack: list[HistoryEntry]
  - push / update_current / go_back / go_forward / clear
  - can_go_back / can_go_forward プロパティ

         ↓ UI

FileViewPane (widgets/file_view_pane.py)
  - compose 改修: TabbedContent と history-buttons (◀/▶) を Horizontal で並列
  - set_history_buttons_enabled(back: bool, forward: bool) 公開メソッド
  - Button.Pressed (#history-back / #history-forward) → TuiApp.action_history_*
```

### 主要インターフェース定義

#### `tui_file_history.py` (新規) 🔵

```python
ViewMode = Literal["view", "diff"]
MAX_HISTORY = 50

@dataclass(frozen=True)
class HistoryEntry:
    file_path: Path
    mode: ViewMode
    cursor_line: int  # 0-origin

class FileHistory:
    def __init__(self, max_size: int = MAX_HISTORY) -> None: ...

    def push(self, entry: HistoryEntry) -> None:
        """back 末尾と同一 file_path なら上書き、違えば追加。forward は常にクリア。"""

    def update_current(self, mode: ViewMode, cursor_line: int) -> None:
        """back 末尾を dataclasses.replace で上書き。空なら no-op。"""

    def go_back(self, current: HistoryEntry) -> HistoryEntry | None:
        """back 末尾を pop して返す。current は forward に push。空なら None。"""

    def go_forward(self, current: HistoryEntry) -> HistoryEntry | None:
        """forward 末尾を pop して返す。current は back に push。空なら None。"""

    def clear(self) -> None: ...

    @property
    def can_go_back(self) -> bool: ...

    @property
    def can_go_forward(self) -> bool: ...
```

> **設計メモ**: 「現在のファイル」は `TuiApp.current_path` 側で保持し、`FileHistory.back` には「過去のもののみ」積む方針。`go_back` / `go_forward` は呼び出し側が現在状態を `current` 引数で渡す。これにより `FileHistory` は UI 状態を持たない純粋データ構造として単体テスト可能。

#### `FileViewPane` 公開 API 追加 🔵

```python
def set_history_buttons_enabled(self, *, back: bool, forward: bool) -> None:
    """#history-back / #history-forward の disabled を切り替える。"""
```

#### `TuiApp` 公開 API 追加 🔵

```python
def reset_history(self) -> None:
    """worktree 切替時に呼ばれ、_file_history.clear() + ボタン更新。"""
```

### キーバインド 🟡

```python
Binding("ctrl+left_square_bracket", "history_back", "戻る", show=False),
Binding("ctrl+right_square_bracket", "history_forward", "進む", show=False),
```

`AnnotatedTextArea` フォーカス中に消費される可能性があるため、必要に応じて `priority=True` を付与する（実装時に pilot で検証）。代替キーは追加しない（ユーザ確認なしの追加は YAGNI）。

### tcss 追加箇所 🟡

`#file-view-header` (新規 Horizontal) / `#history-buttons` (新規 Container) と Button 個別スタイル。既存セレクタとの干渉が無いことを確認しながら追加する。

### 信号機サマリ

| 要素 | 確信度 | 根拠 |
|---|---|---|
| `FileHistory` データモデル | 🔵 | PRD §5.2 / 5.3.1 で API・振る舞いが完全に明記済み |
| `TuiApp` 統合フック | 🔵 | 既存 `watch_current_path` / `on_tabbed_content_tab_activated` パターンに沿う |
| `FileViewPane` レイアウト変更 | 🟡 | TabbedContent と並列 Horizontal の挙動は要 pilot 確認（PRD §5.4 注意書き） |
| キーバインド (`ctrl+[` / `ctrl+]`) | 🟡 | `AnnotatedTextArea` での消費有無は実装時検証（PRD R-T1） |
| 削除済みファイル時のフォールバック | 🟡 | PRD §7.4 で「notification or 無操作」の選択肢が残る |

🔴 はなし。実装開始時にユーザ確認が必要な未決事項は無い。

## Task Dependency Graph

```
001-file-history-model ──► 003-tui-app-integration ──► 005-integration-tests
                                  │                           ▲
002-file-view-pane-layout ────────┤                           │
                                  └───► 004-worktree-clear ───┘
                                  └───► 006-help-and-docs
```

| # | タスク | 依存 |
|---|---|---|
| 001 | FileHistory データモデル + 単体テスト | なし |
| 002 | FileViewPane レイアウト改修 + tcss + ボタン公開 API | なし |
| 003 | TuiApp 統合 (履歴フック + キーバインド + ナビゲーション本体) | 001, 002 |
| 004 | worktree 切替時の履歴クリア | 003 |
| 005 | pilot 統合テスト (◀/▶/Ctrl+[/Ctrl+]/復元/disabled/worktree) | 003, 004 |
| 006 | help 画面・README へのキーバインド明記 | 003 |

## Cross-Plan Dependencies

なし。本 Plan は単一機能で完結し、既存 Plan (`auto-search-on-select` / `worktree-switcher` / `vscode-like-diff-view` 等) のインターフェースは変更しない。`tui_worktree_switch.apply_worktree_switch` から `app.reset_history()` を 1 行呼ぶのみ。

## Out of Scope (Phase 2)

- 履歴の永続化
- 履歴一覧表示 UI
- DiffView 側の行ジャンプ復元
- マウスホイール戻る/進む
- 履歴件数の設定可能化
