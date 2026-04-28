"""SearchController: auto-search-on-select の検索フロー制御。

🔵 PRD F2/F3/F4/F8: AnnotatedTextArea から TextSelected / SelectionCleared を
受け取り、以下を司る:

- 250ms debounce (`set_timer` でタイマーを保持しつつ新規入力でリセット)
- キーワード正規化 (strip / 2 文字未満 / 空白文字を含むものを弾く)
- 同一キーワード連続入力の skip (casefold 比較)
- 排他 worker (exclusive=True, group="search") による進行中検索の自動キャンセル
- 検索完了時に `enter_search_mode(result)` / 解除時に `exit_search_mode()` を呼ぶ

`enter_search_mode` / `exit_search_mode` の右ペイン Vertical mount/remove は
009 (right-pane-swap) で実装する。本タスクでは状態フラグ反映 + 結果保持の骨組みのみ。

`SearchController` は `App` を介して timer / worker を駆動する純粋なコントローラ
であり、自身は `DOMNode` ではない。`@work` デコレータは self が `DOMNode` で
あることを要求するため使用せず、`app.run_worker(coro, group, exclusive)` を
直接呼ぶことで等価な exclusive group キャンセルを得る。
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from textual.app import App
from textual.containers import Vertical
from textual.timer import Timer

from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from aidd_fv.services.search_service import (
    SearchQuery,
    SearchResult,
    SearchService,
)

if TYPE_CHECKING:
    from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel


class SearchController:
    """🔵 PRD §5.3 検索フロー制御コントローラ。

    内部状態:
        _last_keyword: 同一キーワード連続 skip 用 (casefold 済み)
        _debounce_timer: 250ms debounce タイマー (新規入力で stop+再生成)
        _pending_keyword: debounce 待機中のキーワード (発火時に worker へ渡す)
        _active: 検索モード中フラグ (009 で右ペイン差し替え判定に使う)
        _latest_result: 直近検索結果 (009 で SearchResultPanel.update に渡す)
    """

    DEBOUNCE_MS: int = 250
    MIN_KEYWORD_LEN: int = 2

    def __init__(
        self,
        app: App,
        service: SearchService,
        root: Path,
        *,
        git_panel_factory: Callable[[], GitInfoPanel] | None = None,
    ) -> None:
        # 🔵 Intent: app は timer / worker 駆動用、service は検索実体、root は
        # SearchQuery 構築用。SearchService の private `_root` には依存しない。
        # git_panel_factory: 009 で exit_search_mode 時に GitInfoPanel を再生成
        # するための factory。011 で TuiApp が `lambda: GitInfoPanel(git=..., cwd=...)`
        # を渡す。None の場合は #git を復元せず、#search-result の remove のみ行う
        # フェイルセーフ動作にする。
        self._app: App = app
        self._service: SearchService = service
        self._root: Path = root
        self._git_panel_factory: Callable[[], GitInfoPanel] | None = git_panel_factory

        self._last_keyword: str | None = None
        self._debounce_timer: Timer | None = None
        self._pending_keyword: str | None = None
        self._active: bool = False
        self._latest_result: SearchResult | None = None

    # ------------------------------------------------------------------
    # 公開 API: AnnotatedTextArea からのイベント受信口

    def on_text_selected(self, raw_keyword: str) -> None:
        """🔵 PRD F2/F3: 選択テキスト変化を受けて debounce タイマーを再開する。

        - 正規化に失敗 (短すぎ / 空白含む) したキーワードは何もしない。
        - 直近検索キーワードと一致する場合 (casefold) は skip。
        - 既存タイマーは stop して破棄し、最新キーワードで再セット。
        """
        keyword = self._normalize(raw_keyword)
        if keyword is None:
            return
        folded = keyword.casefold()
        if self._last_keyword is not None and folded == self._last_keyword:
            return
        # 🔵 Intent: 既存タイマーをリセットして最新入力でのみ発火させる。
        if self._debounce_timer is not None:
            self._debounce_timer.stop()
            self._debounce_timer = None
        self._pending_keyword = keyword
        self._debounce_timer = self._app.set_timer(
            self.DEBOUNCE_MS / 1000.0,
            self._on_debounce_fire,
        )

    def on_selection_cleared(self) -> None:
        """🔵 PRD F2: 選択解除 / クリックで検索モードから抜ける。

        - 進行中の debounce タイマーを停止
        - 進行中検索 (exclusive group="search") を全 cancel
        - exit_search_mode() で右ペインを通常モードへ戻す
        """
        if self._debounce_timer is not None:
            self._debounce_timer.stop()
            self._debounce_timer = None
        self._pending_keyword = None
        self._last_keyword = None
        # 🔵 Intent: app.workers.cancel_group は (node, group) で特定する。
        # 本コントローラの worker は run_worker(self._app, ...) で起こされるため
        # node=self._app と一致する。
        try:
            self._app.workers.cancel_group(self._app, "search")
        except Exception:
            # 🟡 Intent: 未起動時など workers 未初期化でも安全に no-op。
            pass
        self.exit_search_mode()

    # ------------------------------------------------------------------
    # 検索モード切替 (009 で実体化 / 本タスクでは骨組みのみ)

    def enter_search_mode(self, result: SearchResult) -> None:
        """🔵 Intent: PRD §5.1 #git ⇄ #search-result swap (検索モード入口)。

        - 既に #search-result がマウント済みなら `update(result)` のみ。
        - 初回は: 1) SearchResultPanel 生成 → 2) `#right` に `before=#ai` で
          mount → 3) update(result) → 4) 旧 #git を blur 退避後 remove。
          順序を守ることで AI ペインの上に空白行が一瞬出るのを最小化する。
        - `#right` の display 状態 (toggle 非表示中) は触らない。
        """
        self._latest_result = result
        self._active = True

        # 既にパネルが居れば update のみ
        existing = self._query_search_panel()
        if existing is not None:
            existing.update(result)
            return

        right = self._query_right()
        if right is None:
            # 🟡 #right が無い (compose 前 / 別 App) では何もしない
            return

        ai = self._query_ai()
        new_panel = SearchResultPanel(root=self._root)
        # 1) mount(before=#ai) → 末尾に AI パネルがある通常レイアウト
        # 2) #ai が無いケースは末尾に追加 (フェイルセーフ)
        if ai is not None:
            right.mount(new_panel, before=ai)
        else:
            right.mount(new_panel)
        # 3) update を反映 (mount 直後に compose が走る)
        new_panel.update(result)
        # 4) 旧 #git を退避 + remove (focus が乗っていれば外す)
        old_git = self._query_git()
        if old_git is not None:
            self._safely_blur(old_git)
            old_git.remove()

    def exit_search_mode(self) -> None:
        """🔵 Intent: PRD §5.1 #search-result → #git 復元 (検索モード出口)。

        - _active=False かつ #search-result が居なければ noop。
        - factory がある場合: 1) 新 #git を生成 → 2) mount(before=#ai)
          → 3) #search-result を blur 退避後 remove。
        - factory が None の場合は #search-result の remove のみ行う。
        """
        if not self._active and self._query_search_panel() is None:
            # 状態とDOMが共に無 → 完全な noop
            self._latest_result = None
            return

        self._active = False
        self._latest_result = None

        old_panel = self._query_search_panel()
        if old_panel is None:
            # 念のため: #search-result が無ければ何もしない
            return

        right = self._query_right()
        if right is None:
            return

        if self._git_panel_factory is not None:
            ai = self._query_ai()
            new_git = self._git_panel_factory()
            if ai is not None:
                right.mount(new_git, before=ai)
            else:
                right.mount(new_git)

        # 旧 #search-result を退避 + remove (focus が乗っていれば外す)
        self._safely_blur(old_panel)
        old_panel.remove()

    # ------------------------------------------------------------------
    # 内部: DOM 取得 (NoMatches 等を全て握り潰す)

    def _query_right(self) -> Vertical | None:
        try:
            return self._app.query_one("#right", Vertical)
        except Exception:
            return None

    def _query_ai(self):  # type: ignore[no-untyped-def]
        # 🟡 #ai は AIChatPanel または互換 Static (テスト)。型は緩く返す。
        try:
            return self._app.query_one("#ai")
        except Exception:
            return None

    def _query_git(self):  # type: ignore[no-untyped-def]
        try:
            return self._app.query_one("#git")
        except Exception:
            return None

    def _query_search_panel(self) -> SearchResultPanel | None:
        try:
            return self._app.query_one("#search-result", SearchResultPanel)
        except Exception:
            return None

    def _safely_blur(self, widget) -> None:  # type: ignore[no-untyped-def]
        # 🔵 Intent: focus が widget またはその子孫にあるなら退避する。
        focused = getattr(self._app, "focused", None)
        if focused is None:
            return
        try:
            if focused is widget or widget in focused.ancestors:
                self._app.set_focus(None)
        except Exception:
            # 🟡 ancestors アクセス失敗時も安全に noop
            pass

    # ------------------------------------------------------------------
    # 純粋関数: キーワード正規化

    @classmethod
    def _normalize(cls, raw: str) -> str | None:
        """🔵 PRD F2: strip 後 2 文字以上 / 空白文字を含まないキーワードのみ受理。

        - 半角空白 / 全角空白 / タブ / 改行はすべて Python の `\\s` (Unicode 既定)
          で検出され、含む場合は None を返す。
        - 戻り値は内部比較 (casefold) の前段。casefold は呼び出し側で行う。
        """
        s = raw.strip()
        if len(s) < cls.MIN_KEYWORD_LEN:
            return None
        if re.search(r"\s", s):
            return None
        return s

    # ------------------------------------------------------------------
    # 内部: debounce 発火 → worker 起動

    def _on_debounce_fire(self) -> None:
        """🔵 set_timer のコールバック。pending キーワードで worker を起こす。"""
        keyword = self._pending_keyword
        if keyword is None:
            return
        self._pending_keyword = None
        self._debounce_timer = None
        self._last_keyword = keyword.casefold()
        # 🔵 Intent: SearchController は DOMNode ではないため @work は使えない。
        # app.run_worker で同等の exclusive group を付ける。
        self._app.run_worker(
            self._run_search(keyword),
            group="search",
            exclusive=True,
            exit_on_error=False,
            description=f"search:{keyword}",
        )

    async def _run_search(self, keyword: str) -> None:
        """🔵 PRD F8: SearchService.search を await し結果を enter_search_mode に流す。

        CancelledError は run_worker フレームワークが握るため再 raise でよい。
        想定外例外は exit_on_error=False で worker 内に閉じ込め、UI は静かに
        前モードのまま (009 の右ペイン差し替えは行われない)。
        """
        query = SearchQuery(keyword=keyword, root=self._root)
        result = await self._service.search(query)
        self.enter_search_mode(result)
