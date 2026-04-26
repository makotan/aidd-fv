"""TASK-003: textual API 依存契約テスト.

`AnnotatedTextArea.render_line` 等が依存している textual の公開 API
(`gutter_width`, `Strip.divide/crop/adjust_cell_length/join/apply_style`,
`TextArea.register_language`, `TextArea.available_languages`,
`get_component_rich_style`) について、存在 / シグネチャ / 戻り値型を
回帰検出する。textual の minor バージョンアップで API が消失または
変更された場合、runtime ではなくここで早期検知できる状態にする。

assertion message には ``textual.__version__`` を含める方針。
"""

from __future__ import annotations

import inspect

import pytest
import textual
from rich.segment import Segment
from rich.style import Style
from textual.app import App, ComposeResult
from textual.strip import Strip

from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

_TEXTUAL_VERSION = textual.__version__


class _Harness(App[None]):
    """単一の AnnotatedTextArea を mount するだけのテスト用 App。"""

    def __init__(self, initial_text: str) -> None:
        super().__init__()
        self._initial_text = initial_text

    def compose(self) -> ComposeResult:
        yield AnnotatedTextArea(self._initial_text, id="ata", show_line_numbers=True)


# --------------------------------------------------------------------------
# TextArea.gutter_width
# --------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_textarea_has_gutter_width() -> None:
    """gutter_width が int で返り >= 0 であること。"""
    text = "alpha\nbeta\ngamma\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        assert hasattr(ata, "gutter_width"), (
            f"textual {_TEXTUAL_VERSION}: TextArea.gutter_width が消失. "
            "minor バージョン整合を確認."
        )
        gw = ata.gutter_width
        assert isinstance(gw, int), (
            f"textual {_TEXTUAL_VERSION}: gutter_width が int でなく {type(gw)!r}. "
            "API 変更の可能性."
        )
        assert gw >= 0, (
            f"textual {_TEXTUAL_VERSION}: gutter_width={gw} (>=0 想定). "
            "API 仕様変更の可能性."
        )
        # show_line_numbers=True かつ複数行 → 通常 gutter は正値。
        assert gw > 0, (
            f"textual {_TEXTUAL_VERSION}: show_line_numbers=True でも "
            f"gutter_width={gw}. minor 上げで挙動変化の可能性."
        )


# --------------------------------------------------------------------------
# TextArea.register_language
# --------------------------------------------------------------------------
def test_textarea_register_language_callable() -> None:
    """register_language が呼出可能で 3 引数 (name, language, query) を取ること。"""
    from textual.widgets import TextArea

    assert hasattr(TextArea, "register_language"), (
        f"textual {_TEXTUAL_VERSION}: TextArea.register_language が消失. "
        "minor バージョン整合を確認."
    )
    fn = TextArea.register_language
    assert callable(fn), (
        f"textual {_TEXTUAL_VERSION}: register_language が callable でない. "
        "API 変更の可能性."
    )
    sig = inspect.signature(fn)
    # unbound method のため self を含む。除外して 3 つの位置引数になる想定。
    params = [
        p
        for p in sig.parameters.values()
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.POSITIONAL_ONLY,
        )
        and p.name != "self"
    ]
    names = [p.name for p in params]
    assert len(params) == 3, (
        f"textual {_TEXTUAL_VERSION}: register_language の位置引数が 3 でなく "
        f"{len(params)} ({names}). API シグネチャ変更の可能性."
    )
    # name は第一引数として 'name' であることを期待 (但し名前は緩めに検査)。
    assert names[0] == "name", (
        f"textual {_TEXTUAL_VERSION}: register_language 第一引数が "
        f"'name' でなく {names[0]!r}. API 変更の可能性."
    )


# --------------------------------------------------------------------------
# TextArea.available_languages
# --------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_textarea_available_languages_iterable() -> None:
    """available_languages が iterable で 'python' を含むこと。"""
    app = _Harness("x\n")
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        assert hasattr(ata, "available_languages"), (
            f"textual {_TEXTUAL_VERSION}: available_languages が消失. "
            "minor バージョン整合を確認."
        )
        langs = ata.available_languages
        # iterable であること
        try:
            iter(langs)
        except TypeError as exc:
            raise AssertionError(
                f"textual {_TEXTUAL_VERSION}: available_languages が "
                f"iterable でない: {exc}. API 変更の可能性."
            ) from exc
        lang_set = set(langs)
        assert "python" in lang_set, (
            f"textual {_TEXTUAL_VERSION}: available_languages に 'python' が無い: "
            f"{sorted(lang_set)}. builtin 言語セット変更の可能性."
        )


# --------------------------------------------------------------------------
# Strip.divide
# --------------------------------------------------------------------------
def test_strip_divide_returns_list_of_strips() -> None:
    """Strip.divide(cuts) が Sequence[Strip] を返し cell_length 合計が一致."""
    src = Strip([Segment("hello world")], 11)
    assert hasattr(src, "divide"), (
        f"textual {_TEXTUAL_VERSION}: Strip.divide が消失. minor バージョン整合を確認."
    )
    parts = src.divide([3, 7, 11])
    parts_list = list(parts)
    assert all(isinstance(p, Strip) for p in parts_list), (
        f"textual {_TEXTUAL_VERSION}: Strip.divide が Strip 以外を含む: "
        f"{[type(p) for p in parts_list]}. API 変更の可能性."
    )
    total = sum(p.cell_length for p in parts_list)
    assert total == src.cell_length, (
        f"textual {_TEXTUAL_VERSION}: Strip.divide 後の cell_length 合計 "
        f"{total} が元 {src.cell_length} と不一致. API 変更の可能性."
    )


# --------------------------------------------------------------------------
# Strip.crop (render_line でも利用)
# --------------------------------------------------------------------------
def test_strip_crop_returns_strip() -> None:
    """Strip.crop(start, end) が Strip を返し cell_length が end-start 以下."""
    src = Strip([Segment("abcdef")], 6)
    assert hasattr(src, "crop"), (
        f"textual {_TEXTUAL_VERSION}: Strip.crop が消失. minor バージョン整合を確認."
    )
    cropped = src.crop(1, 4)
    assert isinstance(cropped, Strip), (
        f"textual {_TEXTUAL_VERSION}: Strip.crop が Strip 以外: "
        f"{type(cropped)!r}. API 変更の可能性."
    )
    assert cropped.cell_length == 3, (
        f"textual {_TEXTUAL_VERSION}: Strip.crop(1,4) cell_length="
        f"{cropped.cell_length} (3 想定). API 仕様変更の可能性."
    )


# --------------------------------------------------------------------------
# Strip.adjust_cell_length
# --------------------------------------------------------------------------
def test_strip_adjust_cell_length_returns_strip() -> None:
    """Strip.adjust_cell_length(n) が Strip を返し cell_length == n."""
    src = Strip([Segment("ab")], 2)
    assert hasattr(src, "adjust_cell_length"), (
        f"textual {_TEXTUAL_VERSION}: Strip.adjust_cell_length が消失. "
        "minor バージョン整合を確認."
    )
    adjusted = src.adjust_cell_length(5)
    assert isinstance(adjusted, Strip), (
        f"textual {_TEXTUAL_VERSION}: adjust_cell_length が Strip 以外: "
        f"{type(adjusted)!r}. API 変更の可能性."
    )
    assert adjusted.cell_length == 5, (
        f"textual {_TEXTUAL_VERSION}: adjust_cell_length(5) cell_length="
        f"{adjusted.cell_length} (5 想定). API 仕様変更の可能性."
    )


# --------------------------------------------------------------------------
# Strip.join
# --------------------------------------------------------------------------
def test_strip_join_returns_strip() -> None:
    """Strip.join([s1, s2]) が Strip を返し cell_length が和と一致."""
    s1 = Strip([Segment("ab")], 2)
    s2 = Strip([Segment("cde")], 3)
    assert hasattr(Strip, "join"), (
        f"textual {_TEXTUAL_VERSION}: Strip.join が消失. minor バージョン整合を確認."
    )
    joined = Strip.join([s1, s2])
    assert isinstance(joined, Strip), (
        f"textual {_TEXTUAL_VERSION}: Strip.join が Strip 以外: "
        f"{type(joined)!r}. API 変更の可能性."
    )
    assert joined.cell_length == 5, (
        f"textual {_TEXTUAL_VERSION}: Strip.join cell_length="
        f"{joined.cell_length} (5 想定). API 変更の可能性."
    )


# --------------------------------------------------------------------------
# Strip.apply_style
# --------------------------------------------------------------------------
def test_strip_apply_style_returns_strip() -> None:
    """Strip.apply_style(Style.null()) が Strip を返す."""
    src = Strip([Segment("xyz")], 3)
    assert hasattr(src, "apply_style"), (
        f"textual {_TEXTUAL_VERSION}: Strip.apply_style が消失. "
        "minor バージョン整合を確認."
    )
    styled = src.apply_style(Style.null())
    assert isinstance(styled, Strip), (
        f"textual {_TEXTUAL_VERSION}: apply_style が Strip 以外: "
        f"{type(styled)!r}. API 変更の可能性."
    )
    # cell_length は変わらない想定。
    assert styled.cell_length == src.cell_length, (
        f"textual {_TEXTUAL_VERSION}: apply_style 後 cell_length が "
        f"{src.cell_length} → {styled.cell_length} に変化. API 変更の可能性."
    )


# --------------------------------------------------------------------------
# Widget.get_component_rich_style (default kwarg 受理)
# --------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_get_component_rich_style_accepts_default_kwarg() -> None:
    """get_component_rich_style が default キーワード引数を受理して Style を返す."""
    app = _Harness("a\n")
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        assert hasattr(ata, "get_component_rich_style"), (
            f"textual {_TEXTUAL_VERSION}: get_component_rich_style が消失. "
            "minor バージョン整合を確認."
        )
        sig = inspect.signature(ata.get_component_rich_style)
        assert "default" in sig.parameters, (
            f"textual {_TEXTUAL_VERSION}: get_component_rich_style に "
            f"default キーワードが無い (params={list(sig.parameters)}). "
            "API シグネチャ変更の可能性."
        )
        # 未定義コンポーネント名 + default=Style.null() で例外なく Style 取得。
        result = ata.get_component_rich_style(
            "text-area--nonexistent-class-xyz", default=Style.null()
        )
        assert isinstance(result, Style), (
            f"textual {_TEXTUAL_VERSION}: get_component_rich_style 戻り値が "
            f"Style でなく {type(result)!r}. API 変更の可能性."
        )
