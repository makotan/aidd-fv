# Plan: split-tui-app

> Mode: Lightweight（既存コードの責務分離リファクタ。新規機能追加なし）
> Generated: 2026-04-26

## Requirements Summary

`src/agent_tsumiki/commands/tui_app.py` (現在 545 行) を責務単位に分割し、各ファイルを概ね 200 行以下に収めて可読性・保守性を向上させる。**外部から参照されているシンボル (`TuiApp`, `_ExplorerTree`) は import パスを維持し、既存テストの破壊を最小化する**。

### スコープ

- **In**: 純粋なファイル分割・モジュール再構成。Pythonコード上の振る舞い変更は行わない（テスト挙動同一）。
- **In**: 移動先モジュールでモンキーパッチされる関数 (`get_status_map`, `compute_dirty_dirs`) の参照先変更に伴う **テスト側 monkeypatch ターゲットの更新**。
- **Out**: 機能追加 / リファクタを超える論理変更 / `TuiApp` のメソッドをミックスインに切り出すような大規模変更。
- **Out**: `tui_app.tcss` など TUI スタイル / `widgets/*.py` 内の既存実装変更。

### 成功基準

1. `uv run pytest` 全件 PASS（既存テストファイル一覧 27 本と同数）。
2. `uv run ruff check .` / `uv run ruff format --check .` PASS。
3. `tui_app.py` の行数が 250 行以下。新規各ファイルも 250 行以下。
4. `from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree` が引き続き成功する（再エクスポート経由）。
5. `agent-tsumiki tui` CLI が `--help` を含めて正常起動する（スモーク）。

## Design Overview

### 現状の責務マップ (tui_app.py 545 行)

| 行範囲 | 責務 | 移動先 |
|--------|------|--------|
| 62 | `_FILE_EXCERPT_MAX_LINES` 定数 | tui_ai_context.py |
| 64-76 | git status 色 class マッピング | widgets/explorer_tree.py |
| 79-110 | `_DefaultFileIO` / `_DefaultGitInfo` (Protocol 互換 wrapper) | tui_default_services.py |
| 113-188 | `_ExplorerTree` (DirectoryTree サブクラス + git 色分け) | widgets/explorer_tree.py |
| 191-545 | `TuiApp` 本体 | tui_app.py（残置・スリム化） |
| 一部 (519-545) | `_build_file_context` / `_build_diff_context` 純粋ヘルパ | tui_ai_context.py（自由関数化） |

### 分割後モジュール構成

```
src/agent_tsumiki/commands/
├── tui_app.py                    [MOD] TuiApp + 互換再エクスポート (~250行 想定)
├── tui_default_services.py       [NEW] _DefaultFileIO / _DefaultGitInfo (~40行)
├── tui_ai_context.py             [NEW] build_file_context / build_diff_context (~50行)
├── widgets/
│   └── explorer_tree.py          [NEW] _ExplorerTree + git status 定数 (~90行)
└── ... (既存 widgets/* 触らず)
```

### インターフェース契約

#### widgets/explorer_tree.py (NEW)

```python
# 信号機: 既存実装の単純移動のため全 🔵

# git status code → CSS component class 名のマッピング
_GIT_STATUS_CLASS: dict[StatusCode, str]      # 🔵 既存定数の移動
_GIT_DIR_DIRTY_CLASS: str                     # 🔵 既存定数の移動

class _ExplorerTree(DirectoryTree):           # 🔵 既存クラスの単純移動
    """DirectoryTree のサブクラス（dotfile フィルタ + git 色分け）."""
    COMPONENT_CLASSES: ClassVar[set[str]]
    def __init__(self, path: str, *, show_hidden: bool, id: str | None = None) -> None: ...
    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]: ...
    def refresh_git_status(self) -> None: ...                              # 🔵
    def render_label(self, node, base_style, style) -> Text: ...           # 🔵
```

> 🟡 **重要な間接的影響**: `refresh_git_status` 内で `get_status_map` / `compute_dirty_dirs` を呼ぶ。
> 既存テスト `tests/test_tui_app_tree_git_state.py` は
> `monkeypatch.setattr(tui_app_module, "get_status_map", ...)` で patch している。
> 移動後は patch 対象も `commands.widgets.explorer_tree` モジュールに変える必要あり。
> （これは「source of truth = `services.git_info`」を patch する形に直す方が本質的で望ましいが、
> 影響範囲を最小化するため module 単位 monkeypatch を維持する）。

#### tui_default_services.py (NEW)

```python
# 信号機: 全 🔵（既存 inner クラスの単純移動）

class _DefaultFileIO:                          # 🔵 既存クラスの単純移動
    """services.file_io のモジュール関数を FileIOService Protocol 互換に包む薄ラッパ."""
    def read_text(self, path: Path) -> FileContent: ...
    def write_text(self, path: Path, content: str, newline: str) -> None: ...
    def launch_editor(self, path: Path) -> int: ...

class _DefaultGitInfo:                         # 🔵 既存クラスの単純移動
    """services.git_info のモジュール関数を GitInfoService Protocol 互換に包む薄ラッパ."""
    def is_git_repo(self, cwd: Path) -> bool: ...
    def get_branch(self, cwd: Path) -> str: ...
    def get_status_short(self, cwd: Path) -> str: ...
    def get_diff(self, cwd: Path, path: Path) -> str: ...
    def get_status(self, cwd: Path) -> GitStatus: ...
```

#### tui_ai_context.py (NEW)

```python
# 信号機: 元はメソッドだが、self への依存は (current_path, fio, git, root_path, diff_max)
# のみで純粋関数化が容易。

FILE_EXCERPT_MAX_LINES: int = 200              # 🔵 _FILE_EXCERPT_MAX_LINES から rename (公開化)

def build_file_context(
    current_path: Path | None,
    fio: FileIOService,
) -> FileContext | None:                       # 🔵 既存 _build_file_context の関数化
    """current_path のファイルから FileContext を構築。サイズ/バイナリエラー時は None."""

def build_diff_context(
    current_path: Path | None,
    root_path: Path,
    git: GitInfoService,
    diff_max_lines: int,
) -> str | None:                               # 🔵 既存 _build_diff_context の関数化
    """git diff を取得し diff_max_lines 行で切り詰める。例外時は None、空 diff は ""."""
```

> 🟡 **公開化判断**: `_FILE_EXCERPT_MAX_LINES` を `FILE_EXCERPT_MAX_LINES` に rename しモジュール公開定数とする。
> ファイル外で使われる関数の引数では暗黙のリミットとなり、テストで上書きしたい場合に便利。

#### tui_app.py (MOD, 残置)

```python
# 互換 re-export（外部 import を壊さないため）
from agent_tsumiki.commands.widgets.explorer_tree import _ExplorerTree as _ExplorerTree

# TuiApp 本体は維持。以下の変更のみ行う:
#  - _DefaultFileIO / _DefaultGitInfo の定義削除 → import に置換
#  - _ExplorerTree の定義削除 → import に置換 (上記 re-export と兼用)
#  - _build_file_context / _build_diff_context のメソッド本体 → 自由関数 build_*() への委譲に変更
#  - 不要になった top-level import (StatusCode, get_status_map, compute_dirty_dirs,
#    BinaryFileError, FileTooLargeError) は適宜削除
```

#### 互換性ポリシー

外部から見える import パスの維持:

| シンボル | 元 | 移動後の真正パス | tui_app.py での扱い |
|----------|----|----|---------------------|
| `TuiApp` | tui_app | tui_app | そのまま |
| `_ExplorerTree` | tui_app | widgets/explorer_tree | **再エクスポート** (`from ... import _ExplorerTree`) |
| `save_config` | tui_app（import経由） | services.config（変更なし） | tui_app top-level に保持（既存 monkeypatch 互換） |
| `get_status_map`, `compute_dirty_dirs` | tui_app（import経由） | services.git_info（変更なし） | **tui_app では import しない**。利用者は `widgets.explorer_tree` 側を patch |

### テストへの影響

| テストファイル | 影響 | 対応 |
|----------------|------|------|
| `test_tui_app_tree_git_state.py` | `monkeypatch.setattr(tui_app_module, "get_status_map", ...)` 等が効かなくなる | patch 対象を `agent_tsumiki.commands.widgets.explorer_tree` モジュールに変更 |
| 上記以外の `test_tui_app_*` | `_ExplorerTree` を `tui_app` から import している → 再エクスポートで吸収可能 | **変更不要** |
| `test_tui_app_pane_size.py` | `patch("agent_tsumiki.commands.tui_app.save_config")` | `save_config` は tui_app に top-level import を残すので **変更不要** |

## Task Dependency Graph

```
001-extract-default-services
   └──> 004-slim-tui-app
002-extract-explorer-tree
   └──> 004-slim-tui-app
003-extract-ai-context
   └──> 004-slim-tui-app
004-slim-tui-app
   └──> 005-final-verify
```

| ID | タスク | 複雑度 | 依存 |
|----|--------|--------|------|
| 001 | extract-default-services | low | — |
| 002 | extract-explorer-tree | medium | — |
| 003 | extract-ai-context | low | — |
| 004 | slim-tui-app | medium | 001, 002, 003 |
| 005 | final-verify | low | 004 |

001〜003 は独立しており並行可能。004 で `tui_app.py` から定義を削除して import に切替。005 で全テスト + lint + format + CLI スモークを通す。

## Cross-Plan Dependencies

- 直接の他 Plan 依存なし。`ai-tui-explorer` / `pane-size-config` / `tree-git-status-color` の各実装が完了していることを前提にした純粋リファクタ。

## 信号機サマリー

- 🔵 大半: 既存コードの責務単位での単純移動。
- 🟡 2 件:
  - `_FILE_EXCERPT_MAX_LINES` の公開化（rename → `FILE_EXCERPT_MAX_LINES`）。妥当だが他で使われていないため判断は控えめ。
  - `test_tui_app_tree_git_state.py` の monkeypatch ターゲット更新（patch を `services.git_info` に再ターゲットせず、`widgets.explorer_tree` の module-level import を patch する形を維持）。本質的には source-of-truth を patch する方が綺麗だが、変更幅最小を優先。
- 🔴 なし。
