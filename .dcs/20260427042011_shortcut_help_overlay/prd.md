# PRD: ショートカットヘルプオーバーレイ

**作成日**: 2026-04-27
**最終更新**: 2026-04-27
**ステータス**: Draft
**優先度**: 高

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要

aidd-fv の Textual TUI に「ショートカットヘルプオーバーレイ」を追加する。グローバル `?` キーで画面中央に幅80% / 高さ80%のモーダル（`HelpScreen(ModalScreen[None])`）を開き、現在登録されている全 BINDINGS を「Global / 現在ペイン / その他ペイン」の3セクションで一覧表示する。`esc` で閉じる。将来の Config タブ追加に備え、`TabbedContent` を採用しタブ1つ（"Shortcuts"）から開始する。

### 背景と目的

- 現状、`DiffView` の `s` / `i` / `1` / `2` / `3` のような便利なキーバインドは全て `show=False` で、Textual 標準 Footer に表示されないため、初見のユーザーが発見できない。
- これらの「隠れた」キーをユーザーが発見・参照するための共通インターフェースが必要。
- 今後 BINDINGS が増えても自動的に反映され、手動メンテ不要な仕組みにする。

### 期待される成果

- TUI 操作の学習コストを大幅に下げる（特に `show=False` バインドの可視化）。
- BINDINGS 追加時にヘルプ画面側を更新せずとも自動列挙される、保守性の高い実装。
- `TabbedContent` を初期から採用しておくことで、将来の Config タブ追加が単純な追記で済む。

---

## 2. ユーザーストーリー

- **As a** aidd-fv の利用者
  **I want to** `?` を押してショートカット一覧を一目で確認したい
  **So that** 覚えていない・初見の機能でもキーバインドを発見・参照できる

- **As a** aidd-fv の利用者
  **I want to** いま開いているペインで使えるキーが何かをすぐ知りたい
  **So that** 画面文脈ごとの操作を素早く見つけられる

- **As a** aidd-fv の利用者
  **I want to** Footer に出ない隠しキー（`show=False`）も一覧で見えるようにしてほしい
  **So that** UI を汚さずに高度な操作を発見できる

- **As a** aidd-fv の開発者
  **I want to** 新しい BINDINGS を追加しただけでヘルプにも自動反映してほしい
  **So that** ヘルプとコードの不整合を気にせず機能追加できる

---

## 3. 機能要件

### 3.1 MVP

#### 必須機能

| ID | 機能 | 詳細 |
|----|------|------|
| F-01 | `?` で開く | `TuiApp.BINDINGS` に `Binding("?", "show_help", "Help")` を追加し、`action_show_help()` で `self.push_screen(HelpScreen())`。 |
| F-02 | `esc` で閉じる | `HelpScreen.BINDINGS` に `("escape", "dismiss", "Close")`。 |
| F-03 | 80% × 80% モーダル | 中央に配置されたオーバーレイ。背景は半透明風（Textual の標準 dim 効果）。 |
| F-04 | 3セクション表示 | 上から「Global」「現在ペイン: tree/view/right」「その他」の順。各セクション見出し付き。 |
| F-05 | ペイン判定 | `App.focused` の祖先を辿り、最初に id ∈ {"tree","view","right"} のノードを「現在ペイン」とする。 |
| F-06 | Splitter フォーカス時のフォールバック | 「現在ペイン: なし」 → Global と Other（=全ペイン分）のみ表示。 |
| F-07 | `show=False` の表示 | 表示する。「隠し」バッジ（角括弧表示など）で視覚的に区別。 |
| F-08 | 表示メタ情報 | キー + 説明 + 隠しバッジのみ。アクション名は表示しない。 |
| F-09 | TabbedContent 構造 | タブ1つ（"Shortcuts"）から開始。将来 "Config" タブ追加可能な構造。 |
| F-10 | 動的列挙 | クラス属性 `BINDINGS` を実行時に走査するため、新規バインド追加時に自動反映。 |

#### 除外機能（今回スコープ外）

- Config タブの実装（タブ追加用のガワだけ用意し、中身は後回し）。
- `AICommandPalette` 等、独立した `ModalScreen` 内の BINDINGS 表示。
- ショートカットの編集・カスタマイズ機能。
- 検索・フィルタリング機能（タブ1つ＋3セクションで十分視認可能なため）。
- ヘルプ内からの直接アクション実行。

### 3.2 フェーズ2以降（Config タブ）

- 新規タブ "Config" を `TabbedContent` に追加するだけで済む構造とする。
- Config タブ自体の機能（設定表示・編集）は別 PRD で扱う。

---

## 4. 非機能要件

### 4.1 パフォーマンス

- ヘルプ表示は即時（押下から描画まで体感 < 50ms）。
- BINDINGS の列挙は O(N)（N = ウィジェット数）で完結。

### 4.2 保守性

- BINDINGS の列挙はクラス属性走査で行い、ハードコードしない。
- ペイン判定は id 文字列定数 `("tree", "view", "right")` を1箇所に集約。
- CSS は既存 `tui_app.tcss` に追記する（**採用案**: 単一ファイル管理を維持）。

### 4.3 互換性

- Textual のバージョンに依存する API（`BINDINGS`、`Binding`、`ModalScreen`、`TabbedContent`、`App.focused`、`Widget.ancestors`）は現行プロジェクトでの使用実績ありの範囲のみ使用。
- ターミナル幅・高さに対する相対計算（`80%`）で多様な端末サイズに対応。

---

## 5. 技術仕様

### 5.1 アーキテクチャ概要

```
[ユーザー押下: ?]
        │
        ▼
TuiApp.action_show_help()
        │
        │  push_screen
        ▼
HelpScreen(ModalScreen[None])
        │
        │ on_mount で BINDINGS 集約
        ▼
┌──────────────────────────────────────────┐
│ TabbedContent                            │
│ ├── Tab "Shortcuts"                      │
│ │   ├── Section: Global                  │
│ │   ├── Section: Current pane (tree/...) │
│ │   └── Section: Other                   │
│ └── (将来) Tab "Config"                   │
└──────────────────────────────────────────┘
        │
        │ esc
        ▼
HelpScreen.dismiss()
```

ペイン判定の祖先探索:

```
App.focused
  ↑ parent
  ↑ parent
  ↑ ...   ← 最初に id in {"tree","view","right"} を見つけたら現在ペイン
  ↑ Splitter (id="splitter-left" / "splitter-right")  → 該当なし → fallback
```

### 5.2 HelpScreen クラス設計

ファイル: `src/aidd_fv/commands/widgets/help_screen.py`

```python
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Label, Static, TabbedContent, TabPane

PANE_IDS: tuple[str, ...] = ("tree", "view", "right")


class HelpScreen(ModalScreen[None]):
    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
    ]

    DEFAULT_CSS = ""  # 実体は tui_app.tcss に集約

    def compose(self) -> ComposeResult:
        with TabbedContent(id="help-tabs"):
            with TabPane("Shortcuts", id="help-tab-shortcuts"):
                yield VerticalScroll(id="help-shortcuts-body")

    def on_mount(self) -> None:
        body = self.query_one("#help-shortcuts-body", VerticalScroll)
        sections = self._collect_sections()
        for title, rows in sections:
            body.mount(Static(f"## {title}", classes="help-section-heading"))
            if not rows:
                body.mount(Label("(なし)", classes="help-empty"))
                continue
            for key, desc, hidden in rows:
                badge = "  [隠し]" if hidden else ""
                body.mount(
                    Label(f"  {key:<10}  {desc}{badge}", classes="help-row")
                )

    # --- 集約ロジックは 5.3 を参照 ---
    def _collect_sections(self) -> list[tuple[str, list[tuple[str, str, bool]]]]:
        ...
```

戻り値: `[("Global", rows), ("Current pane: view", rows), ("Other", rows)]` のような順序。
`rows` は `(key, description, hidden)` のタプルリスト。

### 5.3 BINDINGS 集約アルゴリズム

```python
def _resolve_current_pane(app) -> Widget | None:
    """フォーカス widget の祖先を辿り、最初に id ∈ PANE_IDS の widget を返す。"""
    focused = app.focused
    if focused is None:
        return None
    for node in (focused, *focused.ancestors):
        if getattr(node, "id", None) in PANE_IDS:
            return node
    return None


def _bindings_of(widget: Widget) -> list[tuple[str, str, bool]]:
    """widget 自身および全子孫の BINDINGS を平坦化して返す。"""
    rows: list[tuple[str, str, bool]] = []
    for node in widget.walk_children(with_self=True):
        for b in getattr(type(node), "BINDINGS", []):
            # b は Binding | tuple のいずれか。Binding.make() で正規化
            binding = b if hasattr(b, "key") else Binding(*b)
            rows.append(
                (
                    _format_key(binding.key),
                    binding.description or binding.action,
                    not bool(getattr(binding, "show", True)),
                )
            )
    return rows


def _global_bindings(app) -> list[tuple[str, str, bool]]:
    return [_to_row(b) for b in getattr(type(app), "BINDINGS", [])]
```

組み立て:

1. `Global` セクション: `App` クラスの BINDINGS をそのまま列挙。
2. 現在ペイン取得: `_resolve_current_pane(app)`。
   - 取れた場合: `_bindings_of(pane)` を「Current pane: <id>」セクションへ。
   - 取れない場合: 「Current pane: なし」見出しのみ + 「(なし)」プレースホルダ、または見出し自体省略。
3. `Other` セクション: `PANE_IDS` のうち current pane 以外2つの widget を `app.query_one(f"#{pid}")` で取得 → `_bindings_of` を集約。
4. 重複は出さない: 「Current pane に出したものは Other に出さない」をペイン単位で保証（ペインスコープなので自然に分離されるが、念のため id ベースで一意化）。

`Binding` の API 揺れに対する対策:

- `Binding(...)` インスタンスとタプル `(key, action, description, show=...)` の両方を受け付ける正規化レイヤー（上記 `_to_row`）を1箇所に置く。
- Textual のバージョン更新で属性名が変わった場合はここだけ修正で済む。

### 5.4 CSS / レイアウト

`src/aidd_fv/commands/tui_app.tcss` に追記（**採用案**）。

理由: 既存も単一 .tcss で管理しているため、ファイル増やすと全体把握が分散する。HelpScreen 規模なら数十行で収まり、追記で十分。

```css
HelpScreen {
    align: center middle;
}

HelpScreen > TabbedContent {
    width: 80%;
    height: 80%;
    background: $panel;
    border: thick $primary;
}

HelpScreen .help-section-heading {
    margin: 1 0 0 0;
    color: $accent;
    text-style: bold;
}

HelpScreen .help-row {
    height: 1;
}

HelpScreen .help-empty {
    color: $text-muted;
}
```

### 5.5 ファイル配置

| 種類 | パス | 備考 |
|------|------|------|
| 新規 | `src/aidd_fv/commands/widgets/help_screen.py` | `HelpScreen` 本体（既存 `widgets/` 慣習に従う） |
| 修正 | `src/aidd_fv/commands/tui_app.py` | `BINDINGS` に `?`、`action_show_help()` 追加 |
| 修正 | `src/aidd_fv/commands/tui_app.tcss` | `HelpScreen` 用 CSS 追記 |
| 新規 | `tests/test_help_screen.py` | スモーク + 機能テスト |

ファイル配置の決定（**採用案**: `commands/widgets/help_screen.py`）:
- 既存の `ai_command_palette.py`（`ModalScreen` 派生）も `widgets/` 配下にあるため、慣習を踏襲。
- `commands/screens/` を新設するメリットは現時点で薄い。

---

## 6. 実装計画

### 6.1 タスク分解

| # | タスク | 見積 | 依存 | 成果物 |
|---|--------|------|------|--------|
| T-01 | `help_screen.py` の雛形作成（`HelpScreen` 空クラス、`BINDINGS=escape`、空 `compose`） | 0.5h | - | `src/aidd_fv/commands/widgets/help_screen.py` |
| T-02 | `TuiApp` に `?` バインドと `action_show_help()` 追加、`push_screen` 連携 | 0.5h | T-01 | `tui_app.py` 差分 |
| T-03 | `TabbedContent` + `TabPane("Shortcuts")` の骨組み実装 | 1h | T-01 | `compose()` 中身 |
| T-04 | BINDINGS 集約ヘルパー実装（`_resolve_current_pane`, `_bindings_of`, `_to_row`） | 2h | T-01 | `help_screen.py` 内ヘルパー関数 |
| T-05 | `on_mount` でセクションを動的生成（Global / Current / Other） | 1.5h | T-03, T-04 | 動作する `HelpScreen` |
| T-06 | `show=False` 用の「隠し」バッジ表示処理 | 0.5h | T-05 | UI 差分 |
| T-07 | Splitter フォーカス時のフォールバック実装 | 0.5h | T-04 | 条件分岐 |
| T-08 | CSS 追記（80%×80%、中央配置、見出し・行スタイル） | 1h | T-03 | `tui_app.tcss` 差分 |
| T-09 | テスト: `?` で開く / `esc` で閉じる スモーク | 0.5h | T-02, T-05 | `test_help_screen.py` |
| T-10 | テスト: 3セクション順序検証 | 0.5h | T-09 | テスト追加 |
| T-11 | テスト: `show=False` の隠しバッジ表示検証 | 0.5h | T-06, T-09 | テスト追加 |
| T-12 | テスト: Splitter フォーカス時のフォールバック検証 | 0.5h | T-07, T-09 | テスト追加 |
| T-13 | `uv run ruff check .` / `ruff format .` / `pytest` 通し確認、PR 作成 | 0.5h | 全タスク | グリーンビルド |

**合計見積: 10h（約 1.5 日）**

### 6.2 マイルストーン

- **M1（Day 1 午前）**: T-01〜T-04 完了。`?` で何も出ないモーダルが開いて `esc` で閉じる骨組みができる。
- **M2（Day 1 午後）**: T-05〜T-08 完了。実際に BINDINGS が3セクション + バッジ付きで表示される。CSS 適用済み。
- **M3（Day 2 午前）**: T-09〜T-13 完了。テスト全通過、Lint/Format クリーンで PR 提出可能。

---

## 7. テスト戦略

`tests/test_help_screen.py` を新設し、`textual.app` の `App.run_test` パターンに従う（既存 `tests/test_tui_app_*` 慣習に倣う）。

### 必須テストケース

| ID | テスト名 | 内容 |
|----|---------|------|
| TC-01 | `test_help_opens_with_question_mark` | `pilot.press("?")` 後、`HelpScreen` が `app.screen_stack` のトップにあること。 |
| TC-02 | `test_help_closes_with_escape` | ヘルプを開いた状態で `pilot.press("escape")` 後、トップが元の画面に戻ること。 |
| TC-03 | `test_sections_are_in_order` | レンダリング後、`#help-shortcuts-body` 内の見出し（`Static.classes` 含む `help-section-heading`）の出現順が `[Global, Current pane: <id>, Other]` であること。 |
| TC-04 | `test_show_false_binding_has_hidden_badge` | `#view`（DiffView）にフォーカスを移して `?` を押し、`s` / `i` / `1` / `2` / `3` の行に `[隠し]` バッジが含まれること。 |
| TC-05 | `test_splitter_focus_fallback` | `#splitter-left` をフォーカスしてヘルプを開いた場合、「Current pane: なし」または「(なし)」表示で、Other に全ペイン分の BINDINGS が出ること。 |
| TC-06 | `test_global_section_includes_known_bindings` | Global セクションに `ctrl+s` (Save), `ctrl+a` (AI palette), `?` (Help) など主要な行が含まれること。 |
| TC-07 | `test_no_action_name_displayed` | 表示中の文字列に `toggle_mode` などのアクション名が含まれないこと（説明文のみ）。 |

### テスト実装方針

- `App.run_test()` で得た `pilot` で `press`、`Pilot.click` 等を使用。
- セクション中身の検証は `app.query("#help-shortcuts-body Label")` 等で `renderable`/`render` を抽出。
- フォーカス操作: `app.set_focus(app.query_one("#view"))` 等で明示的に切り替え。

### 既存テストへの影響

- `TuiApp.BINDINGS` への `?` 追加が既存テストの BINDINGS スナップショット系を壊さないか軽く確認。

---

## 8. リスクと対策

| ID | リスク | 影響 | 対策 |
|----|--------|------|------|
| R-01 | Textual のバージョンによって `Binding` の属性名・タプル仕様が変わる | 列挙ロジックが崩壊 | 正規化関数 `_to_row` を1箇所に集約。`hasattr` で属性存在確認しつつフォールバック。`tuple` 形式と `Binding` インスタンス両対応。 |
| R-02 | `walk_children(with_self=True)` の API 名が将来変わる可能性 | 集約の取得失敗 | API 互換ラッパーを `help_screen.py` 内に局所化。テストで実際の挙動を担保。 |
| R-03 | フォーカス widget が `None`（起動直後など） | NoneError | `_resolve_current_pane` で `None` 早期 return → fallback パスへ。 |
| R-04 | ペイン id が将来変わる（"tree" → "explorer" 等） | ヘルプ表示が崩壊 | `PANE_IDS` を `help_screen.py` 上部に定数化し、変更時の影響範囲を局所化。`tui_layout.py` 側との整合性は手動レビューで確認。 |
| R-05 | DiffView 等が `#view` 配下に複数階層で存在し、`walk_children` で重複取得 | 同じバインドが2回出る | `(key, description)` で簡易 dedup。 |
| R-06 | `?` キーが今後 Textual 標準で予約される | 既存衝突 | 衝突発生時はトリガーキーを差し替え可能な定数として定義（`HELP_KEY = "?"`）。 |
| R-07 | `TabbedContent` を1タブで使うことのオーバーヘッド | 体感性能低下 | 微小なため無視。むしろ将来追加コストを下げる。 |
| R-08 | `escape` がモーダル外に伝播してアプリ終了等につながる | UX 事故 | `ModalScreen` の `escape→dismiss` パターンに従う（`AICommandPalette` で実績あり）。 |

---

## 9. 依存関係と前提条件

### 依存ライブラリ
- Textual（既存依存。新規追加なし）
- Rich（既存）

### 前提条件
- 既存の3ペインレイアウト（id: `tree` / `view` / `right`）が維持されていること。
- `AICommandPalette` の `ModalScreen` パターンが参考実装として存在していること（既に存在）。
- `tui_app.tcss` が単一ファイルで CSS を管理していること（既に該当）。

### 非依存
- 外部 API・ファイル I/O は不要。完全にプロセス内で完結する機能。

---

## 10. 成功の指標

- **機能指標**:
  - `?` 押下からヘルプ表示までの体感 50ms 未満。
  - 既存 BINDINGS（Global 7個 + DiffView 5個）が漏れなく表示される。
  - `show=False` バインドが「隠し」バッジ付きで全件表示される。
- **品質指標**:
  - 必須テスト 7 ケース全て pass。
  - `uv run ruff check .` と `uv run ruff format --check .` がクリーン。
  - `uv run pytest --cov` でこの機能に関するカバレッジ 80% 以上。
- **保守性指標**:
  - 新規 BINDINGS 追加時、`help_screen.py` を一切触らずヘルプに反映される。

---

## 11. リリース計画

- **Day 1 午前**: T-01〜T-04 を完了し、骨組みが動く状態に。
- **Day 1 午後**: T-05〜T-08 を完了し、機能完成（手動確認可能）。
- **Day 2 午前**: T-09〜T-13 を完了し、テスト・Lint・Format をグリーンに。
- **PR 提出**: Day 2 中に main へ向けて PR を作成。レビュー後マージ。
- **後続（別 PRD）**: Config タブの実装は別タスクとしてバックログ化。

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md)
- [コンテキスト](./context.md)
- [調査結果](./research.md)

---

## 変更履歴

| 日付 | 変更内容 | 担当 |
|------|----------|------|
| 2026-04-27 | 初版作成（ラバーダックセッション結果に基づく） | Claude Code |
