# PRD: view/diffパネル履歴ナビゲーション機能

- **作成日**: 2026-04-28
- **ステータス**: Draft
- **優先度**: 高（すぐに必要）
- **対象プロジェクト**: aidd-fv
- **担当**: makotan@gmail.com

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv のTUI右ペインにある view/diff パネル（`FileViewPane`）に、ブラウザの「戻る／進む」相当のファイル閲覧履歴ナビゲーションを追加する。`TabbedContent` のヘッダ右端に「◀」「▶」ボタンを配置し、`Ctrl+[` / `Ctrl+]` のキーバインドでも同操作ができるようにする。直近最大50件の `(file_path, mode, cursor_line)` を保持し、当時の表示モード（view/diff）と表示行（カーソル位置）を復元する。永続化は不要。

### 背景と目的
ファイルツリーから複数ファイルを行き来して読む作業（差分レビュー・コードリーディング・関連箇所のクロスチェック）では、直前に見ていたファイルへ戻るためにツリーを再操作する必要があり、行位置やview/diffモードがリセットされてしまう。これがコンテキストスイッチコストとなり、レビューや読み解きの集中を阻害している。本機能は閲覧履歴を保持し当時の状態を復元することで、コンテキストを保ったままの行き来を可能にする。

### 期待される成果
- ファイル切替コストの削減（DirectoryTreeを再操作せず1キー/1クリックで戻れる）
- view/diff モードと閲覧行の自動復元による「読み返し作業」の継続性向上
- ブラウザライクな直感的UXによる学習コストの低さ

---

## 2. ユーザーストーリー

### US-1: 直前ファイルへの即時復帰
**As a** aidd-fv の利用者（ファイルを行き来して読むエンジニア）
**I want to** view/diff パネル上部の `◀` ボタンまたは `Ctrl+[` で直前に見ていたファイルへ即座に戻り、`▶` または `Ctrl+]` で進める
**So that** 関連ファイル間の往復で発生する DirectoryTree 再選択や行スクロールの手間を省き、コンテキストを保ったまま読み解きを続けられる

#### 受け入れ基準
- `◀` クリックまたは `Ctrl+[` で直前のファイルが表示される
- `▶` クリックまたは `Ctrl+]` で「戻る前」のファイルへ進める
- 戻り先ではモード（view/diff）と行位置が当時の状態に復元される
- 履歴がない端ではボタンが無効化されエラーが出ない

### US-2: View/Diff切替の履歴扱い
**As a** 利用者
**I want to** 同一ファイル内で view ↔ diff を切替えても、履歴が無駄に増えないこと
**So that** 「戻る」を押した時に意図したファイルへ戻れる

#### 受け入れ基準
- 同一ファイルで mode を切替えた場合、履歴の最後のエントリは新しい mode で上書きされる（新規エントリは追加しない）

### US-3: ブラウザ風 forward 破棄
**As a** 利用者
**I want to** 戻った状態で新しいファイルを開いた時、進む履歴が破棄されること
**So that** ブラウザと同じ直感で操作でき混乱しない

#### 受け入れ基準
- back スタックから戻った後、新規ファイルを開くと forward スタックは空になる

### US-4: worktree切替時のリセット
**As a** 利用者
**I want to** worktree を切替えたら履歴がクリアされること
**So that** 切替後に存在しないファイルへ戻ろうとして失敗しない

#### 受け入れ基準
- worktree 切替直後、`◀` `▶` ボタンは両方とも無効化される

---

## 3. 機能要件

### 3.1 MVP範囲（Phase 1）

| ID | 機能 | 説明 | 優先度 |
|---|---|---|---|
| F-1 | ◀ ▶ ボタン配置 | `FileViewPane` の `TabbedContent` ヘッダ右端に2つのアイコンボタンを配置 | 高 |
| F-2 | キーバインド | `Ctrl+[` で back、`Ctrl+]` で forward | 高 |
| F-3 | 履歴データモデル | `HistoryEntry(file_path, mode, cursor_line)` を最大50件のスタックで管理 | 高 |
| F-4 | 履歴記録 | ファイル切替・タブ切替前に現状を push、同一ファイルは上書き | 高 |
| F-5 | 状態復元 | 戻る/進む時にファイルロード+モード切替+カーソル位置復元 | 高 |
| F-6 | forward破棄 | 戻った状態で新規ファイル選択時に forward を破棄 | 高 |
| F-7 | worktree切替時クリア | worktreeリロード時に履歴をクリア | 中 |
| F-8 | ボタン有効/無効 | 履歴端ではボタンを disabled に | 中 |

### 3.2 除外機能（MVPでは扱わない）
- 履歴の永続化（プロセス終了で消失）
- 履歴の一覧表示UI（Recently Viewed パネル等）
- 履歴の検索/フィルタ
- DiffView 側の行ジャンプ復元（API制約のためPhase 2へ）
- マウスホイール戻る/進むボタン対応

### 3.3 Phase 2（将来拡張）
- DiffView 側の行ジャンプ復元（`tui_jump_navigation.py` 同等の実装をDiffViewにも適用）
- 履歴一覧ポップアップ（長押し or 別キーで表示）
- ホバーでの履歴ピーク（次に戻るファイル名のツールチップ表示）
- 履歴件数の設定可能化

---

## 4. 非機能要件

### 4.1 パフォーマンス
- 履歴 push/pop は O(1)（`collections.deque(maxlen=50)`）
- 50件規模の上書き検索は O(n) ながら知覚遅延ゼロ
- ファイル復元時のロード時間は既存 `FileViewPane.load_file` に従い差分なし

### 4.2 セキュリティ
- 永続化なし、外部送信なし
- 履歴は `Path` のみ保持し、ファイル内容は保持しない

### 4.3 可用性
- 履歴端到達時はボタン無効化、キー操作はノーオペ（エラー出力なし）
- 履歴中のファイルが消失していた場合は無視して次のエントリへ進む（または無操作にフォールバック）

### 4.4 保守性
- 履歴ロジックは `src/aidd_fv/commands/tui_file_history.py` に集約（`tui_pane_state.py` 同様のヘルパパターン）
- 単体テスト可能な純粋ロジック（UI非依存）に分離
- 型ヒント完備（戻り値含む）、Ruff準拠（line-length 88、double quote、import order I）

---

## 5. 技術仕様

### 5.1 アーキテクチャ

```
┌─────────────────────────────────────────────────────┐
│ TuiApp (tui_app.py)                                 │
│  - BINDINGS: ctrl+[ → action_history_back           │
│              ctrl+] → action_history_forward        │
│  - watch_current_path: 履歴 push のフック           │
│  - on_tabbed_content_tab_activated: モード上書き    │
│  - reload_after_worktree_switch: history.clear      │
│                                                     │
│       ▼ 委譲                                        │
│  ┌────────────────────────────────────────────┐    │
│  │ FileHistory (tui_file_history.py)           │    │
│  │  - back_stack: deque[HistoryEntry]          │    │
│  │  - forward_stack: list[HistoryEntry]        │    │
│  │  - push / go_back / go_forward / clear      │    │
│  │  - update_current (mode/cursor上書き)       │    │
│  │  - can_go_back / can_go_forward             │    │
│  └────────────────────────────────────────────┘    │
│                                                     │
│       ▼ UI                                          │
│  ┌────────────────────────────────────────────┐    │
│  │ FileViewPane (widgets/file_view_pane.py)    │    │
│  │  - Container                                │    │
│  │    - Horizontal (header)                    │    │
│  │      - TabbedContent (View/Diff)            │    │
│  │      - Container.history-buttons            │    │
│  │        - Button("◀", id="history-back")     │    │
│  │        - Button("▶", id="history-forward")  │    │
│  └────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

### 5.2 データモデル

`src/aidd_fv/commands/tui_file_history.py`

```python
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ViewMode = Literal["view", "diff"]

MAX_HISTORY = 50


@dataclass(frozen=True)
class HistoryEntry:
    """1件分のファイル閲覧履歴。"""

    file_path: Path
    mode: ViewMode
    cursor_line: int  # 0-origin


class FileHistory:
    """ブラウザライクな back/forward スタック。"""

    def __init__(self, max_size: int = MAX_HISTORY) -> None:
        self._max_size: int = max_size
        self._back: deque[HistoryEntry] = deque(maxlen=max_size)
        self._forward: list[HistoryEntry] = []

    # --- mutation ---
    def push(self, entry: HistoryEntry) -> None:
        """新規ファイルを開いた時に呼ぶ。同一ファイルなら上書き、forward は破棄。"""
        ...

    def update_current(self, mode: ViewMode, cursor_line: int) -> None:
        """現在エントリ(back末尾)の mode/cursor を上書き。タブ切替/カーソル移動で呼ぶ。"""
        ...

    def go_back(self, current: HistoryEntry) -> HistoryEntry | None:
        """1つ戻る。current は forward に積んでから back末尾を返す。"""
        ...

    def go_forward(self, current: HistoryEntry) -> HistoryEntry | None:
        """1つ進む。current は back に積んでから forward末尾を返す。"""
        ...

    def clear(self) -> None:
        """全履歴を破棄。worktree切替時に呼ぶ。"""
        ...

    # --- query ---
    @property
    def can_go_back(self) -> bool: ...

    @property
    def can_go_forward(self) -> bool: ...

    def __len__(self) -> int:
        return len(self._back) + len(self._forward)
```

### 5.3 API/関数設計

#### 5.3.1 `FileHistory` メソッド仕様

| メソッド | 入力 | 出力 | 振る舞い |
|---|---|---|---|
| `push(entry)` | `HistoryEntry` | `None` | back末尾と同じfile_pathなら上書き、違えば追加。`forward` を空にする。 |
| `update_current(mode, cursor_line)` | `ViewMode, int` | `None` | back末尾エントリを `dataclasses.replace` で上書き。空なら何もしない。 |
| `go_back(current)` | `HistoryEntry`（現在の状態） | `HistoryEntry \| None` | back末尾を pop して返す。current を forward に push。空なら None。 |
| `go_forward(current)` | `HistoryEntry` | `HistoryEntry \| None` | forward末尾を pop して返す。current を back に push（maxlen制約あり）。空なら None。 |
| `clear()` | - | `None` | 両スタックを空にする。 |
| `can_go_back` | - | `bool` | `len(back) >= 1`（current を持っているので2件以上で戻れる仕様の場合は要確認、実装方針: backに「現在」は積まない、backは「過去のみ」） |
| `can_go_forward` | - | `bool` | `len(forward) >= 1` |

> **設計メモ**: 「現在のファイル」は `TuiApp.current_path` などApp側で保持し、`FileHistory` の back スタックには「過去のもの」のみ積む方式を採用する。これにより `go_back` 時に App 側から現在のスナップショットを引数で渡せばよく、責務が明快になる。

#### 5.3.2 TuiApp 側のフック

```python
# tui_app.py
from aidd_fv.commands.tui_file_history import FileHistory, HistoryEntry

class TuiApp(App):
    BINDINGS = [
        # ...既存
        Binding("ctrl+left_square_bracket", "history_back", "戻る", show=False),
        Binding("ctrl+right_square_bracket", "history_forward", "進む", show=False),
    ]

    def __init__(self, ...) -> None:
        super().__init__(...)
        self._file_history: FileHistory = FileHistory()
        self._navigating: bool = False  # 履歴ナビゲーション中フラグ

    def watch_current_path(self, old: Path | None, new: Path | None) -> None:
        if old is not None and not self._navigating:
            entry = self._snapshot_entry(old)
            self._file_history.push(entry)
        # 既存処理（ファイルロード等）
        ...
        self._refresh_history_buttons()

    def on_tabbed_content_tab_activated(self, event) -> None:
        # 既存処理に加えて
        if not self._navigating:
            mode = "view" if event.tab.id == "tab-view" else "diff"
            cursor_line = self._current_cursor_line()
            self._file_history.update_current(mode, cursor_line)

    def action_history_back(self) -> None:
        if not self._file_history.can_go_back:
            return
        current = self._snapshot_entry(self.current_path)
        target = self._file_history.go_back(current)
        if target is not None:
            self._navigate_to(target)

    def action_history_forward(self) -> None: ...

    def _snapshot_entry(self, path: Path) -> HistoryEntry: ...
    def _navigate_to(self, entry: HistoryEntry) -> None:
        self._navigating = True
        try:
            self.current_path = entry.file_path
            # タブ切替
            tabs = self.query_one(TabbedContent)
            tabs.active = "tab-view" if entry.mode == "view" else "tab-diff"
            # カーソル復元
            text_area = self.query_one(AnnotatedTextArea)
            text_area.cursor_location = (entry.cursor_line, 0)
            text_area.scroll_cursor_visible()
        finally:
            self._navigating = False
        self._refresh_history_buttons()

    def _refresh_history_buttons(self) -> None:
        pane = self.query_one(FileViewPane)
        pane.set_history_buttons_enabled(
            back=self._file_history.can_go_back,
            forward=self._file_history.can_go_forward,
        )
```

#### 5.3.3 worktree切替フック
`src/aidd_fv/commands/tui_worktree_switch.py` の既存リロード処理から `app._file_history.clear()` を呼ぶ。直接アクセスを避けるため `TuiApp` に `reset_history()` 公開メソッドを設ける。

### 5.4 UI/UX設計

#### 5.4.1 レイアウト
`FileViewPane` を以下のように改修：

```python
# widgets/file_view_pane.py（疑似コード）
def compose(self) -> ComposeResult:
    with Container(id="file-view-root"):
        with Horizontal(id="file-view-header"):
            yield TabbedContent(initial="tab-view", id="file-tabs"):
                # 既存の TabPane 群
                ...
            with Container(id="history-buttons"):
                yield Button("◀", id="history-back", disabled=True)
                yield Button("▶", id="history-forward", disabled=True)
```

> **注意**: Textual の `TabbedContent` はヘッダとボディが一体化しているため、外側 Horizontal で並列にすると tab ヘッダ全体の右に並ぶ形になる。tcss で `TabbedContent { width: 1fr; }` と `#history-buttons { width: auto; }` を指定して右寄せ。

#### 5.4.2 tcss スニペット例
`src/aidd_fv/commands/tui_app.tcss` に以下を追加：

```css
#file-view-header {
    height: 3;          /* タブヘッダの高さに合わせる */
    width: 100%;
}

#file-view-header > TabbedContent {
    width: 1fr;
}

#history-buttons {
    width: auto;
    height: 3;
    layout: horizontal;
    align: right middle;
    padding: 0 1;
}

#history-buttons > Button {
    min-width: 3;
    width: 3;
    height: 1;
    margin: 0 0 0 1;
    border: none;
}

#history-buttons > Button:disabled {
    color: $text-disabled;
}
```

#### 5.4.3 入力モードとキーバインドの競合対策
- `AnnotatedTextArea` がフォーカス中に `Ctrl+[` を消費するか実装時に確認
- 必要に応じて `Binding(..., priority=True)` を使い App レベルで先取り
- どうしても競合する場合は代替キー（例：`alt+left` / `alt+right`）も併設

### 5.5 ボタンイベント
```python
@on(Button.Pressed, "#history-back")
def _on_history_back(self) -> None:
    self.action_history_back()

@on(Button.Pressed, "#history-forward")
def _on_history_forward(self) -> None:
    self.action_history_forward()
```

---

## 6. 実装計画

### 6.1 タスク分解

| # | タスク | 内容 | 見積もり | 依存 | 該当ファイル |
|---|---|---|---|---|---|
| T-01 | データモデル実装 | `HistoryEntry` dataclass, `FileHistory` クラスのpush/go_back/go_forward/update_current/clear/can_*実装 | 0.5d | なし | `src/aidd_fv/commands/tui_file_history.py`（新規） |
| T-02 | 単体テスト | T-01 のユースケース網羅（push/上書き/上限/forward破棄/端到達/clear） | 0.5d | T-01 | `tests/test_tui_file_history.py`（新規） |
| T-03 | FileViewPane レイアウト改修 | Horizontal + TabbedContent + history-buttons Container 化、`set_history_buttons_enabled()` 実装 | 0.5d | なし | `src/aidd_fv/commands/widgets/file_view_pane.py` |
| T-04 | tcss スタイル | 5.4.2 のスニペット追加・既存スタイルとの干渉確認 | 0.25d | T-03 | `src/aidd_fv/commands/tui_app.tcss` |
| T-05 | TuiApp 統合 | `_file_history`/`_navigating` 保持、watch_current_path/on_tabbed_content_tab_activated にフック追加、`action_history_back`/`forward`、`_navigate_to`、`_refresh_history_buttons` 実装 | 1d | T-01, T-03 | `src/aidd_fv/commands/tui_app.py` |
| T-06 | キーバインド追加 | `BINDINGS` に `ctrl+[` `ctrl+]` 追加、競合時はpriority/代替キー検討 | 0.25d | T-05 | `src/aidd_fv/commands/tui_app.py` |
| T-07 | worktree切替時クリア | リロードフックから `reset_history()` を呼ぶ | 0.25d | T-05 | `src/aidd_fv/commands/tui_worktree_switch.py`, `src/aidd_fv/commands/tui_app.py` |
| T-08 | 統合テスト | pilot経由でファイル選択→ボタン押下→復元 / キー操作 / worktree切替後クリア 検証 | 0.75d | T-05, T-06, T-07 | `tests/test_tui_history_navigation.py`（新規） |
| T-09 | help 画面更新 | キーバインドをヘルプに記載 | 0.25d | T-06 | `src/aidd_fv/commands/widgets/help_screen.py`, `tests/test_help_screen.py` |
| T-10 | ドキュメント更新 | README/docs に機能追記（必要なら） | 0.25d | 全部 | `README.md`, `docs/dev/context.md` |

**合計見積もり**: 約 4.5 人日

### 6.2 フェーズ
- **Phase 1（MVP）**: T-01〜T-09。本PRDの目的を満たす実装。
- **Phase 2（将来）**: DiffView 行ジャンプ、履歴一覧、件数設定。別PRDで扱う。

### 6.3 依存関係グラフ
```
T-01 ──► T-02
   └────► T-05 ──► T-06 ──► T-08
                 └► T-07 ──┘
                 └► T-09
T-03 ──► T-04
   └──► T-05
T-08 ──► T-10（任意）
```

---

## 7. テスト戦略

### 7.1 単体テスト（`tests/test_tui_file_history.py`）

| ケース | 期待動作 |
|---|---|
| `push` 1件 | `can_go_back == True`、`can_go_forward == False` |
| 同一ファイルの mode/cursor 変更で `update_current` | エントリ件数は増えない、最後のエントリが更新される |
| 異なるファイルを連続push | back に積まれる、forwardは空のまま |
| 51件目push | 最古がdropされ50件保持 |
| `go_back` で取り出し→新規push | forward が空になる（forward破棄） |
| `go_back`→`go_forward` | 元の位置に戻る |
| 端到達 `go_back` | None を返す |
| `clear()` | back/forward両方空、can_go_back/forward 共に False |
| `update_current` （back空時） | エラーなく no-op |

### 7.2 統合テスト（`tests/test_tui_history_navigation.py`）

`textual.pilot` を用いて：

- ファイルA選択→ファイルB選択→`Ctrl+[` で A の view モードと当時のカーソル行に戻る
- A→B→Cの順に開いた後 `Ctrl+[`×2 で A、`Ctrl+]` で B
- ファイルA(view)→A(diffタブ)→B → 戻ると Aのdiffモードで復元（mode上書き確認）
- ◀ ▶ ボタンクリックでも同等の動作
- 履歴端でボタンが disabled 表示
- worktree切替後、◀ ▶ ボタンが両方disabled

### 7.3 E2Eテスト（任意）
- 既存の TUI スモークテストにキーバインドの存在チェックを追加

### 7.4 エッジケース

| ケース | 期待動作 |
|---|---|
| 履歴中のファイルが削除されている | `load_file` 失敗時はそのエントリをスキップしユーザに通知（typer.echoではなくTUI内notification）、または無操作 |
| カーソル行がファイル行数を超える（編集で短くなった） | 末尾行にクランプ |
| 同一ファイル連打（A→A） | 同じpathなので上書き、エントリは増えない |
| AnnotatedTextArea が編集モード中の `Ctrl+[` | priority bind で App 側に流す or 代替キー使用 |
| 起動直後の `Ctrl+[` | 履歴空のため無操作、ボタンdisabled |

---

## 8. リスクと対策

### 8.1 技術的リスク

| ID | リスク | 影響度 | 発生確率 | 対策 |
|---|---|---|---|---|
| R-T1 | テキスト入力中の `Ctrl+[` 競合 | 中 | 中 | 実装時に `AnnotatedTextArea` のキー処理を検証。必要なら `Binding(priority=True)` または代替キー（`alt+left`/`alt+right`）併設 |
| R-T2 | DiffView の行復元APIが無い | 低 | 高 | MVPは行0復元（既存挙動）に留め、Phase 2で `tui_jump_navigation` 流の実装を追加 |
| R-T3 | TabbedContent ヘッダのレイアウト崩れ | 中 | 中 | tcss調整＋ビジュアル回帰テスト（pilotでスクリーン文字列をsnapshot） |
| R-T4 | ナビゲーション中の二重push | 中 | 中 | `_navigating` フラグで `watch_current_path` 内のpushを抑止 |
| R-T5 | 削除済みファイルへの戻り | 低 | 中 | `load_file` 失敗時はnotification表示し当該エントリをスキップ |

### 8.2 ビジネスリスク

| ID | リスク | 対策 |
|---|---|---|
| R-B1 | 機能が使われない | キーバインドをhelp画面に明記、READMEに使用例追加 |
| R-B2 | 履歴永続化要望が後で出る | YAGNI。要望が固まった時点でPhase 2/3として再評価 |

---

## 9. 依存関係と前提条件

### 9.1 依存ライブラリ
- **既存のみで実装可能**: Textual（TabbedContent / Button / Container / Horizontal）、`collections.deque`、`dataclasses`
- 新規依存追加は不要（`uv add` 不要）

### 9.2 前提条件
- 既存の `FileViewPane` の `TabbedContent` 構造（View/Diff の2タブ）が維持されること
- `AnnotatedTextArea.cursor_location = (row, col)` API の継続提供
- `tui_worktree_switch` のリロードフックが拡張可能であること

### 9.3 影響範囲
- 修正: `widgets/file_view_pane.py`, `tui_app.py`, `tui_app.tcss`, `tui_worktree_switch.py`, `widgets/help_screen.py`
- 新規: `tui_file_history.py`, `tests/test_tui_file_history.py`, `tests/test_tui_history_navigation.py`

---

## 10. 成功の指標（KPI）

| 指標 | 計測方法 | 目標 |
|---|---|---|
| 単体テストカバレッジ | `tui_file_history.py` の line coverage | ≥ 95% |
| 統合テスト本数 | `tests/test_tui_history_navigation.py` のテスト数 | ≥ 6 |
| 既存テスト破壊ゼロ | `uv run pytest` | すべてpass |
| Lint/Format違反ゼロ | `uv run ruff check . && uv run ruff format --check .` | エラーなし |
| 体感応答時間 | キー押下から表示完了まで | < 100ms（既存ロード時間相当） |
| 機能リコール | 利用者がキーバインドを覚えやすいか（自己評価） | help画面参照1回で記憶 |

---

## 11. リリース計画

### 11.1 マイルストーン
| 日付 | マイルストーン |
|---|---|
| 2026-04-28 | PRD承認・実装計画確定 |
| 2026-04-29 | T-01, T-02 完了（データモデル＋単体テスト） |
| 2026-04-30 | T-03〜T-07 完了（UI/統合） |
| 2026-05-01 | T-08, T-09 完了（統合テスト＋ヘルプ） |
| 2026-05-02 | レビュー・ドキュメント反映、main へマージ |

### 11.2 段階的ロールアウト
- 単一CLIツールのため段階リリースは不要。main マージ＝即時利用可能。

### 11.3 ロールバック計画
- 機能トグルは設けない（影響範囲が局所的でテスト網羅されているため）
- 問題発生時は revert commit 1本で戻せる粒度を維持（FileHistory モジュール独立化、TuiAppへのフックは差分最小）

---

## 12. 関連ドキュメント

- [セッションインデックス](./index.md)
- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)

### 関連ソースコード
- `src/aidd_fv/commands/widgets/file_view_pane.py` - UI追加先
- `src/aidd_fv/commands/tui_app.py` - オーケストレーション
- `src/aidd_fv/commands/tui_jump_navigation.py` - カーソル復元リファレンス
- `src/aidd_fv/commands/tui_pane_state.py` - ヘルパモジュールパターン
- `src/aidd_fv/commands/tui_worktree_switch.py` - 履歴クリアフック
- `src/aidd_fv/commands/widgets/annotated_text_area.py` - cursor_location API
- `src/aidd_fv/commands/tui_app.tcss` - スタイル定義

---

## 13. 承認

| 役割 | 担当 | 承認日 | 署名 |
|---|---|---|---|
| プロダクトオーナー | makotan | - | - |
| 技術リード | makotan | - | - |
| 開発担当 | makotan | - | - |
| QA担当 | （兼任） | - | - |

---

## 14. 変更履歴

| 日付 | バージョン | 変更内容 | 担当 |
|---|---|---|---|
| 2026-04-28 | 0.1 | 初版作成（Draft） | Claude Code |
