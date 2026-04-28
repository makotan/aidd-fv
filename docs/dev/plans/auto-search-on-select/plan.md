# Plan: auto-search-on-select

> Source PRD: [`.dcs/20260428035923_auto_search_on_select/prd.md`](../../../../.dcs/20260428035923_auto_search_on_select/prd.md)
> Mode: Lightweight（PRDが既に詳細設計を含むため、要件定義/受入基準ドキュメントの再生成は省略）

## Requirements Summary

aidd-fv（Textual TUI）のview/diffペインでテキスト選択イベントを検出し、選択文字列をキーワードとして
プロジェクト全体に対して「ファイル名検索（.gitignore準拠）」と「内容検索（ripgrep）」を自動実行する。
結果は右ペインの `GitInfoPanel(#git)` を `SearchResultPanel(#search-result)` に差し替えて表示し、
選択解除または無効キーワード時に `GitInfoPanel` へ復帰する。`AIChatPanel(#ai)` の位置・状態は不変。

### MVP スコープ（PRD §3.1, F1〜F10）

- **入力**: `AnnotatedTextArea`（`#view` 配下）の選択イベントのみ（DiffViewはフェーズ2）
- **キーワード制約**: `strip()` 後 2文字以上 / 空白文字（半角/全角/タブ/改行）を含まない
- **デバウンス**: 250ms / 同一キーワード連続skip
- **検索**: `pathspec` で `.gitignore` 解釈 → basename部分一致 / `rg --json` async subprocess
- **上限**: ファイル名 50件 / grep 100件、超過時 `+N more` 表示
- **キャンセル**: Textual `@work(exclusive=True, group="search")` で前タスク自動cancel、100ms以内にUI遷移
- **ジャンプ**: 結果Enterで該当ファイル/行へ `ExplorerTree` + `FileViewPane` を移動

### 非機能要件サマリ

- **性能**: 中規模リポ（〜1万ファイル）でP95 500ms以内、UIフリーズなし
- **保守性**: `services/search_service.py` にUI非依存ロジック集約、`tui_search_state.py` に状態切り出し
- **依存**: 新規 `pathspec` のみ。`ripgrep` はシステム依存（未導入時はUI誘導）

### 除外（フェーズ2以降）

DiffView選択対応 / 結果キャッシュ / ハイライト / case sensitive・whole word・拡張子フィルタ /
検索履歴 / 手動検索コマンド。

## Design Overview

### コンポーネント関係

```
AnnotatedTextArea (#view) ── selection reactive watch ─→ FileViewPane
                                                              │ post_message
                                                              ▼
                                                          TuiApp ─── on TextSelected/SelectionCleared
                                                              │
                                                              ▼
                                                  SearchController (tui_search_state.py)
                                                              │ 250ms debounce + keyword validation
                                                              │ @work(exclusive=True, group="search")
                                                              ▼
                                                  SearchService (services/search_service.py)
                                                              ├── pathspec (.gitignore basename)
                                                              └── ripgrep async subprocess (--json stream)
                                                              │
                                                              ▼
                                              SearchResult ── enter_search_mode/exit_search_mode
                                                              │
                                              #right Vertical 差し替え
                                              GitInfoPanel(#git) ⇄ SearchResultPanel(#search-result)
                                              AIChatPanel(#ai) は不変
```

### 主要インターフェース（信号機付き）

```python
# services/search_service.py
@dataclass(frozen=True)
class SearchQuery:
    keyword: str                      # 🔵 PRD §5.2 strip後
    root: Path                        # 🔵
    max_files: int = 50               # 🔵 PRD F6
    max_matches: int = 100            # 🔵 PRD F6
    context_lines: int = 2            # 🔵 PRD F4

@dataclass(frozen=True)
class FileNameHit:
    path: Path                        # 🔵 root相対

@dataclass(frozen=True)
class GrepHit:
    path: Path                        # 🔵 root相対
    line: int                         # 🔵 1-based
    before: tuple[str, ...]           # 🔵 最大2行
    matched: str                      # 🔵
    after: tuple[str, ...]            # 🔵 最大2行

@dataclass(frozen=True)
class SearchResult:
    query: SearchQuery
    file_name_hits: tuple[FileNameHit, ...]
    grep_hits: tuple[GrepHit, ...]
    file_name_truncated: bool
    grep_truncated: bool
    error: str | None = None          # 🔵 ripgrep未導入等

class SearchService:
    def __init__(self, root: Path) -> None: ...                       # 🔵
    def is_ripgrep_available(self) -> bool: ...                       # 🔵
    async def search(self, query: SearchQuery) -> SearchResult: ...   # 🔵 cancellable

# commands/tui_search_state.py
class SearchController:
    def __init__(self, app: App, service: SearchService) -> None: ... # 🔵
    def on_text_selected(self, keyword: str) -> None: ...             # 🔵
    def on_selection_cleared(self) -> None: ...                       # 🔵
    def enter_search_mode(self, result: SearchResult) -> None: ...    # 🔵 #git→#search-result swap
    def exit_search_mode(self) -> None: ...                           # 🔵 逆swap

# commands/widgets/search_result_panel.py
class SearchResultPanel(Vertical):
    class Jump(Message):                                              # 🔵 path:Path, line:int|None
        def __init__(self, path: Path, line: int | None) -> None: ...
    def update(self, result: SearchResult) -> None: ...               # 🔵

# commands/widgets/annotated_text_area.py（拡張）
class TextSelected(Message):                                          # 🔵 keyword:str
    def __init__(self, keyword: str) -> None: ...
class SelectionCleared(Message):                                      # 🔵
    pass
```

### 右ペイン差し替え方針

1. `enter_search_mode`: `#git` を `remove()` → `SearchResultPanel(id="search-result")` を `mount(before="#ai")`。
   再入時は既存 `#search-result` を `update(result)` のみで mount/remove しない。
2. `exit_search_mode`: `#search-result` を `remove()` → `GitInfoPanel(id="git")` を `mount(before="#ai")`。
3. `toggle_right_pane()`（既存）は両モードで動作する。検索モード時は `SearchResultPanel` ごと表示/非表示。

### 非同期実行と キャンセル

- Textual `@work(exclusive=True, group="search", thread=False)` を `SearchController._run_search` に付与し、
  前タスクを自動キャンセル。
- ripgrep 呼び出しは `asyncio.create_subprocess_exec` で `--json` stream パース。途中キャンセル時は
  `process.kill()`、`pathspec` 評価は `asyncio.to_thread`。

## Task Dependency Graph

```
001 deps-and-rg-availability ─┐
                              ├─→ 003 file-name-search ─┐
002 search-data-models ───────┴─→ 004 ripgrep-grep      ├─→ 005 search-service-api ─┐
                                                                                    │
006 text-selection-events ───────────────────────────────────────────────────────── ┼─→ 007 search-controller ─┐
                                                                                                              │
002 ──→ 008 search-result-panel ──┬─→ 009 right-pane-swap ─┐                                                  │
                                  └─→ 010 jump-navigation ─┤                                                  │
                                                           └─────────────── 011 tui-app-integration ←─────────┘
                                                                                       │
                                                                                       ▼
                                                                                012 docs-help-readme
```

| ID  | Title                       | Deps              | Complexity |
|-----|-----------------------------|-------------------|------------|
| 001 | deps と ripgrep可用性検出   | []                | low        |
| 002 | 検索データモデル定義        | []                | low        |
| 003 | ファイル名検索（.gitignore）| [001, 002]        | medium     |
| 004 | ripgrep grep検索            | [001, 002]        | high       |
| 005 | SearchService 集約API       | [003, 004]        | medium     |
| 006 | View選択イベント発火        | []                | medium     |
| 007 | SearchController            | [005, 006]        | high       |
| 008 | SearchResultPanel widget    | [002]             | medium     |
| 009 | 右ペイン差し替え            | [007, 008]        | medium     |
| 010 | ジャンプ連携                | [008]             | medium     |
| 011 | TuiApp 統合 + E2E           | [007, 009, 010]   | medium     |
| 012 | ヘルプ/READMEドキュメント   | [011]             | low        |

## Cross-Plan Dependencies

- 既存 `vscode-like-file-view` plan 系統で確立した `FileViewPane` / `AnnotatedTextArea` を入力源として再利用。
- 既存 `right-pane-toggle` plan の `_right_visible` / `toggle_right_pane` 制御フローを破壊しない（`SearchResultPanel` 差し替え時に `display` 状態を引き継ぐ）。

## Open Questions / 🔴

- フィーチャフラグ `AIDD_FV_AUTO_SEARCH`（環境変数, default ON）を MVP に含めるか — 含める方針で 011 に統合。
  運用後の障害切り戻し用、フェーズ2安定化後に削除。
- ripgrep 未インストール時の表示文言（OS別インストール手順）— 004 で macOS（brew）/ Linux（apt/dnf）/ Windows（winget/scoop）の3行を記載。
