"""HelpScreen: shortcut help overlay (plan: shortcut-help-overlay).

🔵 PRD: グローバル `?` で開く ModalScreen。Global / Current pane / Other の
3 セクションで現在有効なキーバインドを動的列挙する。`esc` で閉じる。
"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Label, Static, TabbedContent, TabPane

# 🔵 既存3ペイン id と一致 (PRD §5.1)
PANE_IDS: tuple[str, ...] = ("tree", "view", "right")

# 🔵 PRD F-01 (定数化で差し替え容易)
HELP_KEY: str = "?"

# 🔵 PRD F-07: 隠しバッジ (show=False のキーに付与)
HIDDEN_BADGE: str = "  [隠し]"

# 行 = (key, description, hidden)
Row = tuple[str, str, bool]


def _to_row(b: Binding | tuple) -> Row:
    """🟡 Binding | (key, action, description, ...) を Row に正規化。

    Textual バージョン揺れを吸収する単一の入口。description が空のときは
    action 名にフォールバックする (PRD §5.2)。
    """
    if isinstance(b, Binding):
        binding = b
    else:
        # tuple 形式は Binding(*tuple) で再構築
        binding = Binding(*b)
    key = binding.key
    desc = binding.description or binding.action
    show = bool(getattr(binding, "show", True))
    return (key, desc, not show)


def _bindings_of(widget: Widget) -> list[Row]:
    """🔵 widget 自身および全子孫の BINDINGS を平坦化。

    `(key, description)` で重複を除去 (PRD §5.3)。
    """
    rows: list[Row] = []
    seen: set[tuple[str, str]] = set()
    for w in widget.walk_children(with_self=True):
        for b in getattr(type(w), "BINDINGS", []) or []:
            row = _to_row(b)
            dedup_key = (row[0], row[1])
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            rows.append(row)
    return rows


def _global_bindings(app: App) -> list[Row]:
    """🔵 App クラス (型レベル) の BINDINGS を列挙 (PRD §5.3)。"""
    rows: list[Row] = []
    seen: set[tuple[str, str]] = set()
    for b in getattr(type(app), "BINDINGS", []) or []:
        row = _to_row(b)
        dedup_key = (row[0], row[1])
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        rows.append(row)
    return rows


def _resolve_current_pane(app: App) -> Widget | None:
    """🔵 focused widget の祖先を辿り、最初に id ∈ PANE_IDS の widget を返す。

    focused が None / Splitter 等で PANE_IDS 外の場合は None (PRD F-05/F-06)。
    """
    focused = app.focused
    if focused is None:
        return None
    for w in focused.ancestors_with_self:
        wid = getattr(w, "id", None)
        if wid in PANE_IDS:
            return w  # type: ignore[return-value]
    return None


class HelpScreen(ModalScreen[None]):
    """🔵 ModalScreen ベースのヘルプ画面 (PRD §5.2)。

    Modal を push するとフォーカスが移ってしまうため、開く側
    (TuiApp.action_show_help) でフォーカス時の current pane を解決し、
    `current_pane` 引数で渡す設計とする。引数なしで作った場合は
    on_mount 時点の app.focused から再解決する。
    """

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
    ]

    def __init__(self, current_pane: Widget | None = None) -> None:
        super().__init__()
        # 🔵 PRD F-05/F-06: モーダル push でフォーカスが奪われる前に
        # 解決した current pane を保持する。
        self._current_pane = current_pane

    def compose(self) -> ComposeResult:
        # 🔵 PRD §5.2: TabbedContent ＋ Shortcuts タブ 1 枚から開始。
        with TabbedContent(id="help-tabs"):
            with TabPane("Shortcuts", id="help-tab-shortcuts"):
                yield VerticalScroll(id="help-shortcuts-body")

    def on_mount(self) -> None:
        # 🔵 PRD §5.2: セクション動的描画。
        body = self.query_one("#help-shortcuts-body", VerticalScroll)
        # 🔵 PRD §5.4.4: GitInfoPanel のユーザ可視機能
        body.mount(Static("## GitInfoPanel", classes="help-notes-heading"))
        body.mount(
            Label(
                "  右上の更新ファイル一覧で Enter / クリックすると中央ペインで"
                "開き、Tree が該当ノードまで自動展開される",
                classes="help-note",
            )
        )
        body.mount(
            Label(
                "  main worktree は 🌿 / linked worktree は 🌴 でヘッダに表示される",
                classes="help-note",
            )
        )
        body.mount(
            Label(
                "  ヘッダのプルダウン: 現在の git worktree を選択して TUI の"
                "作業ルートを切替。未保存変更がある場合は破棄/キャンセル/"
                "保存して切替を確認。",
                classes="help-note",
            )
        )
        for title, rows in self._collect_sections():
            body.mount(Static(f"## {title}", classes="help-section-heading"))
            if not rows:
                body.mount(Label("(なし)", classes="help-empty"))
                continue
            for key, desc, hidden in rows:
                badge = HIDDEN_BADGE if hidden else ""
                body.mount(Label(f"  {key:<10}  {desc}{badge}", classes="help-row"))

    def _collect_sections(self) -> list[tuple[str, list[Row]]]:
        """🔵 Global → Current pane → Other の順でセクションを組み立てる。"""
        app = self.app
        sections: list[tuple[str, list[Row]]] = []
        sections.append(("Global", _global_bindings(app)))

        current = self._current_pane
        if current is None:
            current = _resolve_current_pane(app)
        current_rows: list[Row] = []
        if current is not None:
            current_rows = _bindings_of(current)
            sections.append((f"Current pane: {current.id}", current_rows))
            other_ids = [pid for pid in PANE_IDS if pid != current.id]
        else:
            sections.append(("Current pane: なし", []))
            other_ids = list(PANE_IDS)

        # 🔵 PRD: Current にあるキーは Other に出さない。
        # Textual 標準 widget が共有するデフォルト bindings (Input 等) で
        # ペイン id 集合分割だけでは重複しうるため明示的に除外する。
        other_rows: list[Row] = []
        seen: set[tuple[str, str]] = {(r[0], r[1]) for r in current_rows}
        for pid in other_ids:
            try:
                pane = app.query_one(f"#{pid}")
            except Exception:
                # 🟡 widget 未マウント時の保険 (基本的には到達しない)
                continue
            for row in _bindings_of(pane):
                k = (row[0], row[1])
                if k in seen:
                    continue
                seen.add(k)
                other_rows.append(row)
        sections.append(("Other", other_rows))
        return sections
