"""TASK-006: AnnotatedTextArea selection event tests.

🔵 PRD F1: View での選択を検知し ``TextSelected`` / ``SelectionCleared``
メッセージとして post する。SearchController (007) はこれを受けて検索を
発火する。本タスクは raw 発火のみを検証する。

カバレッジ:
- 非空 selection で TextSelected が post され keyword が一致する
- 空 selection (start == end) で SelectionCleared が post される
- keyword は raw（前後空白を strip しない）
- 複数行に渡る選択でも raw のまま keyword に入る (改行を含む)
"""

from __future__ import annotations

from typing import Any

import pytest
from textual.app import App, ComposeResult
from textual.widgets.text_area import Selection

from aidd_fv.commands.widgets.annotated_text_area import (
    AnnotatedTextArea,
    SelectionCleared,
    TextSelected,
)

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


class _Harness(App[None]):
    """🔵 単一の AnnotatedTextArea を mount するだけのテスト用 App."""

    def __init__(self, initial_text: str) -> None:
        super().__init__()
        self._initial_text = initial_text

    def compose(self) -> ComposeResult:
        yield AnnotatedTextArea(self._initial_text, id="ata")


def _install_capture(
    ata: AnnotatedTextArea,
    received: list[Any],
) -> None:
    """🔵 ata.post_message を spy で wrap し、対象メッセージを received に記録."""
    original = ata.post_message

    def capture(msg: Any) -> bool:  # type: ignore[no-untyped-def]
        if isinstance(msg, (TextSelected, SelectionCleared)):
            received.append(msg)
        return original(msg)

    ata.post_message = capture  # type: ignore[assignment]


@pytest.mark.asyncio
async def test_text_selected_posted_on_non_empty_selection() -> None:
    """🔵 非空 selection で TextSelected が post され keyword が一致する."""
    text = "alpha beta gamma\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        received: list[Any] = []
        _install_capture(ata, received)

        # "alpha" を選択 (col 0..5)
        ata.selection = Selection((0, 0), (0, 5))
        await pilot.pause()

        text_selected = [m for m in received if isinstance(m, TextSelected)]
        assert text_selected, f"TextSelected not posted: received={received!r}"
        assert text_selected[-1].keyword == "alpha"


@pytest.mark.asyncio
async def test_selection_cleared_posted_when_emptied() -> None:
    """🔵 空 selection (start == end) で SelectionCleared が post される."""
    text = "alpha beta\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)

        # まず非空にしておく
        ata.selection = Selection((0, 0), (0, 5))
        await pilot.pause()

        received: list[Any] = []
        _install_capture(ata, received)

        # 解除 (空 selection)
        ata.selection = Selection((0, 3), (0, 3))
        await pilot.pause()

        cleared = [m for m in received if isinstance(m, SelectionCleared)]
        assert cleared, f"SelectionCleared not posted: received={received!r}"


@pytest.mark.asyncio
async def test_text_selected_keyword_is_raw_not_stripped() -> None:
    """🔵 keyword は raw（前後空白を strip しない）."""
    # 先頭に空白を含む選択
    text = "  hello world\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        received: list[Any] = []
        _install_capture(ata, received)

        # "  hello" (先頭 2 スペース込み) を選択
        ata.selection = Selection((0, 0), (0, 7))
        await pilot.pause()

        text_selected = [m for m in received if isinstance(m, TextSelected)]
        assert text_selected, f"TextSelected not posted: received={received!r}"
        assert text_selected[-1].keyword == "  hello"


@pytest.mark.asyncio
async def test_text_selected_keyword_includes_newlines_for_multiline() -> None:
    """🔵 複数行に渡る選択でも raw のまま keyword に改行が含まれる."""
    text = "first\nsecond\nthird\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        received: list[Any] = []
        _install_capture(ata, received)

        # "first\nsecond" を選択 (行 0 col 0 から 行 1 col 6 まで)
        ata.selection = Selection((0, 0), (1, 6))
        await pilot.pause()

        text_selected = [m for m in received if isinstance(m, TextSelected)]
        assert text_selected, f"TextSelected not posted: received={received!r}"
        assert text_selected[-1].keyword == "first\nsecond"


def test_messages_importable() -> None:
    """🔵 TextSelected / SelectionCleared がモジュールから import できる."""
    from aidd_fv.commands.widgets.annotated_text_area import (
        SelectionCleared as Cleared,
    )
    from aidd_fv.commands.widgets.annotated_text_area import (
        TextSelected as Selected,
    )

    assert Selected is not None
    assert Cleared is not None
    msg = Selected(keyword="abc")
    assert msg.keyword == "abc"
