# PRD: View/Diff選択テキストの自動検索機能

**作成日**: 2026-04-28
**最終更新**: 2026-04-28
**ステータス**: Draft
**優先度**: 高 - すぐに必要

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv（Textual製TUIファイルビューア）のview/diffペインでユーザーがテキストを選択した瞬間、選択文字列をキーワードとしてプロジェクト全体に対して「ファイル名検索」と「ファイル内容検索（grep）」を自動実行し、結果を右上 `GitInfoPanel` の位置に置き換え表示する。選択が解除される、もしくはキーワード制約を満たさなくなった時点で `GitInfoPanel` に復帰する。

### 背景と目的
コードリーディングや差分レビュー中に「このシンボル/語句はどこに出てくるか」を知りたい場面は頻繁にある。現状はTUIを離れて別シェル/別エディタで `rg` を叩く必要があり、コンテキストスイッチが発生する。本機能で「選択するだけで関連箇所が右ペインに即時表示」される体験を提供し、調査フローを途切れさせない。

### 期待される成果
- view上での選択 → 250ms以内に検索開始 → 中規模リポ（〜1万ファイル）で500ms以内に結果表示
- ファイル名候補・grepヒット箇所からEnter1発でジャンプできる
- `GitInfoPanel` / `AIChatPanel` の既存役割を壊さずに統合

---

## 2. ユーザーストーリー

### プライマリ
- **As a** コードを読みながら関連箇所を素早く探したい開発者
- **I want to** view（AnnotatedTextArea）で気になるシンボル/語句を選択するだけで、プロジェクト内の関連ファイル・該当箇所が右ペインに即座に表示される
- **So that** `rg` コマンドを別シェルで叩いたり別ツールに切替えなくても、コードリーディングの流れを切らずに調査できる

### セカンダリ
- **As a** PRレビューや差分確認をしている開発者
- **I want to** 選択を解除すれば即座にいつもの `GitInfoPanel`（ブランチ・status等）に戻る
- **So that** 検索モードと通常モードを意識的に切替えなくても、選択操作だけで自然に往復できる

- **As a** 大規模リポジトリで作業する開発者
- **I want to** ヒット数が多すぎても上限で打ち切られ、進行中の検索は次の選択で即キャンセルされる
- **So that** UIが固まらず、選択を変えても古い結果が遅延表示されない

---

## 3. 機能要件

### 3.1 MVP（フェーズ1）範囲

- [ ] **F1: View選択検出（AnnotatedTextAreaのみ）**
  受け入れ基準: `src/aidd_fv/commands/widgets/annotated_text_area.py` の `selection` reactive をwatchし、選択範囲が変化したら `TextSelected` / `SelectionCleared` メッセージをFileViewPane経由でAppへ通知する。

- [ ] **F2: キーワード正規化と制約チェック**
  受け入れ基準: 選択文字列を `strip()` した上で「2文字以上」「空白文字（半角/全角/タブ/改行）を含まない」を満たさない場合は検索を発火させず、進行中の検索があればキャンセルし `SelectionCleared` 相当として扱う。

- [ ] **F3: 250msデバウンス**
  受け入れ基準: 選択変更から **250ms** 安定後に検索開始。デバウンス中に新しい選択が来たらタイマーをリセットする。同一キーワードが連続した場合は再検索しない（直前キーワードと比較してskip）。

- [ ] **F4: ripgrepによるファイル内容検索**
  受け入れ基準: `rg --json --no-heading --line-number --context 2 --max-count <N> <keyword> <root>` 相当を呼び出し、ヒットごとに `path / line / before2行 / matched行 / after2行` を抽出。`rg` 未インストール時は検索を実行せず `SearchResultPanel` に「ripgrep未インストール」エラーメッセージとインストール手順を表示する。

- [ ] **F5: .gitignore準拠のファイル名検索**
  受け入れ基準: `pathspec` ライブラリで `.gitignore` を解釈し、対象ファイル一覧に対してファイル名（basename）にキーワードをcase-insensitive部分一致。`.git/` 配下は常に除外。

- [ ] **F6: 結果上限と打ち切り表示**
  受け入れ基準: ファイル名 **50件**、grep **100件** で打ち切る。超過した場合はセクション末尾に `+N more` を表示する。

- [ ] **F7: 右ペインのwidget差し替え**
  受け入れ基準: 検索結果が確定したタイミングで `#right` Vertical 内先頭の `GitInfoPanel(#git)` を `remove()` し、新規 `SearchResultPanel(#search-result)` を `mount(before=...)` で挿入する。`AIChatPanel(#ai)` は触らない。`SelectionCleared` または無効キーワードでは逆方向の差し替え（`SearchResultPanel` を remove し `GitInfoPanel` を再mount）を行う。

- [ ] **F8: 検索のキャンセル可能性**
  受け入れ基準: 検索処理は Textual `@work(exclusive=True, group="search")` か `asyncio.Task` で実行し、新しい検索リクエストや無効キーワードイベントで進行中タスクを `cancel()` する。100ms以内にUIが次の状態へ移行する。

- [ ] **F9: 結果UI（Files / Matches セクション）**
  受け入れ基準: `SearchResultPanel` 内に `Files (n)` と `Matches (n)` の2セクション（`OptionList`）を表示。各 `Files` 項目はパス、各 `Matches` 項目は `path:line` ヘッダ + 前後2行を含む複数行表示。Enterで対応するファイル/行へジャンプ。

- [ ] **F10: ジャンプ連携**
  受け入れ基準: `SearchResultPanel` の選択Enterで `ExplorerTree` の選択を該当ファイルへ移し、`FileViewPane` でviewタブを開き、grepヒットの場合は `AnnotatedTextArea.cursor_location` を該当行へ移動する。

### 除外する機能（フェーズ2以降）

- **DiffView選択対応** - 理由: `DiffView` はStatic派生で標準の選択機構を持たず、TextArea化または独自イベントハンドリングが必要なため、設計検討を分離する。MVPはviewのみで体験を確認する。
- **検索結果のキャッシュ** - 理由: キャンセル/上限/デバウンスでP95応答時間目標は満たせる見込みであり、まずキャッシュなしで計測する。直近キーワードのLRUキャッシュは効果測定後に追加。
- **検索履歴・ハイライト・case sensitive切替・拡張子フィルタ** - 理由: MVPの「選択するだけで結果が見える」体験検証を優先し、UIスコープを最小化する。
- **手動検索コマンド（パレット起動の検索）** - 理由: 本機能の主目的は「選択トリガーの自動検索」であり、明示的検索UIは別機能として独立に扱う。

### 3.2 フェーズ2以降

- DiffView選択対応（read-only TextArea化、もしくはマウス/キーボードselection）
- 直近Nキーワードの結果キャッシュ
- 検索結果内テキストのハイライト（rich Highlightler）
- case sensitive / whole word / 拡張子フィルタの切替UI
- 検索履歴と再表示ショートカット
- ステータスバーへの検索状態（実行中/件数）表示

---

## 4. 非機能要件

### パフォーマンス
- 中規模リポジトリ（ファイル数1万以下、平均ファイルサイズ10KB）でキーワード検索結果の初回表示まで **P95 500ms以内**
- ripgrep呼び出しは別プロセス、ファイル列挙は別スレッド/タスクで実行しUIをブロックしない
- デバウンス250ms + 同一キーワードskipで、選択ドラッグ中の不要な発火を抑制

### 応答性
- 選択イベントから検索開始までの間UIフリーズしない（asyncio/worker）
- 進行中検索のキャンセル反映は **100ms以内**
- 結果差し替え（`GitInfoPanel` ↔ `SearchResultPanel`）はちらつきを最小化（`mount(before=...)` 後に `remove()`）

### 保守性
- 検索ロジックはUIから独立した `services/search_service.py` に集約し、widgetレイヤとは `SearchQuery` / `SearchResult` のみで結合
- 既存 `tui_layout.py` / `tui_pane_state.py` / `file_view_pane.py` は最小限の変更（イベント発火と差し替え呼び出しのみ）
- 検索モード状態は `tui_search_state.py` に切り出し、右ペイン状態と疎結合に保つ

### 依存最小化
- 新規依存は `pathspec` のみ（`.gitignore` 解釈用）。`uv add pathspec` で追加
- `ripgrep` はシステム側依存とし、未インストール時はUI上で誘導
- Textual / Rich の追加バージョン要件は発生させない（現状の `textual[syntax]>=8.2,<9` の範囲）

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### コンポーネント関係
```
AnnotatedTextArea (#view 内)
   │ selection reactive watch
   ▼
FileViewPane          --post_message-->   TuiApp
                                            │
                                            │ on TextSelected / SelectionCleared
                                            ▼
                                       SearchController (tui_search_state.py)
                                            │ 250ms debounce
                                            │ keyword validation
                                            ▼
                                       SearchService (services/search_service.py)
                                            │ async, cancellable
                                            ├── pathspec (.gitignore)
                                            └── ripgrep subprocess
                                            │
                                            ▼
                                       SearchResult
                                            │
                                            ▼
                              #right Vertical 差し替え
                              GitInfoPanel(#git) ↔ SearchResultPanel(#search-result)
                              AIChatPanel(#ai) は不変
```

#### 右ペイン差し替えロジック
1. `SearchController.enter_search_mode(result)`:
   - `#right` から `#git` を `query_one` で取得し `remove()`
   - `SearchResultPanel(id="search-result")` を生成し `#right` に `mount(before="#ai")`
   - 再入時は既存 `#search-result` を `update(result)` のみ（mount/removeしない）
2. `SearchController.exit_search_mode()`:
   - `#search-result` を `remove()`
   - `GitInfoPanel(id="git")` を生成し `#right` に `mount(before="#ai")`
3. `toggle_right_pane()`（既存）は両モードに対し動作する。検索モード時は `SearchResultPanel` ごと表示/非表示。

#### 非同期実行
- Textual `@work(exclusive=True, group="search", thread=False)` を `SearchService.search()` 呼び出し側に付与。`exclusive=True` で前タスクは自動キャンセル。
- ripgrep呼び出しは `asyncio.create_subprocess_exec` で `--json` 出力をstreamパース。途中キャンセル時は `process.kill()`。
- ファイル列挙は同一workerの前段で `asyncio.to_thread` 経由で実行。

### 5.2 データモデル

`src/aidd_fv/services/search_service.py` 内（dataclass、frozen=True）:

```python
@dataclass(frozen=True)
class SearchQuery:
    keyword: str           # 正規化済（strip後）
    root: Path             # プロジェクトルート
    max_files: int = 50
    max_matches: int = 100
    context_lines: int = 2

@dataclass(frozen=True)
class FileNameHit:
    path: Path             # rootからの相対パス

@dataclass(frozen=True)
class GrepHit:
    path: Path             # 相対パス
    line: int              # 1-based
    before: tuple[str, ...]   # 最大2行
    matched: str
    after: tuple[str, ...]    # 最大2行

@dataclass(frozen=True)
class SearchResult:
    query: SearchQuery
    file_name_hits: tuple[FileNameHit, ...]
    grep_hits: tuple[GrepHit, ...]
    file_name_truncated: bool   # +more表示用
    grep_truncated: bool
    error: str | None = None    # ripgrep未インストール等
```

### 5.3 API設計（内部）

#### SearchService
```python
class SearchService:
    def __init__(self, root: Path) -> None: ...

    async def search(self, query: SearchQuery) -> SearchResult:
        """ファイル名検索 + grep検索を実行。
        ripgrep未インストール時は SearchResult(error="ripgrep ...") を返す。
        CancelledError は呼び出し側で受ける。"""

    @staticmethod
    def is_ripgrep_available() -> bool:
        """shutil.which('rg') is not None"""
```

#### SearchController（`tui_search_state.py`）
```python
class SearchController:
    def __init__(self, app: App, service: SearchService) -> None: ...

    def on_text_selected(self, keyword: str) -> None:
        """キーワード正規化 + 制約チェック + デバウンス起動"""

    def on_selection_cleared(self) -> None:
        """進行中検索キャンセル + GitInfoPanel復帰"""

    async def _run_search(self, keyword: str) -> None:
        """@work で呼ばれる。SearchResult受け取り後 enter_search_mode() を呼ぶ"""

    def enter_search_mode(self, result: SearchResult) -> None: ...
    def exit_search_mode(self) -> None: ...
```

#### SearchResultPanel
```python
class SearchResultPanel(Vertical):
    BINDINGS = [Binding("enter", "jump", "Jump")]

    def update(self, result: SearchResult) -> None:
        """ヘッダ・Files・Matches セクションを再描画"""

    class Jump(Message):
        path: Path
        line: int | None     # ファイル名hitはNone
```

#### イベント（Textual Message）
- `TextSelected(keyword: str)` — `FileViewPane` から `App` へ
- `SelectionCleared()` — 同上
- `SearchResultPanel.Jump(path, line)` — 結果Enter時にAppへ

### 5.4 UI/UX設計

#### SearchResultPanel 画面構成（縦並び）
```
┌─ Search: "<keyword>"  (running... | done | error) ─┐
│                                                     │
│ Files (3)                                           │
│  > src/aidd_fv/services/search_service.py           │
│    src/aidd_fv/commands/widgets/search_result_...   │
│    tests/services/test_search_service.py            │
│                                                     │
│ Matches (12)                                        │
│  > services/search_service.py:42                    │
│       def search(self, query: SearchQuery)          │
│       async def search(self, query):                │
│       ^^^^ matched line ^^^^                        │
│       result = await self._run(query)               │
│       return result                                 │
│    services/search_service.py:78                    │
│    ...                                              │
│  +more (87 hits truncated)                          │
└─────────────────────────────────────────────────────┘
```

#### 状態別表示
- **空状態（ヒット0件）**: `Files (0)` `Matches (0)` を表示し、本文に `No matches for "<keyword>"`
- **エラー状態（ripgrep未インストール）**: ヘッダ下に `ripgrep not found. Install: brew install ripgrep / apt install ripgrep` を表示
- **件数超過**: 各セクション末尾に `+<超過数> more` を薄色で表示
- **検索中**: ヘッダ右に `running...` インジケータ。前回結果は維持し（あれば）残す

#### 復帰挙動
- 選択が解除（`selection.is_empty`）/ キーワード制約違反 / クリック外し で `SearchResultPanel` を即remove → `GitInfoPanel` をmount
- 検索中にキーワード変更 → 進行タスクcancel、`SearchResultPanel` のヘッダだけ新キーワードに差し替え再検索

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: 基盤（services層・依存追加）

- **T1: pathspec 依存追加**
  - 内容: `uv add pathspec` を実行し `pyproject.toml` / `uv.lock` を更新
  - 見積もり: 0.25h
  - 依存: なし

- **T2: SearchService 実装**
  - 内容: `src/aidd_fv/services/search_service.py` 新規作成。`SearchQuery` / `SearchResult` / `FileNameHit` / `GrepHit` dataclass、`is_ripgrep_available()`、`search()` async（ripgrep subprocess + JSON streamパース、上限打ち切り、CancelledError対応）
  - 見積もり: 4h
  - 依存: T1

- **T3: ファイル名検索（pathspec で .gitignore 解釈）**
  - 内容: T2の `search()` 内、`pathspec.GitIgnoreSpec.from_lines()` でルート直下 `.gitignore` を読み、対象一覧を作る関数を `_list_files()` として実装。`.git/` 除外。case-insensitive basename部分一致。
  - 見積もり: 2h
  - 依存: T2

- **T4: SearchService単体テスト**
  - 内容: `tests/services/test_search_service.py`。tmp_path で `.gitignore` 含むダミーリポ作成 → ヒット件数・上限打ち切り・無効キーワード・ripgrep欠如の挙動を検証
  - 見積もり: 3h
  - 依存: T2, T3

#### フェーズ2: UI / イベント配線

- **T5: SearchResultPanel widget実装**
  - 内容: `src/aidd_fv/commands/widgets/search_result_panel.py` 新規。`Vertical` 派生、`Files` / `Matches` の `OptionList`、ヘッダ/エラー/空状態/+more表示、`Jump` Message
  - 見積もり: 4h
  - 依存: T2

- **T6: AnnotatedTextArea 選択watch + イベント発火**
  - 内容: `widgets/annotated_text_area.py` に `watch_selection(old, new)` を追加し選択テキストを抽出、`FileViewPane` 経由（あるいは直接）`TextSelected` / `SelectionCleared` を `post_message`
  - 見積もり: 1.5h
  - 依存: なし

- **T7: SearchController と右ペイン差し替え**
  - 内容: `src/aidd_fv/commands/tui_search_state.py` 新規。デバウンス（`set_timer` / `app.set_interval`）、キーワード正規化、`@work(exclusive=True, group="search")` で `SearchService.search()` 呼び出し、結果受領後に `#right` 内 `GitInfoPanel` ↔ `SearchResultPanel` を差し替え。`tui_pane_state.py` の `toggle_right_pane()` と整合
  - 見積もり: 4h
  - 依存: T2, T5, T6

- **T8: SearchResultPanel Jump → ExplorerTree / FileViewPane 連携**
  - 内容: `Jump(path, line)` 受領時に `ExplorerTree` 選択更新 + `FileViewPane` でview切替 + `AnnotatedTextArea.cursor_location = (line-1, 0)` をスクロール
  - 見積もり: 2h
  - 依存: T5, T7

- **T9: TuiApp への統合**
  - 内容: `commands/tui_app.py`（または相当箇所）で `SearchController` をインスタンス化し `TextSelected` / `SelectionCleared` / `SearchResultPanel.Jump` のハンドラを登録
  - 見積もり: 1.5h
  - 依存: T7, T8

#### フェーズ3: テスト・統合・ドキュメント

- **T10: SearchResultPanel widgetテスト**
  - 内容: `tests/widgets/test_search_result_panel.py`。Textual `Pilot` で空状態/エラー/通常結果/+moreを検証
  - 見積もり: 2.5h
  - 依存: T5

- **T11: 統合テスト（選択 → 検索 → 差し替え → 復帰）**
  - 内容: `tests/integration/test_auto_search_flow.py`。Textual `App.run_test()` + `Pilot` で AnnotatedTextArea にテキスト入れ → 選択シミュレート → SearchResultPanel mount確認 → 選択解除 → GitInfoPanel復帰確認
  - 見積もり: 3h
  - 依存: T9, T10

- **T12: ヘルプ画面の追記**
  - 内容: `commands/help_screen.py`（既存）に「選択検索」操作の説明を追加。キーワード制約・デバウンス・上限・ripgrep必須の旨を記載
  - 見積もり: 1h
  - 依存: T9

- **T13: README / docs 更新**
  - 内容: ripgrep必須をREADMEのRequirementsに追記。`docs/dev/` 配下に該当ノートがあれば追補（過剰には作らない）
  - 見積もり: 0.5h
  - 依存: T12

### 6.2 マイルストーン
- **M1（フェーズ1完了）**: T1-T4 完了。`uv run pytest tests/services/test_search_service.py` 全通過。CLIからは未統合だがservice単体で `.gitignore` + ripgrepが動く
- **M2（MVP動作）**: T5-T9 完了。手動でTUI起動 → view選択 → SearchResultPanel表示・復帰が動く
- **M3（リリース可能）**: T10-T13 完了。`uv run pytest` 全通過、`uv run ruff check .` / `uv run ruff format --check .` 通過、ヘルプ反映済み

---

## 7. テスト戦略

### 単体テスト
- `tests/services/test_search_service.py`
  - `.gitignore` 解釈（除外/包含/否定パターン）
  - ファイル名 case-insensitive 部分一致
  - 上限50/100での打ち切りと `*_truncated` フラグ
  - ripgrep未インストール時の `error` フィールド
  - asyncio.CancelledError 伝播の確認
- `tests/widgets/test_search_result_panel.py`
  - 空 / 通常 / +more / エラー / ヘッダ更新の各レンダリング
  - `Jump` Message 発火（OptionList Enter）

### 統合テスト
- `tests/integration/test_auto_search_flow.py`（Textual `Pilot`）
  - 選択 → 250ms待機 → SearchResultPanel mount確認
  - 選択解除 → GitInfoPanel復帰確認
  - 1文字選択 / 空白を含む選択は発火しない
  - 連続選択時に古いタスクがキャンセルされる
- 既存 `pytest --cov` 構成に合流

### 適用方針
- CLIの `typer.testing.CliRunner` は本機能には**適用しない**（TUIインタラクションのため）。Textual `Pilot` を必須採用
- ripgrep不在環境の再現は `monkeypatch.setenv("PATH", "")` または `shutil.which` のmockで行う
- プロジェクトの `.claude/rules/pytest.md` / `docs/dev/notes/pytest-xdist-policy.md` のルールに従う

---

## 8. リスクと対策

### 技術的リスク

| リスク | 影響 | 確率 | 対策 |
|--------|------|------|------|
| ripgrep未インストール環境での挙動 | 高 | 中 | `is_ripgrep_available()` チェック → SearchResultPanelにインストール手順表示。fallback実装は現状不要 |
| 大規模リポ（10万ファイル超）でのファイル列挙コスト | 中 | 中 | `pathspec` 評価を `asyncio.to_thread` で逃がす + 上限50/100 + worker cancel。必要ならフェーズ2でripgrepの `--files` 出力を流用 |
| 選択イベントの過剰発火（ドラッグ中） | 中 | 高 | 250msデバウンス + 同一キーワードskip + 進行中タスクcancel |
| widget差し替え時のフォーカス飛び | 中 | 中 | `mount(before=...)` で先に挿入してから `remove()`。フォーカスはAIChatPanelに退避させない |
| ripgrep `--json` 出力のパース失敗（バージョン差異） | 低 | 低 | パース失敗行はskipしログ出力。テストで rg 13/14 を想定 |
| Textual `@work(exclusive=True)` の cancel タイミング | 中 | 低 | `CancelledError` を `SearchService` 内で確実に伝播させ、subprocess を `kill()` する |

### ビジネス/UXリスク

| リスク | 影響 | 確率 | 対策 |
|--------|------|------|------|
| `GitInfoPanel` が見えなくなることへの違和感 | 低 | 中 | 選択解除で即復帰する挙動をヘルプに明記。フェーズ2でユーザーフィードバック次第でトグル設定追加 |
| 検索結果が期待と違う（部分一致で過剰ヒット） | 中 | 中 | フェーズ2で whole word / 拡張子フィルタを追加。MVPは件数上限で抑制 |

---

## 9. 依存関係と前提条件

### 新規依存
- **pathspec** （`.gitignore` 解釈用、Pythonパッケージ） — `uv add pathspec` で追加

### 既存依存（バージョン要件）
- Textual `>=8.2,<9`（既存）
- Rich `>=13`（既存）
- Python 3.11+（既存pyproject準拠）

### システム依存
- **ripgrep（rg）必須** — 未インストール時はSearchResultPanelに「ripgrepをインストールしてください」エラーを表示。READMEに前提として明記
  - macOS: `brew install ripgrep`
  - Debian/Ubuntu: `apt install ripgrep`

### 前提条件
- プロジェクトルートはTuiAppがすでに把握している（カレントディレクトリ or 起動引数）
- `AnnotatedTextArea` の `selection` reactive はTextual 8.2標準APIで利用可能
- `#right` Vertical の `mount(before=...)` / `remove()` がTextualで安定動作することは [research.md](./research.md) で確認済み

---

## 10. 成功の指標（KPI）

### 定量指標
- **検索応答時間 P95**: 中規模リポ（ファイル数1万、ripgrep ローカル）で 500ms 以内（選択確定からSearchResultPanel表示まで）
- **キャンセル成功率**: 連続選択時、進行中検索が次の選択発火後 100ms 以内にcancelされる割合 99% 以上（ローカル計測）
- **テストカバレッジ**: `services/search_service.py` で 90% 以上、`widgets/search_result_panel.py` で 80% 以上
- **誤発火率**: 1文字選択・空白含む選択での検索発火 0件（テストで保証）

### 定性指標
- view上で選択するだけで関連ファイル/箇所が見える体験を実現できる
- 「rgを別シェルで叩く」運用が不要になったとユーザー（自分含む）が実感できる
- `GitInfoPanel` ↔ `SearchResultPanel` の往復が自然で、不可逆なフォーカス飛びが発生しない

---

## 11. リリース計画

### feature flag
- 環境変数 `AIDD_FV_AUTO_SEARCH=0` で無効化できるフラグを `tui_search_state.py` に設ける（デフォルト有効）。フェーズ2に入る前にフラグ削除を判断

### 段階リリース
1. **dev branch マージ → 自身でドッグフード**: 本リポジトリ自身を開きながら1週間使う
2. **マイナーリリース**: バージョンを1段上げ、CHANGELOGに「ripgrep必須」を明記して公開
3. **フィードバックループ**: 1〜2週間運用後にフェーズ2スコープ（DiffView対応・キャッシュ等）を確定

### ロールバック方針
- feature flag `AIDD_FV_AUTO_SEARCH=0` で即時無効化
- 重大バグ時は1つ前のリリースタグへ revert（既存のリリースフロー踏襲）
- `tui_search_state.py` / `services/search_service.py` / `widgets/search_result_panel.py` は新規追加なので、`tui_layout.py` / `annotated_text_area.py` の差分のみが旧バージョンとの結合点

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md)
- [コンテキスト](./context.md)
- [調査結果](./research.md)
- [インデックス](./index.md)

---

## 13. 承認

- [ ] プロダクトオーナー: Pending
- [ ] テックリード: Pending
- [ ] 実装担当: Pending

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|-----------|---------|--------|
| 2026-04-28 | 1.0 | 初版作成 | Claude Code |
