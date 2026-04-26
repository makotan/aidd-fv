# PRD: VS Code 風 Diff ビュー

**作成日**: 2026-04-26
**最終更新**: 2026-04-26
**ステータス**: Draft
**優先度**: 高

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv (Python製TUI、Typer + Textual) の Diff タブを、現在の `Syntax(diff_text, "diff", theme="monokai")` による単純な unified diff テキスト表示から、**VS Code 風の視覚的 diff ビュー** に刷新する。Side-by-side / Inline の両モード、対象範囲(unstaged / staged / HEAD)切替、word-level diff、狭幅時の自動 inline fallback を備える。

### 背景と目的
- 現状の Diff タブは `src/aidd_fv/commands/widgets/file_view_pane.py` の `show_diff` で `Static + Syntax` を更新するだけで、対比視覚化が弱い。
- 利用者は VS Code/IDE 由来の「左旧/右新」「ハンク間区切り」「色付き背景」「行番号」「ガター」表示に慣れており、ターミナル内でも同等の視認性が期待される。
- 既に `services/git_info.py` には hunk パース実装 (`_parse_diff_hunks`) があり、データ層を拡張するだけで再利用が効く土台がある。

### 期待される成果
- Diff タブの可読性が向上し、ターミナルから抜けずに変更レビューが完結する。
- データ層 / レンダ層 / Widget 層の三層分離により、他タブ(SCM ガター等)とのテーマ整合と将来拡張(commit diff, 三方向 diff 等)の基盤を構築する。
- NFR-001 (ファイル選択 100ms) を維持しつつ、視覚的に強化された diff を提供する。

---

## 2. ユーザーストーリー

- **US-1**: aidd-fv 利用者として、Diff タブを開いた瞬間に左右 2 ペイン (旧/新) で変更を比較したい。理由: 行単位の対応関係を脳内で再構築する負荷を減らすため。
- **US-2**: aidd-fv 利用者として、`s` / `i` キーで side-by-side と inline を即座に切替えたい。理由: ハンクの粒度や画面幅に応じて見やすい方を選びたい。
- **US-3**: aidd-fv 利用者として、`1` / `2` / `3` キーで unstaged / staged / HEAD の対象範囲を切替えたい。理由: コミット前後の差分を素早く確認したい。
- **US-4**: aidd-fv 利用者として、変更行内の語単位差分が強調されてほしい。理由: 一行内の局所変更箇所を即座に把握したい。
- **US-5**: 狭いターミナルで作業する利用者として、画面幅が足りない時は自動的に inline 表示に切り替わってほしい。理由: side-by-side が破綻して読めなくなるのを避けたい。

---

## 3. 機能要件

### 3.1 MVP範囲

#### 必須機能
| ID | 機能 | 受け入れ基準 | 優先度 | 見積もり |
|----|------|--------------|--------|----------|
| FR-01 | Diff 取得 scope 拡張 | `git_info.get_diff(cwd, path, scope)` で `"unstaged"` / `"staged"` / `"head"` を切替可能。`scope` のデフォルトは `"unstaged"` で後方互換を保つ。 | 高 | S |
| FR-02 | Diff 構造化パース | `parse_diff_to_pairs(diff_text) -> list[DiffHunk]` を新設し、hunk 単位で旧/新行ペアの一覧を返す。空 diff は `[]`。 | 高 | M |
| FR-03 | Inline レンダラ | `DiffRenderer.render_inline(hunks)` が rich.Text(またはそれを束ねる構造) を返し、`-`/`+`/コンテキスト行を視覚的に区別する。行番号(旧/新) とガターを含む。 | 高 | M |
| FR-04 | Side-by-side レンダラ | `DiffRenderer.render_side_by_side(hunks, width)` が左(旧)/右(新)カラムを 1 つの縦スクロールに横並びで描画する。空セルは padding。 | 高 | L |
| FR-05 | Word-level diff | 修正行の旧/新ペアに対し `difflib.ndiff` 等で語トークン差分を算出し、変更箇所だけ追加 component class (`diff-view--word-added` / `diff-view--word-removed`) を当てる。 | 高 | M |
| FR-06 | ビュー切替キーバインド | Diff タブ focus 時に `s` = side-by-side、`i` = inline で再描画。現状モードはヘッダで可視化。 | 高 | S |
| FR-07 | scope 切替キーバインド | Diff タブ focus 時に `1` = unstaged、`2` = staged、`3` = HEAD。切替時は `get_diff(scope=...)` を再実行。 | 高 | S |
| FR-08 | デフォルト | 初回表示は `mode = side_by_side`、`scope = "head"`。 | 高 | S |
| FR-09 | 狭幅 fallback | 利用可能幅 < 100 col のときは `mode` の値に関わらず inline で描画する(reactive ではなく描画時判定。`mode` 自体は保持)。リサイズで自動追従。 | 高 | M |
| FR-10 | フォールバック表示 | 非 git: `"Not a git repository"`。空 diff: `"No changes"`。バイナリ: `git diff` の `Binary files differ` 出力をそのまま表示。 | 高 | S |
| FR-11 | モードインジケータ | Diff タブ上部に `[Side-by-side] [HEAD]` のような小さなヘッダを表示し、現在のモード/scope を示す。 | 中 | S |
| FR-12 | テーマ整合 | `text-area--added-line` / `text-area--modified-line` / `text-area--deleted-line` を流用しつつ、Diff ビュー専用に `diff-view--added-bg` / `diff-view--removed-bg` / `diff-view--word-added` / `diff-view--word-removed` を component class として追加する。 | 高 | S |

#### 除外する機能 (MVP に含めない)
- **コミット間 diff (`git diff <ref1>..<ref2>`)**: scope 切替の延長線で実装可能だが、UI(ref 入力) が別タスクのためフェーズ2へ。
- **同期スクロールの 2 ペイン分割**: side-by-side は単一縦スクロール内に左右カラムを並べる方式とし、独立スクロールは実装しない (理由: Textual の制約と複雑性の回避)。
- **行内 inline edit / staging hunk by hunk**: VS Code の `Stage Selected Range` 等は既存サブコマンド範囲外。
- **大規模 diff の virtualization**: まずは計測してから判断する (フェーズ2)。

### 3.2 フェーズ2以降の機能
- 任意 ref 同士の diff (`compare with...`)。
- 変更ハンクのジャンプキー (`n` / `N`) と現在ハンクのハイライト。
- 大 diff の virtualization (`RichLog` の slot 機構 or 自作の lazy line generator)。
- バイナリ画像差分のサムネイル (画像レンダ対応端末向け)。
- collapse/expand コンテキスト行 (`-U` 行数の動的変更)。

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **NFR-P1**: ファイル選択時の応答 100ms を維持する。Diff 取得・パース・描画は **タブ切替時に** 実行する (既存 `on_tabbed_content_tab_activated` の lazy 取得を継続)。
- **NFR-P2**: 1000 行規模の diff で初回描画 500ms 以内を目標とする (計測ベースで判断)。
- **NFR-P3**: モード切替 (`s` / `i`) の再描画は同じ hunks をキャッシュして 100ms 以内で行う。scope 切替 (`1` / `2` / `3`) は git 起動を伴うので 500ms 以内を目標。

### 4.2 セキュリティ
- **NFR-S1**: `subprocess.run(..., shell=False, args=[...])` の現行 NFR-002 を踏襲する。`scope` 引数は内部で固定マッピング表 (`Literal` の値) のみ許容し、ユーザ入力を git 引数へ直接埋め込まない。

### 4.3 可用性・信頼性
- **NFR-A1**: 非 git / git バイナリ不在 / `git diff` 非ゼロ終了は UI を壊さず static 文言にフォールバックする (既存 `show_diff` 互換)。
- **NFR-A2**: パース失敗 (想定外フォーマット) でも例外を伝播させず "Diff parse error" のメッセージで降格表示する。

### 4.4 保守性・拡張性
- **NFR-M1**: 三層分離 (データ層 / レンダ層 / Widget 層) を厳守し、Widget 層が直接 git や rich style に触れないようにする。
- **NFR-M2**: 既存 `GitInfoService` Protocol を破壊せず、`get_diff` は `scope` をデフォルト引数として追加する。Fake 実装互換性維持。
- **NFR-M3**: レンダ層は純粋関数として実装し、テストは Pilot 不要の単体テストで完結させる。

---

## 5. 技術仕様

### 5.1 アーキテクチャ
三層分離を採用する:

```
┌────────────────────────────────────────────────────────────┐
│  Widget 層: DiffView (Textual Widget)                      │
│  - reactive: mode (side_by_side|inline), scope (...)       │
│  - bindings: s / i / 1 / 2 / 3                             │
│  - on_resize で利用可能幅を計測し inline fallback を判断   │
└────────────────────────────┬───────────────────────────────┘
                             │ render_*(hunks, width)
                             ▼
┌────────────────────────────────────────────────────────────┐
│  レンダ層: DiffRenderer (純粋関数 / dataclass)             │
│  - render_inline(hunks) -> rich.console.RenderableType    │
│  - render_side_by_side(hunks, width) -> RenderableType    │
│  - compute_word_diff(old, new) -> list[Span]              │
└────────────────────────────┬───────────────────────────────┘
                             │ DiffHunk
                             ▼
┌────────────────────────────────────────────────────────────┐
│  データ層: services/git_info.py                            │
│  - get_diff(cwd, path, scope="unstaged") -> str           │
│  - parse_diff_to_pairs(diff_text) -> list[DiffHunk]       │
└────────────────────────────────────────────────────────────┘
```

呼び出しフロー:
```
ユーザがタブ切替 / キー入力
  → DiffView._refresh()
    → git.get_diff(cwd, path, scope=self.scope)
    → parse_diff_to_pairs(diff_text)  # キャッシュ可
    → DiffRenderer.render_*(hunks, width)
    → self.update(renderable)
```

### 5.2 データモデル

`src/aidd_fv/services/git_info.py` に追加:

```python
DiffScope = Literal["unstaged", "staged", "head"]
DiffLineKind = Literal["context", "added", "removed", "modified_old", "modified_new"]

@dataclass(frozen=True)
class DiffLine:
    kind: DiffLineKind
    old_lineno: int | None   # context/removed/modified_old のみ非 None
    new_lineno: int | None   # context/added/modified_new のみ非 None
    text: str

@dataclass(frozen=True)
class DiffPair:
    """side-by-side 用の左右ペア。片方が None なら空セル(padding)。"""
    old: DiffLine | None
    new: DiffLine | None

@dataclass(frozen=True)
class DiffHunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    header: str               # "@@ -a,b +c,d @@" 全文
    lines: list[DiffLine]     # inline 用フラット列
    pairs: list[DiffPair]     # side-by-side 用 (lines を変換して構築)
```

`modified_old` / `modified_new` は `parse_diff_to_pairs` 内で隣接 `removed` + `added` を **同じハンク内で対応付けて** 変換する (語 diff 強調の対象)。対応付けは「連続 `-` ブロックと連続 `+` ブロックを同数になるまで zip し、片方が余れば pure removed/added のままにする」シンプルな貪欲法とする。

### 5.3 API設計

#### `services/git_info.py`
```python
def get_diff(
    cwd: Path,
    path: Path,
    scope: DiffScope = "unstaged",
) -> str: ...
```
内部マッピング:
- `"unstaged"` → `git diff -- <path>`  (現行互換)
- `"staged"`   → `git diff --cached -- <path>`
- `"head"`     → `git diff HEAD -- <path>`

```python
def parse_diff_to_pairs(diff_text: str) -> list[DiffHunk]: ...
```
- 入力空文字 → `[]`
- diff の各 hunk を `DiffHunk` に変換し、`@@` ヘッダ・`-`/`+`/` ` 行を解釈する。
- `\ No newline at end of file` は無視 (MVP)。
- バイナリ表示 (`Binary files ... differ`) は呼び出し側がパース前に検出する想定で、`parse_diff_to_pairs` は受けたら `[]` を返す。

`GitInfoService` Protocol は以下のように **デフォルト引数** で破壊的変更を避ける:
```python
class GitInfoService(Protocol):
    def get_diff(
        self, cwd: Path, path: Path, scope: DiffScope = "unstaged"
    ) -> str: ...
```

#### `commands/widgets/diff_renderer.py` (新規)
```python
class DiffRenderer:
    def render_inline(self, hunks: list[DiffHunk]) -> RenderableType: ...
    def render_side_by_side(
        self, hunks: list[DiffHunk], available_width: int
    ) -> RenderableType: ...

def compute_word_diff(old: str, new: str) -> tuple[list[Span], list[Span]]:
    """difflib.ndiff ベースで old/new の文字列に対する強調 Span を返す。

    Span は (start, end, kind) のタプル。kind は "added" or "removed"。
    """
```
- `Span` は古典的な `(start: int, end: int, kind: Literal["added","removed"])`。
- 両側の Rich.Text に `stylize("class:diff-view--word-added", start, end)` 相当を適用する。

#### `commands/widgets/diff_view.py` (新規)
```python
class DiffView(Static):
    DEFAULT_CSS = """..."""
    COMPONENT_CLASSES = {
        "diff-view--added-bg",
        "diff-view--removed-bg",
        "diff-view--word-added",
        "diff-view--word-removed",
        "diff-view--gutter",
        "diff-view--lineno",
        "diff-view--header",
    }
    BINDINGS = [
        Binding("s", "set_mode('side_by_side')", "Side-by-side"),
        Binding("i", "set_mode('inline')", "Inline"),
        Binding("1", "set_scope('unstaged')", "Unstaged"),
        Binding("2", "set_scope('staged')", "Staged"),
        Binding("3", "set_scope('head')", "HEAD"),
    ]
    NARROW_THRESHOLD: int = 100

    mode: reactive[Literal["side_by_side", "inline"]] = reactive("side_by_side")
    scope: reactive[DiffScope] = reactive("head")

    def show(self, path: Path) -> None: ...
    def watch_mode(self, _) -> None: self._refresh()
    def watch_scope(self, _) -> None: self._refresh()
    def on_resize(self, event) -> None: self._refresh()
```
- `_refresh()` 内で `scope` 変更時のみ git 取得 + パース、`mode` / リサイズだけならキャッシュ済み hunks を再 render する (NFR-P3)。

### 5.4 UI/UX設計

#### 画面構成 (Diff タブ内)
```
┌───────────────────────────────────────────────────────────┐
│ [Side-by-side]  [HEAD]   path/to/file.py                  │  ← FR-11 ヘッダ
├───────────────────────────────────────────────────────────┤
│ 12 │ def foo():           ▎│ 12 │ def foo():              │
│ 13 │   x = 1               │ 13 │   x = 2     ◀word-added │
│ 14 │   return x            │    │                         │
│    │                       │ 15 │   y = x*2  ◀added-bg    │
│ ...                                                       │
└───────────────────────────────────────────────────────────┘
```
- 左カラム: 旧行番号 + ガター (`-` / ` `) + 旧テキスト
- 右カラム: 新行番号 + ガター (`+` / ` `) + 新テキスト
- 各カラム幅: `(available_width - 1) // 2` (中央 1 col は区切り `│`)
- inline モード: 単一カラムで `-` 行 → `+` 行 → context の順 (unified diff の流れ)。

#### キーバインド (Diff タブ focus 時)
| キー | アクション |
|------|-----------|
| `s`  | mode = side_by_side |
| `i`  | mode = inline |
| `1`  | scope = unstaged |
| `2`  | scope = staged |
| `3`  | scope = head |

注: アプリ全体のグローバルキーと衝突しないよう、`DiffView` のフォーカス時のみ有効化する (`BINDINGS` を Widget に持たせる)。

#### 狭幅 fallback (FR-09)
- `_refresh()` 開始時に `self.size.width` を確認。
- `mode == "side_by_side"` でも `width < NARROW_THRESHOLD` なら `render_inline(hunks)` を使う。
- `on_resize` で再評価するため、リサイズで自動的に side-by-side に戻る。
- ヘッダのインジケータは `[Side-by-side*]`(* = 強制 inline 中) のように表示し、ユーザに状況を伝える。

#### 配色 (FR-12)
- 既存:
  - `text-area--added-line` (緑系) → 行背景の追加表現を流用
  - `text-area--deleted-line` (赤系) → 行背景の削除表現を流用
  - `text-area--modified-line` (青系) → modified ペア両側の行背景
- 新規 component class (`COMPONENT_CLASSES` に登録 + `DEFAULT_CSS` に定義):
  - `diff-view--added-bg`: 追加行用の薄い緑背景
  - `diff-view--removed-bg`: 削除行用の薄い赤背景
  - `diff-view--word-added`: 行内追加語 (濃い緑背景)
  - `diff-view--word-removed`: 行内削除語 (濃い赤背景)
  - `diff-view--gutter`: ガター列の文字色
  - `diff-view--lineno`: 行番号のディム表示
  - `diff-view--header`: ハンクヘッダ / モードインジケータ

#### `file_view_pane.py` の変更
- `compose` の Diff タブ内 `Static("(diff placeholder)", id="diff-static")` を `DiffView(git=self._git, cwd=self._cwd, id="diff-view")` に置換。
- `show_diff(path)` は `self.query_one("#diff-view", DiffView).show(path)` に委譲。
- `on_tabbed_content_tab_activated` の lazy 取得ロジックは維持。

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: データ層拡張 (見積もり 0.5 人日)
- **T1-1**: `services/git_info.py` の `get_diff` に `scope: DiffScope = "unstaged"` 引数を追加 (内部 argv マッピング表)。`GitInfoService` Protocol に既定値付きで反映。FakeGitInfo の更新。
- **T1-2**: `DiffLine` / `DiffPair` / `DiffHunk` dataclass を `services/git_info.py` (or 新 `services/diff_model.py`) に定義。
- **T1-3**: `parse_diff_to_pairs(diff_text)` を実装。隣接 `-`/`+` ブロックを zip して `modified_old` / `modified_new` を構築。
- **T1-4**: 単体テスト追加 (`tests/test_git_info_diff_pairs.py`)。空 / 純追加 / 純削除 / 修正混在 / 複数 hunk / バイナリ表示 / NUL ファイル名 を網羅。

依存: なし。

#### フェーズ2: レンダ層 (見積もり 1 人日)
- **T2-1**: `commands/widgets/diff_renderer.py` を新設し、`DiffRenderer` クラスと `compute_word_diff` を実装。
- **T2-2**: `render_inline(hunks)` を実装 (`rich.text.Text` ベース、行番号・ガター・行背景)。
- **T2-3**: `render_side_by_side(hunks, width)` を実装 (左右カラムを `rich.table.Table` または `rich.console.Group` で構築)。
- **T2-4**: word-level diff: `compute_word_diff` を `difflib.ndiff` で実装し、modified ペアにのみ適用。
- **T2-5**: 単体テスト追加 (`tests/test_diff_renderer.py`)。スナップショット的に Rich.Text の plain 文字列とスタイルマップを検証。

依存: フェーズ1 完了。

#### フェーズ3: Widget 層 (見積もり 1 人日)
- **T3-1**: `commands/widgets/diff_view.py` を新設し、`DiffView(Static)` を実装。reactive mode/scope, BINDINGS, COMPONENT_CLASSES, DEFAULT_CSS を定義。
- **T3-2**: `_refresh()` で git 取得 → パース (キャッシュ) → 幅判定 → render → `update()`。
- **T3-3**: モードインジケータ (FR-11) を `render_*` の先頭にヘッダ行として組み込む。
- **T3-4**: `on_resize` で fallback を再評価する。
- **T3-5**: `file_view_pane.py` の `compose` と `show_diff` を `DiffView` に置換。`on_tabbed_content_tab_activated` の互換維持。

依存: フェーズ2 完了。

#### フェーズ4: テスト・統合 (見積もり 0.5 人日)
- **T4-1**: 既存 `tests/test_file_view_pane.py` を `DiffView` 経由の挙動に合わせて更新。
- **T4-2**: Pilot ベースの統合テストで `s` / `i` / `1` / `2` / `3` キー操作と再描画を確認。
- **T4-3**: 狭幅 fallback テスト (`size = (60, 30)` で side-by-side 指定でも inline 出力になること)。
- **T4-4**: 大 diff (1000 行) の描画時間を `pytest --benchmark` 程度の簡易計測で確認 (NFR-P2)。
- **T4-5**: ruff check / format / mypy (もしあれば) を通す。

依存: フェーズ3 完了。

### 6.2 マイルストーン
| マイルストーン | 内容 | 目安 |
|---------------|------|------|
| M1 | データ層拡張完了 (T1-*) | 着手 +0.5 日 |
| M2 | レンダ層完了 (T2-*) | +1.5 日 |
| M3 | Widget 層完了 (T3-*) | +2.5 日 |
| M4 | テスト・統合完了 (T4-*) リリース可 | +3 日 |

---

## 7. テスト戦略

### 単体テスト (純粋関数)
- `parse_diff_to_pairs`: 空入力、純追加、純削除、修正、複数 hunk、ヘッダ末尾省略 (`@@ -a +c @@`)、`\ No newline at end of file`、バイナリメッセージ。
- `compute_word_diff`: 同一文字列、完全置換、前方一致、後方一致、空文字。
- `DiffRenderer.render_inline` / `render_side_by_side`: hunks 入力に対する Rich.Text の plain 文字列とスタイル分布をスナップショット的に検証。

### 統合テスト (Pilot + FakeGitInfo)
- `FakeGitInfo` で `get_diff(scope=...)` を辞書ルックアップにし、`s`/`i`/`1`/`2`/`3` キー入力が `update()` 結果を切替えることを確認。
- 狭幅 (`Size(60, 30)`) で side-by-side が inline に切替わることを `query_one("#diff-view").renderable` で確認。
- 非 git / 空 diff / バイナリ各フォールバック表示。

### 不要
- E2E (TUI 全体起動の自動テスト) は本リポジトリの方針通り行わない。
- 端末カラー実機確認は手動で 1 回程度。

### パフォーマンステスト
- 1000 行 / 5000 行 diff のサンプルを `tests/data/large_diff.txt` に配置し、`time.perf_counter` で `parse_diff_to_pairs` + `render_*` の合計時間を測定。閾値 500ms (NFR-P2) を超える場合はチケット化。

---

## 8. リスクと対策

| リスク | 影響 | 対策 |
|--------|------|------|
| side-by-side の同期表示 (独立スクロールの複雑性) | 高 | 単一縦スクロール内に左右カラムを並べる方式で同期問題を回避 (research.md 推奨アプローチ) |
| 大 diff のパフォーマンス劣化 | 中 | MVP は全行構築。計測してから virtualization を検討 (フェーズ2)。`scope` 切替以外は hunks をキャッシュ |
| word-level diff のコスト | 中 | `difflib.ndiff` を modified ペアにのみ適用。1 行が極端に長い (>500 文字) 場合は word-diff をスキップする閾値を設ける |
| 狭幅判定タイミング (リサイズ追従) | 中 | `on_resize` で `_refresh()` を呼ぶ。`mode` reactive は変更しないので状態整合性を保つ |
| 既存テスト破壊 | 中 | `get_diff` のデフォルト引数で後方互換。`tests/test_file_view_pane.py` は段階的に更新 |
| `GitInfoService` Protocol 変更による Fake 互換性破壊 | 低 | デフォルト引数のみ追加。Fake は既存実装で `**kwargs` を受け取らせる (or 同シグネチャ採用) |
| バイナリ diff 表示崩れ | 低 | `parse_diff_to_pairs` 前にバイナリ判定 (`Binary files ... differ` 文字列) し、専用フォールバック表示へ分岐 |

---

## 9. 依存関係と前提条件

### 依存パッケージ (既存)
- Textual (Widget, Reactive, Binding, COMPONENT_CLASSES, on_resize)
- Rich (text.Text, table.Table, console.Group)
- 標準 `difflib` (word-level diff)
- 標準 `subprocess` (`git` 起動)

### 前提条件
- `git` バイナリが PATH 上に存在する。なければ既存通りフォールバック表示。
- `services/git_info.py` の `_run_git`, `_parse_diff_hunks`, `is_git_repo`, `_ensure_git_repo`, `GitCommandError` を継続利用。
- 既存 NFR-001 (ファイル選択 100ms) を保つため、Diff 取得は **タブ切替時** にのみ実行する。
- 既存 component class (`text-area--added-line` 系) のテーマ整合は維持する。

### 非依存
- 外部 diff ライブラリ (`unidiff`, `whatthepatch` 等) は導入しない (標準 `difflib` で完結)。

---

## 10. 成功の指標 (KPI)

- **K1**: Diff タブ表示時、ユーザが「追加行 / 削除行 / 修正行」を一目で識別できる (色付き背景 + ガター + 行番号)。
- **K2**: `s` / `i` 切替が 100ms 以内に反映される (NFR-P3)。
- **K3**: `1` / `2` / `3` 切替が 500ms 以内に反映される (NFR-P3)。
- **K4**: 1000 行 diff でも初回描画が 500ms 以内 (NFR-P2)。
- **K5**: 既存テスト (`uv run pytest`) が全 PASS、`uv run ruff check .` / `uv run ruff format --check .` が PASS。
- **K6**: 狭幅 (60 col) で side-by-side 指定でも inline で正常表示される。

---

## 11. リリース計画

本リポジトリは単一 CLI のため段階的 rollout は不要。`main` ブランチへのマージ即リリースとする。

- ブランチ: `feature/vscode-like-diff-view`
- マージ条件: フェーズ1〜4 全完了、`uv run pytest` / `ruff check` / `ruff format --check` PASS
- リリースノート (CHANGELOG なし方針なら `README.md` に追記しない)

---

## 12. 関連ドキュメント

- [セッション インデックス](./index.md)
- [会話履歴](./conversation.md)
- [コンテキスト](./context.md)
- [調査結果](./research.md)
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)
- [src/aidd_fv/services/git_info.py](../../src/aidd_fv/services/git_info.py)
- [src/aidd_fv/commands/widgets/annotated_text_area.py](../../src/aidd_fv/commands/widgets/annotated_text_area.py)
- [docs/dev/context.md](../../docs/dev/context.md)
- [CLAUDE.md](../../CLAUDE.md)

---

## 13. 承認

| 役割 | 名前 | 日付 | 状態 |
|------|------|------|------|
| Author | makotan | 2026-04-26 | Draft |
| Reviewer | (TBD) | - | - |
| Approver | (TBD) | - | - |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 著者 |
|------|----------|---------|------|
| 2026-04-26 | 0.1 | 初版作成 (Draft) | Claude Code |
