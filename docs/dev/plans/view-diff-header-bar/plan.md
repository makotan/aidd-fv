# Plan: view-diff-header-bar

## Requirements Summary

中央ペイン (`FileViewPane`) のレイアウトを **2 段構成** に再設計する。

**問題**:

- Plan: `view-diff-full-width` で TabbedContent を `width: 100%` にし、履歴ボタンを `layers: base nav` の overlay で右上に重ねた → タブヘッダ行が overlay に覆われ View/Diff タブの視認性が退行。
- Plan: `view-diff-tab-restore` で overlay を撤去し Horizontal 兄弟構成 (TabbedContent `width: 1fr` + `#history-buttons` `width: auto`) に戻した → タブは復活したが TextArea / DiffView の幅が履歴ボタン分 (~8 セル) 縮む退行が残った。
- 両立を試みると Textual の layers/dock 挙動への依存度が高く、回帰リスクも大きい。

**採用方針**: ヘッダー行分離。`#view` ペイン内を 2 段に分け、上段にファイル名と履歴ボタンを置き、下段に TabbedContent (View/Diff タブ + ContentSwitcher) をフル幅で配置する。これにより衝突は物理的に発生しない。

```
┌──────────────── #view ────────────────┐
│ src/foo/bar.py              [◀][▶]    │ ← #file-view-titlebar (height: 1)
│ View | Diff                            │
│ ContentSwitcher (TextArea / DiffView)  │ ← #tabs (height: 1fr, width: 100%)
│       width = 100%                     │
└────────────────────────────────────────┘
```

スコープ:

- やる:
  - `FileViewPane.compose()` を 2 段構成に再構築（titlebar 行 / tabs 行）。
  - `tui_app.tcss` の `#file-view-header` 系ルールを撤廃し、`#file-view-titlebar` / `#file-view-path` / `#tabs` 用ルールを追加。
  - cwd 相対パス表示 + 左側省略 (`...path/to/file.py` 形式) のロジックを純粋関数として導入。
  - `load_file` / `clear` / `set_cwd` から共通 helper `_update_titlebar_path()` を呼び出して titlebar を更新。
  - `on_resize` で利用可能幅変化時にも省略再計算。
  - 既存テスト (layout / history-buttons / tabs-visible) を新レイアウトに合わせて更新。
  - `docs/dev/context.md` の TUI レイアウト節を新方式に書き換え。
- やらない:
  - 履歴ボタンのキーバインド・公開 API・Button id の変更。
  - TabbedContent の中身 (TextArea / DiffView) のレンダリング変更。
  - 新たな AppHeader / Footer / ペイン制御フローへの干渉。
  - tab 切替・dirty フラグ・保存サイクル等の振る舞い変更。

## Design Overview

### 1. widget ツリーの変化

**Before** (現状: `view-diff-tab-restore` 適用済み):

```
FileViewPane
└─ Horizontal#file-view-header                      # height: 1fr, layout: horizontal
   ├─ TabbedContent#tabs            (width: 1fr)
   └─ Container#history-buttons     (width: auto)
      ├─ Button#history-back
      └─ Button#history-forward
```

**After** (本 Plan):

```
FileViewPane                                         # default vertical layout
├─ Horizontal#file-view-titlebar                     # height: 1
│  ├─ Static#file-view-path       (width: 1fr)       # cwd 相対パス、左省略
│  └─ Container#history-buttons   (width: auto)      # 親が変わる
│     ├─ Button#history-back
│     └─ Button#history-forward
└─ TabbedContent#tabs                                # height: 1fr, width: 100%
   ├─ TabPane "View"#view-tab
   │  └─ AnnotatedTextArea#text-area
   └─ TabPane "Diff"#diff-tab
      └─ VerticalScroll#diff-scroll
         └─ DiffView#diff-view
```

### 2. インターフェース契約 (信号機付き)

```python
# 既存 — 公開 API は完全維持
class FileViewPane(Widget):
    def load_file(self, path: Path) -> None: ...           # 🔵 内部で _update_titlebar_path() を追記
    def clear(self) -> None: ...                            # 🔵 内部で _update_titlebar_path() を追記
    def set_cwd(self, new_path: Path) -> None: ...          # 🔵 内部で _update_titlebar_path() を追記
    def set_history_buttons_enabled(*, back: bool, forward: bool) -> None: ...  # 完全無変更
    def reload(self) -> None: ...                           # 無変更 (load_file 経由で更新)
    def save(self) -> None: ...                             # 無変更
    def show_diff(self, path: Path) -> None: ...            # 無変更

    # 新規 — private helper
    def _update_titlebar_path(self) -> None: ...            # 🔵 self._current_path / self._cwd / 利用可能幅から計算
    def on_resize(self, event: Resize) -> None: ...         # 🔵 titlebar 幅変化時に再計算

# 新規 — module-level pure functions
def truncate_path_left(text: str, max_width: int, ellipsis: str = "...") -> str: ...   # 🔵
def _format_relative_path(current: Path | None, cwd: Path) -> str: ...                  # 🔵
```

設計判断と確信度:

| 判断 | 信号機 | 理由 |
|------|------|------|
| `#file-view-header` を `#file-view-titlebar` に **改称** | 🟡 | 役割が「タブの兄弟ヘッダー」→「タイトル行」に変わる。CSS / テストが両方とも書換必須なので併せて改称した方が綺麗。互換性ノートを CSS / context.md に残す |
| ファイル名 widget は **Static** を採用 | 🔵 | 単純テキスト表示 + `.update(text)` で書換可能。HelpScreen 等で同パターン |
| `#history-buttons` の **id とボタン id を維持し、親のみ titlebar に移動** | 🔵 | 公開 id 維持要求あり。既存の min-width / margin / border CSS が再利用できる |
| `_update_titlebar_path()` を **private helper として 1 箇所に集約** | 🔵 | load_file / clear / set_cwd の 3 箇所から呼ぶので DRY。query_one の defensive try/except も 1 箇所で済む |
| 左省略を **pure function** `truncate_path_left(text, max_width)` で切り出す | 🔵 | unit test しやすい。Textual Static には左省略 overflow が無く自前実装が必要 |
| 省略の発火を **`on_resize` で再計算** | 🟡 | titlebar の利用可能幅が変わるたびに再描画必要。`_update_titlebar_path` は idempotent なので過剰呼出は副作用なし |
| cwd 外パスは **絶対パスフォールバック** | 🔴 | `Path.relative_to()` の `ValueError` を try/except で受け、絶対パスのまま左省略する。worktree 切替時の挙動を揃える |

### 3. CSS 変更案 (`tui_app.tcss`)

| セレクタ | Before | After |
|------|------|------|
| `#file-view-header` | `height: 1fr; width: 100%; layout: horizontal` | **削除** |
| `#file-view-header > TabbedContent` | `width: 1fr; height: 100%` | **削除** |
| `#file-view-titlebar` | (なし) | `height: 1; width: 100%; layout: horizontal` |
| `#file-view-path` | (なし) | `width: 1fr; height: 1; padding: 0 1; color: $text` |
| `#tabs` | (`#file-view-header > TabbedContent` で間接定義) | `width: 100%; height: 1fr` |
| `#history-buttons` | `width: auto; height: 100%; layout: horizontal; padding: 0 1; background: transparent` | `width: auto; height: 1; layout: horizontal; padding: 0 1; background: transparent` |
| `#history-buttons > Button` | `min-width: 3; width: 3; height: 1; margin: 0 0 0 1; border: none` | **無変更** |

互換性ノート: CSS 上部に「`#file-view-header` セレクタは Plan: view-diff-header-bar で削除。`view-diff-tab-restore` / `view-diff-full-width` の構成は本 Plan で完全置換」とコメントを残す。

### 4. 高さ収支

- `#view` (border 1 セル × 上下) の content 部分:
  - `#file-view-titlebar` (1 行) +
  - `#tabs` (`height: 1fr`) で残り全部
- TextArea / DiffView は TabPane 内 `height: 1fr` で TabbedContent 高さに追従（既存挙動）。
- 実害は **TextArea の表示行が 1 行減る** のみ。許容範囲。
- Splitter / pane height 計算（`tui_app.py` 側）には影響なし。

### 5. 信号機サマリ

- 🔵 既存パターン準拠: widget ツリー再構築、Static 採用、private helper、CSS 書換、id 維持、Y 軸非重複
- 🟡 妥当な推測: 利用可能幅計算 (`#file-view-path.region.width - 2`)、`on_resize` の発火頻度、`#file-view-header` → `#file-view-titlebar` の改称
- 🔴 AI 補完: cwd 外パスのフォールバック (worktree 切替時に挙動を実機で確認)

## Task Dependency Graph

```
001 (Red: pure fn + layout invariants)
  ├──> 002 (compose ツリー再構築 + helper 配線) ──┐
  │                                              │
  └──> 003 (CSS 書換: #file-view-titlebar)        ├──> 005 (Doc 更新 + 既存テスト書換)
                                                  │
       004 (左省略実装 + on_resize 配線) ──────────┘
```

- `002` と `003` は同 dev-impl サイクルで完結させる（片方だけだとレイアウトが破綻する。Plan: `view-diff-tab-restore` の Task 002+003 と同じ運用）。
- `004` は省略の動的更新で別タスク。実機リサイズで確認が必要なため独立させる。
- `005` は最後にドキュメントとテスト書換をまとめて行う。

## Cross-Plan Dependencies

| Plan | 関係 |
|------|------|
| `view-diff-history-nav` | 履歴ボタンの公開 API (`#history-back/forward` id, `set_history_buttons_enabled`) を **完全維持** 🔵 |
| `view-diff-full-width` | 「TabbedContent をフル幅」のポリシーを **本来の strict 形で復活** 🔵。`#file-view-header > TabbedContent { width: 1fr }` の妥協ルールは削除 |
| `view-diff-tab-restore` | overlay 撤去のための Horizontal 兄弟構成は **本 Plan で 2 段構成に再置換**。`tests/test_file_view_pane_layout.py:28` の `_USE_TITLEBAR_ROW = True` 分岐が今回の正解として活性化 🔵 |
| `view-diff-nav-position` | 「View/Diff タブ行と同じ行・右端に履歴ボタン」設計は本 Plan で「titlebar 行の右端」に切替 🔵 |

`docs/dev/context.md` の TUI レイアウト節 (134-141 行) の「View/Diff タブ行の右端に同じ行で配置」「`layers: base nav` の nav レイヤー」記述は **必ず更新**。

## Files

- 変更:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` (compose 再構築、helper 追加、pure 関数追加)
  - `src/aidd_fv/commands/tui_app.tcss` (`#file-view-header` 撤廃、`#file-view-titlebar` 系追加)
  - `tests/test_file_view_pane_layout.py` (`_USE_TITLEBAR_ROW = True` 分岐を採用、`#file-view-header` → `#file-view-titlebar`)
  - `tests/test_file_view_pane_history_buttons.py` (`test_tabbed_content_uses_full_view_pane_width` を strict 化)
  - `tests/test_file_view_pane_tabs_visible.py` (X 軸非重複 → Y 軸非重複に書換)
  - `docs/dev/context.md` (TUI レイアウト節 134-141 行の更新)
- 新規:
  - `tests/test_truncate_path_left.py` (純粋関数の単体テスト)
  - `tests/test_file_view_pane_titlebar.py` (新レイアウトの可視性 / 配置 invariant、ファイル名表示の更新挙動)
