"""HelpScreen: shortcut help overlay (plan: shortcut-help-overlay).

🔵 PRD: グローバル `?` で開く ModalScreen。Global / Current pane / Other の
3 セクションで現在有効なキーバインドを動的列挙する。`esc` で閉じる。
🔵 ai-local-llm task 006: AI タブを追加。Provider/Model/Base URL/API Key/
直近通信エラー/config.yaml パスを Static/Label ベースで表示する。
"""

from __future__ import annotations

from dataclasses import astuple
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import (
    Button,
    Checkbox,
    Input,
    Label,
    RadioButton,
    RadioSet,
    Static,
    TabbedContent,
    TabPane,
)

from aidd_fv.commands.widgets.help_screen_ai_form import (
    AIFormValues,
    validate_ai_form,
)
from aidd_fv.commands.widgets.help_screen_save_reset import (
    apply_reset,
    apply_save,
)
from aidd_fv.commands.widgets.help_screen_test_worker import (
    _TestResult,
    run_connection_test,
)
from aidd_fv.services.ai_agent import AIAgent
from aidd_fv.services.config import AIConfig, AppConfig

# 🔵 PRD §5.4: AI タブ Hint Static の文言 (定数化)
AI_FORM_HINT: str = "Note: CLI override は UI 編集値より優先されません"

# 🔵 PRD §5.4: 初期 status 文言 (中立)
AI_FORM_STATUS_INITIAL: str = "テスト未実行"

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

    🔵 ai-local-llm task 006: AI タブ用に agent / ai_config / config_path を
    キーワード専用引数で受け取る。デフォルト None で既存呼び出しと互換。
    """

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
    ]

    def __init__(
        self,
        current_pane: Widget | None = None,
        *,
        agent: AIAgent | None = None,
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
        app_config: AppConfig | None = None,
    ) -> None:
        super().__init__()
        # 🔵 PRD F-05/F-06: モーダル push でフォーカスが奪われる前に
        # 解決した current pane を保持する。
        self._current_pane = current_pane
        # 🔵 Intent: AI タブ描画用の状態。すべて None でも安全に動作する。
        self._agent = agent
        self._ai_config = ai_config
        self._config_path = config_path
        # 🔵 ai-settings-edit-ui task 002: Save 経路で
        # dataclasses.replace(app_config, ai=...) のベースとして使う AppConfig を保持。
        # None の場合のフォールバック (load_config 再読込) は後続タスク 007 で実装。
        self._app_config: AppConfig | None = app_config
        # 🔵 ai-settings-edit-ui task 005: フォーム初期値スナップショット (Reset 用)
        self._initial_ai_config: AIConfig = (
            ai_config if ai_config is not None else AIConfig()
        )
        # 🔵 ai-settings-edit-ui task 005: Test 成功時のフォーム値 (Save 直前検証)。
        #   入力変更で None にクリアされる。
        self._test_ok_for_values: tuple | None = None

    def compose(self) -> ComposeResult:
        # 🔵 PRD §5.2: TabbedContent ＋ Shortcuts タブ。
        # 🔵 task 006: 並列で AI タブを追加。
        with TabbedContent(id="help-tabs"):
            with TabPane("Shortcuts", id="help-tab-shortcuts"):
                yield VerticalScroll(id="help-shortcuts-body")
            with TabPane("AI", id="help-tab-ai"):
                yield VerticalScroll(id="help-ai-body")

    def on_mount(self) -> None:
        # 🔵 Intent: 描画ロジックを役割ごとに分離して保守性を上げる。
        self._render_shortcuts()
        self._render_ai_tab()

    # ------------------------------------------------------------------
    # Shortcuts タブ描画 (既存ロジックを method に切り出し)

    def _render_shortcuts(self) -> None:
        """🔵 Intent: 既存 Shortcuts タブのセクション動的描画。"""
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

    # ------------------------------------------------------------------
    # AI タブ描画 (task 005: フォーム化)

    def _render_ai_tab(self) -> None:
        """🔵 Intent: AI タブを Input / RadioSet / Checkbox / Button のフォームで描画。

        - フォーム初期値: `self._ai_config or AIConfig()` (= `_initial_ai_config`)
        - Cloud Model は Label のみ (PRD F1: 編集対象外)
        - Test/Save/Reset ボタン押下ハンドラはタスク 006/007 で実装。本タスクでは
          `on_button_pressed` で id 分岐し、各ハンドラを skeleton (`pass`) で呼ぶ。
        - 末尾に「直近通信エラー」+ Config パスを維持。
        """
        body = self.query_one("#help-ai-body", VerticalScroll)
        cfg = self._initial_ai_config

        # 🔵 PRD §5.4: Hint (CLI override 注意)
        body.mount(Static(AI_FORM_HINT, classes="help-ai-hint"))

        # 🔵 PRD §5.4: Provider RadioSet
        body.mount(Static("Provider", classes="help-ai-heading"))
        provider_radio = RadioSet(
            RadioButton(
                "local",
                value=(cfg.provider == "local"),
                id="ai-form-radio-local",
            ),
            RadioButton(
                "cloud",
                value=(cfg.provider == "cloud"),
                id="ai-form-radio-cloud",
            ),
            id="ai-form-provider",
        )
        body.mount(provider_radio)

        # 🔵 PRD §5.4: Local 設定
        body.mount(Static("Local", classes="help-ai-heading"))
        body.mount(Label("Base URL", classes="help-row"))
        body.mount(Input(value=cfg.local.base_url, id="ai-form-local-base-url"))
        body.mount(Label("Model", classes="help-row"))
        body.mount(Input(value=cfg.local.model, id="ai-form-local-model"))
        body.mount(Label("API Key", classes="help-row"))
        body.mount(
            Input(
                value=cfg.local.api_key,
                password=True,
                id="ai-form-local-api-key",
            )
        )
        body.mount(
            Checkbox(
                "Local API Key を保存する",
                value=False,
                id="ai-form-save-api-key",
            )
        )

        # 🔵 PRD §5.4: Cloud Model は Label 表示のみ (編集 UI ではない)
        body.mount(Static("Cloud", classes="help-ai-heading"))
        body.mount(Label(f"Model: {cfg.cloud.model}", classes="help-row"))

        # 🔵 PRD §5.4: ボタン群 (Save 初期 disabled)
        body.mount(
            Horizontal(
                Button("Test", id="ai-form-test"),
                Button("Save", id="ai-form-save", disabled=True),
                Button("Reset", id="ai-form-reset"),
                id="ai-form-buttons",
            )
        )
        body.mount(Static(AI_FORM_STATUS_INITIAL, id="ai-form-status"))

        # 🔵 直近通信エラー欄 (フォームの下に維持)
        body.mount(Static("── 直近の通信エラー ──", classes="help-ai-heading"))
        agent = self._agent
        last_error = agent.last_error if agent is not None else None
        if last_error is None:
            body.mount(Label("(なし)", classes="help-empty"))
        else:
            body.mount(
                Label(
                    f"[red]{last_error.timestamp}[/red]",
                    classes="help-ai-error",
                )
            )
            body.mount(
                Label(
                    f"[red]{last_error.message}[/red]",
                    classes="help-ai-error",
                )
            )

        # 🔵 config_path は渡されたときだけ末尾に出す。
        if self._config_path is not None:
            body.mount(Label(f"Config: {self._config_path}", classes="help-row"))

    # ------------------------------------------------------------------
    # AI フォーム ヘルパ (task 005)

    def _current_form_values(self) -> AIFormValues:
        """🔵 Intent: 現 Widget 群から AIFormValues を構築する。"""
        radio = self.query_one("#ai-form-provider", RadioSet)
        # 🔵 RadioSet.pressed_button.label の str() で provider 文字列を取り出す。
        pressed = radio.pressed_button
        if pressed is not None and pressed.id == "ai-form-radio-cloud":
            provider = "cloud"
        else:
            provider = "local"
        base_url = self.query_one("#ai-form-local-base-url", Input).value
        model = self.query_one("#ai-form-local-model", Input).value
        api_key = self.query_one("#ai-form-local-api-key", Input).value
        save_api_key = self.query_one("#ai-form-save-api-key", Checkbox).value
        return AIFormValues(
            provider=provider,
            local_base_url=base_url,
            local_model=model,
            local_api_key=api_key,
            save_api_key=bool(save_api_key),
            cloud_model=self._initial_ai_config.cloud.model,
        )

    def _set_save_enabled(self, enabled: bool) -> None:
        """🔵 Intent: #ai-form-save の disabled を切り替える。"""
        try:
            save_btn = self.query_one("#ai-form-save", Button)
        except Exception:
            return
        save_btn.disabled = not enabled

    def _on_form_changed(self) -> None:
        """🔵 Intent: 入力変更時のフック。Test 成功状態クリア + Save 再 disabled。"""
        self._test_ok_for_values = None
        self._set_save_enabled(False)

    # ------------------------------------------------------------------
    # AI フォーム イベントハンドラ (task 005)

    def on_input_changed(self, event: Input.Changed) -> None:
        """🔵 Intent: Input 値変更で _on_form_changed を呼ぶ。"""
        if event.input.id and event.input.id.startswith("ai-form-"):
            self._on_form_changed()

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        """🔵 Intent: RadioSet 選択変更で _on_form_changed を呼ぶ。"""
        if event.radio_set.id == "ai-form-provider":
            self._on_form_changed()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        """🔵 Intent: Checkbox 変更で _on_form_changed を呼ぶ。"""
        if event.checkbox.id == "ai-form-save-api-key":
            self._on_form_changed()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """🔵 Intent: Test / Save / Reset ボタンを id で分岐。

        本タスク (005) では skeleton のみ。実装はタスク 006 / 007。
        """
        bid = event.button.id
        if bid == "ai-form-test":
            self._on_test_pressed()
        elif bid == "ai-form-save":
            self._on_save_pressed()
        elif bid == "ai-form-reset":
            self._on_reset_pressed()

    # ------------------------------------------------------------------
    # Test ボタン押下 → 接続テスト worker (task 006)

    def _set_form_buttons_disabled(self, disabled: bool) -> None:
        """🔵 Intent: Test/Save/Reset ボタン群の disabled をまとめて切替える。"""
        for bid in ("ai-form-test", "ai-form-save", "ai-form-reset"):
            try:
                btn = self.query_one(f"#{bid}", Button)
            except Exception:
                continue
            btn.disabled = disabled

    def _set_status(self, text: str) -> None:
        """🔵 Intent: #ai-form-status の表示を差し替える。"""
        try:
            status = self.query_one("#ai-form-status", Static)
        except Exception:
            return
        status.update(text)

    def _on_test_pressed(self) -> None:
        """🔵 task 006: バリデーション → OK ならボタン disabled 化 + worker 起動。"""
        values = self._current_form_values()
        err = validate_ai_form(values)
        if err is not None:
            # 🔵 NFR-004: バリデーション失敗は Save 無効、status のみ更新。
            self._set_status(f"Test failed: {err}")
            self._test_ok_for_values = None
            self._set_save_enabled(False)
            return
        # 🔵 PRD §5.5: テスト中は全ボタン disabled、status を更新して worker 起動。
        self._set_form_buttons_disabled(True)
        self._set_status("テスト中...")
        self._test_ok_for_values = None
        self._run_connection_test(values)

    @work(thread=True, exclusive=True)
    def _run_connection_test(self, values: AIFormValues) -> None:
        """🔵 task 006: 接続テスト worker (provider 別)。

        結果は call_from_thread 経由で _apply_test_result に渡す。
        """
        try:
            result = run_connection_test(values)
        except Exception:  # noqa: BLE001
            # 🔵 NFR-004: 想定外例外も固定文言に整形。生メッセージは流さない。
            result = _TestResult(False, "unexpected error")
        self.app.call_from_thread(self._apply_test_result, values, result)

    def _apply_test_result(self, values: AIFormValues, result: _TestResult) -> None:
        """🔵 task 006: メインスレッドで接続テスト結果を反映する。"""
        # 🔵 ボタン群の再有効化 (Save は成功時のみ)。
        self._set_form_buttons_disabled(False)
        if result.ok:
            self._set_status(result.message)
            self._test_ok_for_values = astuple(values)
            self._set_save_enabled(True)
        else:
            self._set_status(f"Test failed: {result.message}")
            self._test_ok_for_values = None
            self._set_save_enabled(False)

    def _on_save_pressed(self) -> None:
        """🔵 task 007: Save ボタン押下。本体は help_screen_save_reset へ委譲。"""
        apply_save(self, AI_FORM_STATUS_INITIAL)

    def _on_reset_pressed(self) -> None:
        """🔵 task 007: Reset ボタン押下。本体は help_screen_save_reset へ委譲。"""
        apply_reset(self, AI_FORM_STATUS_INITIAL)
