# Plan: vscode-like-diff-view

> Source PRD: [.dcs/20260426181116_vscode_like_diff_view/prd.md](../../../../.dcs/20260426181116_vscode_like_diff_view/prd.md)
> Mode: Lightweight
> Created: 2026-04-26

## Requirements Summary

aidd-fv (Python製TUI、Typer + Textual) の Diff タブを `Syntax(diff_text, "diff")` の単純テキスト表示から **VS Code 風の視覚的 diff ビュー** に刷新する。

主要要件:
- **Side-by-side / Inline** の両モード (`s` / `i` キー)
- **Scope 切替** unstaged / staged / HEAD (`1` / `2` / `3` キー)
- **Word-level diff** (modified ペアの語単位強調)
- **狭幅 fallback** (利用幅 < 100 col で強制 inline、`mode` reactive は変更しない)
- **三層分離アーキテクチャ**: データ層 (`services/git_info.py` + `services/diff_parser.py`) / レンダ層 (`commands/widgets/diff_renderer.py`) / Widget 層 (`commands/widgets/diff_view.py`)
- 既存 `GitInfoService` Protocol は **デフォルト引数で後方互換**
- 初期値: `mode = "side_by_side"`, `scope = "head"`
- フォールバック表示: 非 git / 空 diff / バイナリ

非機能要件:
- ファイル選択 100ms 維持 (Diff 取得はタブ切替時のみ)
- 1000 行 diff の初回描画 500ms 以内
- モード切替 (`s` / `i`) は hunks キャッシュで 100ms 以内
- セキュリティ: `subprocess.run(shell=False)` 維持、`scope` は固定 `Literal` のみ許容

## Design Overview

### アーキテクチャ三層分離

```
┌─────────────────────────────────────────────────────┐
│  Widget 層: DiffView (Static)                       │
│  - reactive: mode (DiffMode), scope (DiffScope)     │
│  - BINDINGS: s / i / 1 / 2 / 3                      │
│  - on_resize で利用幅再評価 → 狭幅 fallback         │
│  - COMPONENT_CLASSES: diff-view--*                  │
└──────────────────────┬──────────────────────────────┘
                       │ render_*(hunks, width, styles)
                       ▼
┌─────────────────────────────────────────────────────┐
│  レンダ層: DiffRenderer + compute_word_diff (純粋)  │
│  - render_inline(hunks) -> RenderableType           │
│  - render_side_by_side(hunks, width) -> Renderable  │
│  - compute_word_diff(old, new) -> tuple[Spans, Spans] (word-level) │
└──────────────────────┬──────────────────────────────┘
                       │ DiffHunk / DiffPair / DiffLine
                       ▼
┌─────────────────────────────────────────────────────┐
│  データ層: services/                                │
│  - git_info.get_diff(cwd, path, *, scope) -> str    │
│  - diff_parser.parse_diff_to_pairs(diff_text) -> list[DiffHunk] │
└─────────────────────────────────────────────────────┘
```

### 主要インターフェース

```python
# services/git_info.py (拡張)
DiffScope = Literal["unstaged", "staged", "head"]

class GitInfoService(Protocol):
    def get_diff(
        self, cwd: Path, path: Path, *, scope: DiffScope = "unstaged"
    ) -> str: ...

# services/diff_parser.py (新規)
LineKind = Literal["context", "added", "removed", "modified_old", "modified_new"]

@dataclass(frozen=True)
class DiffLine:
    kind: LineKind
    text: str
    old_lineno: int | None
    new_lineno: int | None

@dataclass(frozen=True)
class DiffPair:
    left: DiffLine | None
    right: DiffLine | None

@dataclass(frozen=True)
class DiffHunk:
    header: str
    old_start: int
    new_start: int
    pairs: list[DiffPair]

def parse_diff_to_pairs(diff_text: str) -> list[DiffHunk]: ...

# commands/widgets/diff_renderer.py (新規)
@dataclass(frozen=True)
class WordSpan:
    start: int
    end: int
    kind: Literal["equal", "added", "removed"]

WORD_DIFF_MAX_LEN: int = 500

def compute_word_diff(
    old: str, new: str
) -> tuple[list[WordSpan], list[WordSpan]]: ...

@dataclass(frozen=True)
class DiffStyles:
    added_bg: Style; removed_bg: Style
    word_added: Style; word_removed: Style
    gutter: Style; lineno: Style; header: Style

class DiffRenderer:
    def __init__(self, styles: DiffStyles) -> None: ...
    def render_inline(self, hunks: list[DiffHunk]) -> RenderableType: ...
    def render_side_by_side(
        self, hunks: list[DiffHunk], width: int
    ) -> RenderableType: ...

# commands/widgets/diff_view.py (新規)
DiffMode = Literal["side_by_side", "inline"]

class DiffView(Static):
    NARROW_THRESHOLD: int = 100
    mode: reactive[DiffMode] = reactive("side_by_side")
    scope: reactive[DiffScope] = reactive("head")

    def show_diff(self, path: Path) -> None: ...
    def refresh_diff(self) -> None: ...
```

### 確定事項 (PRD・Plan 議論より)

| 項目 | 決定 | 根拠 |
|------|------|------|
| Word-diff 粒度 | **Word-level** (`re.split(r'(\W+\|\s+)', s)` ベースで語トークン化) | PRD §FR-05「語トークン差分」忠実 / ユーザー確認 |
| `removed` 行の右側セル背景 | 透明 (素地) | PRD §5.4 ASCII art は padding のみ |
| 新規/削除ファイルヘッダ | 通常 hunk と同様に処理。`old_lineno=None` で added 行のみ並ぶ | PRD 言及なし、最も単純 |
| ヘッダ path 表記 | `cwd` 基準で `relative_to`、外側なら絶対 | UI 簡潔化 |
| DiffView の focus | `can_focus = True` + TabActivated で `focus()` | BINDINGS が効くため必須 |

## Task Dependency Graph

```
001 (get_diff scope) ─────────────┐
                                  ├──> 006 (DiffView 骨格) ─┬─> 007 (BINDINGS)
002 (parse_diff_to_pairs) ────────┤                         ├─> 008 (narrow fallback + header)
                                  │                         └─> 009 (component CSS)
003 (compute_word_diff) ──> 004 (render_inline) ──> 005 (render_side_by_side)
                                                          │
                              006 ──> 010 (FileViewPane swap)
                                                          │
   001..010 ──────────────────────────────────────────> 011 (E2E + regression)
```

実装順:
- **Phase 1 基盤** (並行可): 001 → 002
- **Phase 2 レンダ純粋関数** (順序必須): 003 → 004 → 005
- **Phase 3 Widget** (006 完了後 007/008/009 並行可): 006 → {007, 008, 009}
- **Phase 4 統合**: 010 → 011

## Cross-Plan Dependencies

なし。既存 `GitInfoService` Protocol を後方互換で拡張するのみで、他 Plan と共有するインターフェース変更はない。

## 🔴 要確認項目 (実装中のフォールバック判断)

| # | 項目 | 暫定判断 |
|---|------|---------|
| 1 | rename / new file / deleted file の hunk header 扱い | header をそのまま保持し通常 hunk として処理 |
| 2 | `\ No newline at end of file` 行の扱い | 無視 (MVP) |
| 3 | バイナリ判定の文字列マッチ | `"Binary files "` プレフィックスで判定 |
| 4 | DiffView の初期描画タイミング | `show_diff(path)` が呼ばれるまで何も表示しない |

これらは実装中に問題が顕在化したら個別に確認する。
