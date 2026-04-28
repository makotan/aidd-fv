"""TASK-004: AnnotatedTextArea skeleton.

🔵 Intent: TextArea を継承し、変更行 (added/modified/deleted) を保持する
reactive と、対応する component classes を宣言する skeleton。
インスタンス化時に tree-sitter-typescript / tree-sitter-ruby を
register_language し、TextArea のシンタックスハイライト対象に追加する。

NFR-005: 追加言語の register に失敗した場合は例外を握り潰して
plain text fallback (TextArea のデフォルト言語のみで動作) する。
本タスクでは render_line を override せず、後続タスク (007) で
変更行マーカーを描画する想定。
"""

from __future__ import annotations

from importlib.resources import files
from typing import Any, Literal

from rich.segment import Segment
from rich.style import Style
from textual import events
from textual.message import Message
from textual.reactive import reactive
from textual.strip import Strip
from textual.widgets import TextArea
from textual.widgets.text_area import Selection

ChangeKind = Literal["added", "modified", "deleted"]


class TextSelected(Message):
    """🔵 Intent: PRD F1 - View選択を SearchController へ伝搬。

    非空の選択範囲が確定したときに post される。``keyword`` は raw
    (strip 前) のまま渡し、正規化は受信側 (SearchController) の責務。
    bubble=True (既定) で親まで伝播する。
    """

    def __init__(self, keyword: str) -> None:
        self.keyword = keyword
        super().__init__()


class SelectionCleared(Message):
    """🔵 Intent: PRD F1 - View選択解除を SearchController へ伝搬。

    選択範囲が空 (start == end) になったときに post される。
    bubble=True (既定) で親まで伝播する。
    """

    pass


# 🔵 PRD §5.4: gutter 末尾 1 セルに描画するマーカー記号。
_MARKER_BY_KIND: dict[ChangeKind, str] = {
    "added": "▎",
    "modified": "▎",
    "deleted": "◢",
}

# 🔵 ChangeKind → COMPONENT_CLASSES 名のマップ。
_COMPONENT_BY_KIND: dict[ChangeKind, str] = {
    "added": "text-area--added-line",
    "modified": "text-area--modified-line",
    "deleted": "text-area--deleted-line",
}


class AnnotatedTextArea(TextArea):
    """🔵 変更行マーカー付き TextArea (本タスクでは骨組みのみ)。"""

    class LineNumberClicked(Message):
        """🔵 PRD §5.2 - gutter クリックで親に通知するメッセージ。

        suffix は ``":N"`` または ``":S-E"`` の形式 (コロン込み)。
        親 (FileViewPane) はこの suffix を ``path/filename`` に連結して
        クリップボードへコピーする。クラス内ネスト定義は Textual の
        ``on_<widget_name>_<message_name>`` ディスパッチ規約
        (``on_annotated_text_area_line_number_clicked``) を成立させるため。
        """

        def __init__(self, suffix: str) -> None:
            super().__init__()
            self.suffix = suffix

    COMPONENT_CLASSES = TextArea.COMPONENT_CLASSES | {
        "text-area--added-line",
        "text-area--modified-line",
        "text-area--deleted-line",
    }

    # 🔵 Intent: 行番号 (1-origin 想定) → 変更種別の dict。
    # 後続タスクで render_line から参照される。
    changed_lines: reactive[dict[int, ChangeKind]] = reactive(dict, init=False)

    # 🔵 Intent: アプリのダーク/ライト切替で連動させるシンタックステーマ。
    # 既定は ``vscode_dark`` (アプリ既定が ``textual-dark`` のため)。
    _DARK_SYNTAX_THEME: str = "vscode_dark"
    _LIGHT_SYNTAX_THEME: str = "github_light"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._register_extra_languages()

    def on_mount(self) -> None:
        # 🔵 Intent: TextArea の ``theme`` 既定 ``'css'`` だとハイライト用 CSS
        #    クラス未定義の本プロジェクトでは一色表示になる。アプリ起動直後と
        #    テーマ切替時にシンタックステーマを反映する。
        self._sync_syntax_theme()
        # 🟡 Intent: App.theme reactive を watch し、ダーク/ライト切替に追従。
        try:
            self.watch(self.app, "theme", self._on_app_theme_change)
        except Exception:
            # 🔴 watch 登録失敗時は初期適用のみで続行 (UI を壊さない)。
            return

    def _on_app_theme_change(self, _old: str, _new: str) -> None:
        self._sync_syntax_theme()

    def _sync_syntax_theme(self) -> None:
        try:
            is_dark = bool(self.app.current_theme.dark)
        except Exception:
            is_dark = True
        target = self._DARK_SYNTAX_THEME if is_dark else self._LIGHT_SYNTAX_THEME
        if target in self.available_themes and self.theme != target:
            self.theme = target

    def _register_extra_languages(self) -> None:
        """🔵 tree-sitter-typescript / ruby を register_language する。

        tree-sitter-* パッケージが返す PyCapsule を tree_sitter.Language()
        でラップしてから textual.TextArea.register_language に渡す。
        textual の SyntaxAwareDocument は内部で Parser(self.language) を呼ぶが、
        この第一引数は tree_sitter.Language インスタンスでなければ TypeError
        になるため (NFR-005 / TASK-001 互換調査)、ラップが必須。

        Language コンストラクタは wrapper バージョンに依存:
          - >=0.23 系: ``Language(capsule)`` (単一引数)
          - 旧来: ``Language(capsule, name)``
        どちらも try/except TypeError で順に試す。各言語ごとに独立して
        ラップ→登録するため、ある言語の TypeError が他言語に波及しない。

        失敗 (パッケージ未インストール / API 変更 等) は握り潰し、
        TextArea デフォルトの plain text fallback で動作する (NFR-005)。
        """
        try:
            import tree_sitter
            import tree_sitter_ruby as tsr
            import tree_sitter_typescript as tst
        except Exception:
            # 🔵 NFR-005: 依存未インストールは plain text fallback。
            return

        try:
            ts_q = (
                files("aidd_fv.resources.tree_sitter.typescript")
                .joinpath("highlights.scm")
                .read_text(encoding="utf-8")
            )
            rb_q = (
                files("aidd_fv.resources.tree_sitter.ruby")
                .joinpath("highlights.scm")
                .read_text(encoding="utf-8")
            )
        except Exception:
            # 🔵 NFR-005: highlight クエリ読み込み失敗も plain text fallback。
            return

        # 🔵 順序固定 (typescript → tsx → ruby): TASK-001 注意事項。
        for name, capsule, query in (
            ("typescript", tst.language_typescript(), ts_q),
            ("tsx", tst.language_tsx(), ts_q),
            ("ruby", tsr.language(), rb_q),
        ):
            language = self._wrap_capsule_as_language(
                tree_sitter.Language, capsule, name
            )
            if language is None:
                # ラップ失敗時は当該言語のみ skip (他言語に波及させない)。
                continue
            try:
                self.register_language(name, language, query)
            except Exception:
                # register_language 単独失敗も握り潰す (NFR-005)。
                continue

    @staticmethod
    def _wrap_capsule_as_language(
        language_cls: Any, capsule: Any, name: str
    ) -> Any | None:
        """🔵 PyCapsule を tree_sitter.Language インスタンスにラップする。

        wrapper バージョン差異 (引数順序 / required-keyword 化) に備え
        複数のシグネチャを順に試す。すべて失敗したら None を返す。
        TypeError 以外の例外も握り潰し、他言語の登録に影響させない。
        """
        # >=0.23 系: 単一引数. 最も一般的なため先に試す。
        try:
            return language_cls(capsule)
        except TypeError:
            pass
        except Exception:
            return None
        # 旧来: 位置引数 (capsule, name)
        try:
            return language_cls(capsule, name)
        except TypeError:
            pass
        except Exception:
            return None
        # キーワード引数フォールバック (一部 wrapper で required-keyword 化)
        try:
            return language_cls(ptr=capsule, name=name)
        except Exception:
            return None

    def watch_changed_lines(
        self,
        old: dict[int, ChangeKind],
        new: dict[int, ChangeKind],
    ) -> None:
        """🔵 changed_lines が更新されたら再描画 (マーカー反映)。"""
        self.refresh()

    def watch_selection(self, _old: Selection, new: Selection) -> None:
        """🔵 Intent: PRD F1 - selection reactive の watch。

        - 空 selection (start == end) → ``SelectionCleared`` を post。
        - 非空 selection → ``self.document.get_text_range(start, end)`` で
          選択範囲のテキストを raw のまま取り出し、``TextSelected`` を post。
        keyword の正規化 (strip / 改行除去 等) は受信側 (007) の責務。
        """
        start = new.start
        end = new.end
        if start == end:
            self.post_message(SelectionCleared())
            return
        # 選択範囲は (start, end) の前後関係が逆になることもあるため
        # document.get_text_range には (start, end) のうち小さい方を先頭に
        # 渡す。Selection の start は anchor、end は cursor なので
        # 逆順 (上方向選択) のケースを考慮する。
        if end < start:
            range_start, range_end = end, start
        else:
            range_start, range_end = start, end
        try:
            keyword = self.document.get_text_range(range_start, range_end)
        except Exception:
            # 🔴 document 状態とのズレ等で失敗しても UI を壊さない。
            return
        self.post_message(TextSelected(keyword=keyword))

    async def _on_mouse_down(self, event: events.MouseDown) -> None:
        """🔵 gutter (event.x < gutter_width) の MouseDown は TextArea 既定の
        selection リセットを抑止するため、``event.prevent_default()`` で
        MRO 上の親ハンドラ呼び出しをブロックする。

        Textual の ``_on_message`` は MRO の各クラスの ``_on_mouse_down`` を
        順に呼ぶ仕様だが、各反復の冒頭で ``message._no_default_action`` を
        check し True なら break する (``message_pump._get_dispatch_methods``
        参照)。``prevent_default()`` でこのフラグを立て、TextArea 既定の
        ``selection = Selection.cursor(target)`` をスキップさせる。
        本文クリック時はそのまま親に委譲してカーソル移動を許可する。
        """
        if event.x < self.gutter_width:
            event.prevent_default()

    def on_click(self, event: events.Click) -> None:
        """🔵 PRD §5.3 - gutter クリック検知 → LineNumberClicked を post。

        - ``event.x < self.gutter_width`` の場合のみ gutter クリックとみなし、
          suffix を算出して ``LineNumberClicked`` を post し ``event.stop()``
          で TextArea 既定動作 (カーソル移動 / 選択解除) を抑止する。
        - 本文クリック (``event.x >= self.gutter_width``) は ``return`` して
          既定の TextArea 挙動を維持する。
        - ``gutter_width <= 0`` (show_line_numbers=False など) のときは
          条件 ``event.x < gutter_width`` が必ず False になるため、特別な
          分岐は不要。
        """
        gutter_width = self.gutter_width
        if event.x >= gutter_width:
            # 本文クリック: 既定動作 (カーソル移動 / 選択) を残す。
            return

        sel = self.selection
        # row は 0-origin → 1-origin に変換
        start_row = sel.start[0] + 1
        end_row = sel.end[0] + 1
        s, e = sorted((start_row, end_row))
        if sel.start != sel.end:
            # 範囲選択あり (非空)。単一行は ":N" にまとめる。
            suffix = f":{s}-{e}" if s != e else f":{s}"
        else:
            # 選択なし: クリックした行 (1-origin) を suffix にする。
            clicked_row = event.y + self.scroll_offset.y + 1
            suffix = f":{clicked_row}"

        self.post_message(self.LineNumberClicked(suffix))
        event.stop()

    def render_line(self, y: int) -> Strip:
        """🔵 変更行に gutter マーカーと行スタイルを重ねて描画する。

        - line_num = y + 1 (scroll を加味したドキュメント行番号)
        - kind = self.changed_lines.get(line_num): None なら base をそのまま返す
        - kind あり:
          1. base = super().render_line(y)
          2. component_style = self.get_component_rich_style(<class>, default=null)
          3. gutter 内最後の cell (`gutter_width - 1`) にマーカー記号を style 込みで挿入
          4. テキスト部分 (gutter 以降) に component_style を apply
          5. cell width は base と同一に保つ (Strip.adjust_cell_length)

        textual の公開 API (`Strip.divide`, `Strip.apply_style`,
        `Strip.adjust_cell_length`, `get_component_rich_style`,
        `rich.segment.Segment`) のみを使用する (NFR-006)。
        """
        base = super().render_line(y)

        # 🔵 ドキュメント行番号 (1-origin)。scroll_y を加味する。
        _scroll_x, scroll_y = self.scroll_offset
        line_num = y + scroll_y + 1
        kind = self.changed_lines.get(line_num)
        if kind is None:
            return base

        gutter_width = self.gutter_width
        base_cell_length = base.cell_length

        try:
            component_style = self.get_component_rich_style(
                _COMPONENT_BY_KIND[kind], default=Style.null()
            )
        except KeyError:
            component_style = Style.null()

        marker_char = _MARKER_BY_KIND[kind]

        # ---- gutter が無い (show_line_numbers=False) ケース --------------------
        if gutter_width <= 0:
            text_strip = base.apply_style(component_style)
            return text_strip.adjust_cell_length(base_cell_length)

        # ---- gutter ありケース: gutter / text に分割 ------------------------
        parts = base.divide([gutter_width, base_cell_length])
        gutter_strip = parts[0] if len(parts) >= 1 else base
        text_strip = parts[1] if len(parts) >= 2 else Strip([], 0)

        # gutter 末尾 1 セルをマーカーで置換 ({gutter_width-1} 位置)。
        marker_pos = gutter_width - 1
        # gutter_strip を [marker_pos, gutter_width] で分割し末尾セルを差替える。
        gutter_parts = gutter_strip.divide([marker_pos, gutter_width])
        gutter_head = gutter_parts[0] if len(gutter_parts) >= 1 else Strip([], 0)

        # マーカー記号は cell length 1 を想定。Segment 単独で構築する。
        marker_segment = Segment(marker_char, component_style)
        marker_strip = Strip([marker_segment], 1)

        # テキスト部に component_style を適用 (added/modified は背景、deleted は色)。
        styled_text_strip = text_strip.apply_style(component_style)

        combined = Strip.join([gutter_head, marker_strip, styled_text_strip])
        # 万一 cell_length が base とずれたら base 側に揃える (NFR: 描画破綻防止)。
        return combined.adjust_cell_length(base_cell_length)
