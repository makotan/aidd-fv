---
id: "009"
title: "Diff タブ + GitInfoPanel"
status: done
priority: 2
dependencies: ["002", "008"]
estimated_complexity: medium
---

# Task: Diff タブ + GitInfoPanel

## Goal

`FileViewPane` の Diff タブで `git diff -- <path>` の結果を `Syntax(language="diff")` で表示し、右上の `GitInfoPanel` でブランチと `git status -s` を表示する。`Ctrl+G` と「ファイル保存後」に GitInfoPanel が更新される。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/git_info_panel.py
from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import Static

from agent_tsumiki.services.git_info import (
    GitInfoService,
    GitStatus,
    NotAGitRepoError,
)


class GitInfoPanel(Static):                                  # 🔵 FR-005
    """Display git branch + status -s on the top-right pane."""

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._git = git
        self._cwd = cwd

    def on_mount(self) -> None:                              # 🔵
        self.refresh_status()

    def refresh_status(self) -> None:                        # 🔵 FR-104 / FR-113 / FR-201
        try:
            status: GitStatus = self._git.get_status(self._cwd)
        except NotAGitRepoError:
            self.update(Text("(not a git repo)", style="dim"))
            return
        body = self._format(status)
        self.update(body)

    @staticmethod
    def _format(status: GitStatus) -> Text:                  # 🔵
        # branch + status_short を縦に整形
        ...
```

```python
# file_view_pane.py 差分（Diff タブ）
from rich.syntax import Syntax

from agent_tsumiki.services.git_info import GitInfoService, NotAGitRepoError


class FileViewPane(Widget):
    def __init__(
        self,
        *,
        fio: FileIOService,
        git: GitInfoService,           # 🔵 追加
        cwd: Path,                     # 🔵 追加（git の cwd ルート）
        id: str | None = None,
    ) -> None:
        ...
        self._git = git
        self._cwd = cwd

    def show_diff(self, path: Path) -> None:                 # 🔵 FR-107 / FR-201
        diff_static = self.query_one("#diff-static", Static)
        try:
            if not self._git.is_git_repo(self._cwd):
                diff_static.update(Text("Not a git repository", style="dim"))
                return
            diff_text = self._git.get_diff(self._cwd, path)
        except NotAGitRepoError:
            diff_static.update(Text("Not a git repository", style="dim"))
            return
        if not diff_text:
            diff_static.update(Text("No changes", style="dim"))
            return
        diff_static.update(Syntax(diff_text, "diff", theme="monokai", word_wrap=True))

    def on_tabbed_content_tab_activated(self, event) -> None:  # 🟡 遅延ロード
        if event.tab.id == "diff-tab" and self._current_path:
            self.show_diff(self._current_path)
```

```python
# tui_app.py 差分
from agent_tsumiki.commands.widgets.git_info_panel import GitInfoPanel
from agent_tsumiki.services import git_info as _git_info


class _DefaultGitInfo:                                        # 🟡
    def is_git_repo(self, cwd): return _git_info.is_git_repo(cwd)
    def get_branch(self, cwd): return _git_info.get_branch(cwd)
    def get_status_short(self, cwd): return _git_info.get_status_short(cwd)
    def get_diff(self, cwd, path): return _git_info.get_diff(cwd, path)
    def get_status(self, cwd): return _git_info.get_status(cwd)


class TuiApp(App[None]):
    def compose(self) -> ComposeResult:
        ...
        yield FileViewPane(fio=self._fio, git=self._git, cwd=self.root_path, id="view")
        with Vertical(id="right"):
            yield GitInfoPanel(git=self._git, cwd=self.root_path, id="git")
            ...

    def action_refresh_git(self) -> None:                    # 🔵 FR-104
        self.query_one(GitInfoPanel).refresh_status()

    def on_file_view_pane_saved(self) -> None:               # 🔵 FR-113
        self.query_one(GitInfoPanel).refresh_status()
```

## Test Strategy

- [ ] git fixture（`tmp_path` で `git init` + commit 済）でブランチ名と空 status が表示される
- [ ] 変更ファイルがある状態で `git status -s` の出力（`" M file.txt"` 形式）が含まれる
- [ ] 非 git ディレクトリで `(not a git repo)` が表示
- [ ] Diff タブを起動直後に開くと表示が空 / プレースホルダ（current_path 未設定なので問題ない）
- [ ] ファイル選択 + Diff タブ切替で `+`/`-` 行を含む Syntax が表示される
- [ ] 未変更ファイルで Diff タブが `No changes` 表示
- [ ] 非 git ディレクトリで Diff タブが `Not a git repository` 表示
- [ ] `pilot.press("ctrl+g")` で `git.get_status` が再呼出される（spy）
- [ ] 保存成功後 `Saved` メッセージ → `GitInfoPanel.refresh_status` が呼ばれる（spy）
- [ ] 大規模 status 出力でも UI が固まらない（`@work(thread=True)` 化を選んだ場合の挙動、🟡）

## Implementation Notes

- `Syntax` を `Static.update` に直接渡せる（Rich Renderable 互換）。長い diff は `word_wrap=True` で折返し。
- `on_tabbed_content_tab_activated` は Textual のタブ切替イベント。Diff の遅延ロードに使う（NFR-001 ファイル選択 100ms を保つため、選択直後には diff を取らない）。
- 大規模リポでの `git status -s` 遅延が懸念される場合、`refresh_status` を `@work(thread=True, exclusive=True)` 化することを検討（🟡）。MVP は同期呼出で良い。
- `GitInfoPanel._format` の出力は Rich `Text` を使い、ブランチ行は太字、status 行は `\n` 区切りで整形する程度で十分。
- `_DefaultGitInfo` のような薄ラッパは `tui_app.py` 内で defining することで、テストでは別の Protocol 互換オブジェクトを `__init__` に注入できるようにしておく（DI ポイント）。

## Files

- 新規: `src/agent_tsumiki/commands/widgets/git_info_panel.py`
- 新規: `tests/test_git_info_panel.py`
- 変更: `src/agent_tsumiki/commands/widgets/file_view_pane.py`（Diff タブ実装）
- 変更: `src/agent_tsumiki/commands/tui_app.py`（GitInfoPanel 配置 + action_refresh_git + Saved ハンドラ）
- 変更: `tests/test_file_view_pane.py`（Diff タブのテスト追記、新規ファイル分割でも可）

## 関連要件

- FR-005, FR-104, FR-107, FR-113, FR-201
- AC-007, AC-012, AC-016, AC-024
