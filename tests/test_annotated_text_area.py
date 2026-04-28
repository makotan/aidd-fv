"""TASK-004: AnnotatedTextArea skeleton tests.

🔵 Intent: AnnotatedTextArea は変更行マーカー付きの TextArea サブクラス。
本タスクでは骨組みとして:
- import / インスタンス化が成功すること
- typescript / tsx / ruby が register_language されていること
- tree-sitter の import 失敗時でも plain text fallback として
  インスタンス化が成功すること
- changed_lines reactive が代入で正しく更新されること
を担保する。

TASK-002 (click-to-copy-path): gutter クリックで LineNumberClicked メッセージを
post する挙動も検証する (suffix 算出 / 本文クリック時の既定動作維持 / event.stop
によるカーソル移動抑止 / scroll_offset の加算)。Pilot を使うテストには
xdist_group マーカーを付与する。
"""

from __future__ import annotations

import builtins
from typing import Any

import pytest
from textual.app import App, ComposeResult
from textual.widgets.text_area import Selection


def test_import_module() -> None:
    """🔵 モジュールから AnnotatedTextArea / ChangeKind を import できる。"""
    from aidd_fv.commands.widgets.annotated_text_area import (
        AnnotatedTextArea,
        ChangeKind,
    )

    assert AnnotatedTextArea is not None
    assert ChangeKind is not None


def test_instantiate_succeeds() -> None:
    """🔵 引数無し相当でインスタンス化できる。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    assert widget is not None


def test_extra_languages_registered() -> None:
    """🔵 typescript / tsx / ruby が available_languages に追加されている。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    available = set(widget.available_languages)
    assert "typescript" in available
    assert "tsx" in available
    assert "ruby" in available


def test_register_failure_falls_back_to_plain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 NFR-005: tree-sitter import が失敗しても インスタンス化は成功し、
    plain text fallback として動作する。"""
    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name in {"tree_sitter_typescript", "tree_sitter_ruby"}:
            raise ImportError(f"forced failure for {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    assert widget is not None
    # import が失敗した場合は extra languages は登録されない (デフォ言語のみ)。
    available = set(widget.available_languages)
    # 少なくともビルトイン (python など) は残る。
    assert "python" in available


def test_changed_lines_reactive_assignment() -> None:
    """🔵 changed_lines への代入が反映される (reactive 動作確認)。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    widget = AnnotatedTextArea("")
    widget.changed_lines = {1: "added"}
    assert widget.changed_lines == {1: "added"}

    widget.changed_lines = {2: "modified", 3: "deleted"}
    assert widget.changed_lines == {2: "modified", 3: "deleted"}


def test_component_classes_includes_change_markers() -> None:
    """🔵 added/modified/deleted の COMPONENT_CLASSES が宣言されている。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    classes = AnnotatedTextArea.COMPONENT_CLASSES
    assert "text-area--added-line" in classes
    assert "text-area--modified-line" in classes
    assert "text-area--deleted-line" in classes


# --------------------------------------------------------------------------
# TASK-002: gutter クリック → LineNumberClicked メッセージ
# --------------------------------------------------------------------------

# Pilot を使うブロックは xdist_group を宣言する (.claude/rules/pytest.md)。
# 既存の selection events テストと同じグループに合わせる。
gutter_click_pytestmark = pytest.mark.xdist_group("textual_pilot_f")


class _GutterHarness(App[None]):
    """🔵 gutter クリック検証用に AnnotatedTextArea を mount する小さな App."""

    def __init__(self, initial_text: str) -> None:
        super().__init__()
        self._initial_text = initial_text

    def compose(self) -> ComposeResult:
        from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

        # show_line_numbers=True で gutter を確保する (テスト前提)。
        yield AnnotatedTextArea(self._initial_text, id="ata", show_line_numbers=True)


def _install_line_number_capture(
    ata: Any,
    received: list[Any],
) -> None:
    """🔵 ata.post_message を spy で wrap し、LineNumberClicked のみ記録する."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    original = ata.post_message

    def capture(msg: Any) -> bool:  # type: ignore[no-untyped-def]
        if isinstance(msg, AnnotatedTextArea.LineNumberClicked):
            received.append(msg)
        return original(msg)

    ata.post_message = capture  # type: ignore[assignment]


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_line_number_clicked_message_class_signature() -> None:
    """🔵 LineNumberClicked がクラス内ネストで宣言され suffix 属性を持つ。"""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    msg = AnnotatedTextArea.LineNumberClicked(":3")
    assert msg.suffix == ":3"


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_no_selection_posts_clicked_row_suffix() -> None:
    """🔵 選択なしで gutter Y=2 をクリック → suffix=":3" (1-origin で 3 行目)."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\nline4\nline5\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        # スクロールをゼロに保つ
        ata.scroll_to(x=0, y=0, animate=False)
        await pilot.pause()

        # 空 selection に揃えてから click
        ata.selection = Selection((0, 0), (0, 0))
        await pilot.pause()

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        # gutter 内 (x=0) を Y=2 でクリック
        await pilot.click(AnnotatedTextArea, offset=(0, 2))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked, f"LineNumberClicked not posted: received={received!r}"
        assert clicked[-1].suffix == ":3"


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_with_multi_line_selection_posts_range_suffix() -> None:
    """🔵 範囲選択 (1 行目末〜3 行目先頭) で gutter クリック → suffix=":1-3"."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\nline4\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.scroll_to(x=0, y=0, animate=False)
        # 1 行目末 (col 5) → 3 行目先頭 (col 0) を選択
        ata.selection = Selection((0, 5), (2, 0))
        await pilot.pause()

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        await pilot.click(AnnotatedTextArea, offset=(0, 0))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked, f"LineNumberClicked not posted: received={received!r}"
        assert clicked[-1].suffix == ":1-3"


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_with_single_line_selection_uses_short_form() -> None:
    """🔵 単一行選択 (start_row==end_row) → suffix=":1" (":1-1" ではない)."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.scroll_to(x=0, y=0, animate=False)
        # 1 行目内で col 0 → col 5 を選択 (非空、単一行)
        ata.selection = Selection((0, 0), (0, 5))
        await pilot.pause()

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        await pilot.click(AnnotatedTextArea, offset=(0, 0))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked, f"LineNumberClicked not posted: received={received!r}"
        assert clicked[-1].suffix == ":1"


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_with_reverse_selection_normalizes_order() -> None:
    """🔵 逆順選択 (cursor が anchor より前) でも sorted で昇順正規化される."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\nline4\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.scroll_to(x=0, y=0, animate=False)
        # 3 行目 col 0 → 1 行目 col 0 (上方向 = anchor が後ろ)
        ata.selection = Selection((2, 0), (0, 0))
        await pilot.pause()

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        await pilot.click(AnnotatedTextArea, offset=(0, 0))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked, f"LineNumberClicked not posted: received={received!r}"
        assert clicked[-1].suffix == ":1-3"


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_after_scroll_uses_scroll_offset() -> None:
    """🔵 スクロール後の gutter クリックで clicked_row にスクロール量が加算."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    # 縦に十分な行数を用意してスクロール可能にする
    text = "\n".join(f"line{i}" for i in range(1, 101)) + "\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 10)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        # cursor を下方向に移動させてスクロールを誘発する
        ata.selection = Selection((30, 0), (30, 0))
        ata.scroll_cursor_visible(animate=False)
        await pilot.pause()
        # selection を空 (col 0) に保ったまま、空にしておく
        await pilot.pause()
        # 実際のスクロール量を確認 (Textual の制約で意図と異なることがある)
        scroll_y = int(ata.scroll_offset.y)

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        # Y=2 でクリック
        await pilot.click(AnnotatedTextArea, offset=(0, 2))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked, f"LineNumberClicked not posted: received={received!r}"
        # clicked_row = event.y + scroll_offset.y + 1
        expected_row = 2 + scroll_y + 1
        assert clicked[-1].suffix == f":{expected_row}"
        # スクロール 0 ではないことを確認 (テストの妥当性)
        assert scroll_y > 0


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_gutter_click_calls_event_stop_and_preserves_selection() -> None:
    """🔵 gutter クリックで event.stop() が呼ばれ、selection が変化しない."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\nline4\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.scroll_to(x=0, y=0, animate=False)
        # 非空 selection を設定 (これがクリックで解除されないことを確認)
        target_sel = Selection((0, 0), (1, 0))
        ata.selection = target_sel
        await pilot.pause()

        before = ata.selection

        await pilot.click(AnnotatedTextArea, offset=(0, 2))
        await pilot.pause()

        after = ata.selection
        # event.stop() で TextArea の既定カーソル移動が抑止されるため、
        # selection が変化していない。
        assert after == before


@pytest.mark.xdist_group("textual_pilot_f")
@pytest.mark.asyncio
async def test_body_click_does_not_post_message_and_moves_cursor() -> None:
    """🔵 本文クリック (x >= gutter_width) では LineNumberClicked は post されず、
    TextArea のカーソル位置が更新される."""
    from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

    text = "line1\nline2\nline3\nline4\n"
    app = _GutterHarness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.scroll_to(x=0, y=0, animate=False)
        ata.selection = Selection((0, 0), (0, 0))
        await pilot.pause()
        gutter_width = int(ata.gutter_width)
        assert gutter_width > 0

        received: list[Any] = []
        _install_line_number_capture(ata, received)

        # 本文領域内 (gutter_width + 1, Y=2) をクリック
        await pilot.click(AnnotatedTextArea, offset=(gutter_width + 1, 2))
        await pilot.pause()

        clicked = [
            m for m in received if isinstance(m, AnnotatedTextArea.LineNumberClicked)
        ]
        assert clicked == [], (
            f"LineNumberClicked must not be posted on body click: {received!r}"
        )
        # カーソル位置 (selection.end) が動いていること
        assert ata.cursor_location != (0, 0)
