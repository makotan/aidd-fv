"""TuiApp の compose() 本体を切り出した自由関数モジュール.

split-tui-app plan の成功基準 #3 (tui_app.py <=250 行) を満たすため、
レイアウト構築のみを純粋な自由関数として分離する。
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header

from agent_tsumiki.commands.widgets.ai_chat_panel import AIChatPanel
from agent_tsumiki.commands.widgets.explorer_tree import _ExplorerTree
from agent_tsumiki.commands.widgets.file_view_pane import FileViewPane
from agent_tsumiki.commands.widgets.git_info_panel import GitInfoPanel
from agent_tsumiki.commands.widgets.splitter import Splitter
from agent_tsumiki.services.ai_agent import AIAgent
from agent_tsumiki.services.config import MIN_RIGHT_WIDTH, MIN_TREE_WIDTH
from agent_tsumiki.services.file_io import FileIOService
from agent_tsumiki.services.git_info import GitInfoService


def build_main_layout(
    *,
    root_path: Path,
    show_hidden: bool,
    fio: FileIOService,
    git: GitInfoService,
    agent: AIAgent | None,
    max_tree_w_fn: Callable[[], int],
    max_right_w_fn: Callable[[], int],
) -> ComposeResult:
    """🔵 TuiApp.compose() の本体。3 ペインレイアウトを yield する自由関数。"""
    yield Header()
    with Horizontal():
        yield _ExplorerTree(str(root_path), show_hidden=show_hidden, id="tree")
        yield Splitter(
            target_id="tree",
            min_width=MIN_TREE_WIDTH,
            max_width_fn=max_tree_w_fn,
            sign=+1,
            id="splitter-left",
        )
        yield FileViewPane(fio=fio, git=git, cwd=root_path, id="view")
        yield Splitter(
            target_id="right",
            min_width=MIN_RIGHT_WIDTH,
            max_width_fn=max_right_w_fn,
            sign=-1,
            id="splitter-right",
        )
        with Vertical(id="right"):
            yield GitInfoPanel(git=git, cwd=root_path, id="git")
            yield AIChatPanel(agent=agent, id="ai")
    yield Footer()


def notify_error(app: App, msg: str) -> None:
    """🟡 AIChatPanel があればログ、無ければ bell でフォールバック。"""
    panels = app.query(AIChatPanel)
    if not panels:
        app.bell()
        return
    chat = panels.first()
    for attr in ("_append_error", "append_error"):
        method = getattr(chat, attr, None)
        if callable(method):
            method(msg)
            return
    app.bell()
