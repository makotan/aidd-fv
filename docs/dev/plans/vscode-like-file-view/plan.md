---
plan_name: vscode-like-file-view
mode: lightweight
source_prd: .dcs/20260426161920_vscode_like_file_view/prd.md
created: 2026-04-26
---

# Plan: vscode-like-file-view

aidd-fv の中央ペイン `FileViewPane` の View タブを VSCode 風に強化する。
具体的には (1) tree-sitter ベースのシンタックスハイライト復活、(2) TypeScript / Ruby
等の追加言語登録、(3) Git 変更行 (added / modified / deleted) を gutter マーカー
＋行背景で表示する `AnnotatedTextArea` を新設する。

## Requirements Summary

ソース PRD: [.dcs/20260426161920_vscode_like_file_view/prd.md](../../../../.dcs/20260426161920_vscode_like_file_view/prd.md)

### スコープ (MVP)
- **FR-1** `textual[syntax]` への移行とハイライト基盤の復活
- **FR-2** TypeScript (.ts / .tsx) / Ruby (.rb) の `register_language` 経由対応
- **FR-3** `_LANGUAGE_HINT_MAP` 整備 (`.sh→bash`, `.cjs/.mjs→javascript`, `.tsx→typescript`)
- **FR-4** `git_info.get_changed_lines(cwd, path)` を `git diff HEAD --unified=0` ベースで実装
- **FR-5** `AnnotatedTextArea` 新設 (`render_line` override で gutter マーカー＋行背景)
- **FR-6** `FileViewPane` を `AnnotatedTextArea` へ切替し、load/save/reload で再計算

### 非スコープ (フェーズ2以降)
- inline diff (行ごとの old/new 並列表示)
- ステージ済み / 未ステージの色分け
- Lint / 型エラーマーカー
- Mini-map
- 編集中のリアルタイム diff 更新 (save 後の再計算で十分)
- Kotlin / Swift / C/C++ 等の追加言語

### 主要非機能要件
- **NFR-001 性能**: ファイル選択 → View タブ描画 100ms 以内 (既存ガイドライン維持)
- **NFR-002 セキュリティ**: subprocess は `shell=False`、argv 渡し (`_run_git` パターン踏襲)
- **NFR-003 大ファイル**: 既存 `MAX_FILE_SIZE_BYTES = 2MB` 踏襲、超過時は変更マーカー無効
- **NFR-004 信頼性**: 非 git / ファイル未追跡 → エラー無しで空マーカー
- **NFR-005 fallback**: tree-sitter ロード不可環境では plain text 表示にフォールバック
- **NFR-006 保守性**: textual の公開 API (`Strip`, `Segment`, `COMPONENT_CLASSES`,
  `render_line`) のみ使用、`_render_line` 等の内部 API には触らない

## Design Overview

### レイヤー分離

```
[Domain]   services/file_io.py
              └── _LANGUAGE_HINT_MAP / detect_language_hint        (拡張のみ)

[Domain]   services/git_info.py
              ├── ChangeKind = Literal["added","modified","deleted"]   (新規型)
              ├── _parse_diff_hunks(diff_text) -> dict[int, ChangeKind] (純粋関数)
              └── get_changed_lines(cwd, path) -> dict[int, ChangeKind] (新規)

[UI]       commands/widgets/annotated_text_area.py                 (新規ファイル)
              ├── AnnotatedTextArea(TextArea)
              │     ├── changed_lines: reactive[dict[int, ChangeKind]]
              │     ├── COMPONENT_CLASSES (added/modified/deleted)
              │     ├── __init__: register_language(typescript, ruby)
              │     └── render_line(y) -> Strip                    (override)

[UI]       commands/widgets/file_view_pane.py                      (差替)
              ├── compose: AnnotatedTextArea を yield
              ├── load_file: 末尾で _recompute_changed_lines
              ├── save: 成功後に _recompute_changed_lines
              └── reload: load_file 経由で再計算

[Style]    commands/tui_app.tcss
              └── 3 個の component class 定義のみ

[Resource] resources/tree_sitter/<lang>/highlights.scm             (新規同梱)
              ├── typescript/highlights.scm
              └── ruby/highlights.scm
```

### データフロー

```
[ファイル選択]
    │
    ▼
FileViewPane.load_file(path)
    ├─▶ FileIOService.read_text(path) -> FileContent
    │       └── language_hint (拡張子マップ)
    ├─▶ AnnotatedTextArea.text = content
    ├─▶ AnnotatedTextArea.language = hint  (TextArea.available_languages 内なら)
    └─▶ self._recompute_changed_lines()
            │
            ▼
        git_info.get_changed_lines(cwd, path)
            └── _run_git("git diff HEAD --unified=0 -- <path>")
                    └── _parse_diff_hunks(stdout)
                            → dict[int, ChangeKind]
            ▼
        AnnotatedTextArea.changed_lines = result
            ▼
        AnnotatedTextArea.refresh()
            ▼
        render_line(y) で gutter / 行背景に COMPONENT_CLASSES を適用

[Ctrl+S 保存]
    │
    ▼
FileViewPane.save()
    ├─▶ FileIOService.write_text(...)
    └─▶ _recompute_changed_lines()  (HEAD と一致した行はマーカー消える)
```

### インターフェース契約 (信号機付与)

#### services/git_info.py に追加

```python
ChangeKind = Literal["added", "modified", "deleted"]              # 🔵 PRD §5.2

def _parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]:   # 🔵 PRD §5.3 純粋関数
    """`git diff --unified=0` の出力をパースし、
    new-side line (1-based) → ChangeKind を返す。

    - hunk header `@@ -a,b +c,d @@` から new-side 範囲を抽出
    - +行のみで構成される hunk → added (b == 0)
    - +/- 両方を含む hunk → 各 +行を modified、追加分は added
    - 削除行のみ (d == 0) → 直前の new-side 行に deleted をマーク
    - 入力空文字 → 空辞書
    """

def get_changed_lines(                                             # 🔵 PRD §5.3
    cwd: Path,
    path: Path,
) -> dict[int, ChangeKind]:
    """new-side line number → ChangeKind の辞書を返す。

    - 非 git / 未追跡 / 変更なし → 空辞書 (例外無し)
    - `git diff HEAD --unified=0 -- <path>` を 1 回呼出 (unstaged + staged 合算)
    - `_parse_diff_hunks` に解析を委譲
    - subprocess は `_run_git` 経由 (shell=False、argv 渡し)
    """
```

#### commands/widgets/annotated_text_area.py (新規)

```python
class AnnotatedTextArea(TextArea):                                # 🔵 PRD §5.3
    """変更行マーカー付き TextArea。"""

    COMPONENT_CLASSES = TextArea.COMPONENT_CLASSES | {            # 🔵 PRD §5.3
        "text-area--added-line",
        "text-area--modified-line",
        "text-area--deleted-line",
    }

    changed_lines: reactive[dict[int, ChangeKind]] = reactive(    # 🔵 PRD §5.3
        dict, init=False
    )

    def __init__(self, *args, **kwargs) -> None:                  # 🔵 PRD FR-2
        """tree-sitter-typescript / ruby を register_language する。

        - パッケージ同梱の resources/tree_sitter/<lang>/highlights.scm を読込
        - tree-sitter ロード失敗時は plain text フォールバック (例外を握り潰す)
        """

    def watch_changed_lines(                                      # 🟡 textual パターン
        self,
        old: dict[int, ChangeKind],
        new: dict[int, ChangeKind],
    ) -> None:
        """reactive watcher: refresh() を呼んで再描画をトリガする。"""

    def render_line(self, y: int) -> Strip:                       # 🔵 PRD FR-5
        """super().render_line(y) で base Strip を取得し、
        その行が changed_lines に含まれる場合のみ:
        - gutter 末尾 1 セルにマーカー記号を描画
          (added=▎ 緑 / modified=▎ 青 / deleted=◢ 赤)
        - テキスト部分に component class スタイル (薄背景) を適用
        """
```

#### commands/widgets/file_view_pane.py の差分

```python
# _TEXTAREA_SUPPORTED_LANGUAGES ハードコード削除                  # 🔵 PRD FR-1
# → text_area.available_languages を直接参照する動的判定に置換

# compose() で TextArea → AnnotatedTextArea に差替                # 🔵 PRD FR-6
yield AnnotatedTextArea("", id="text-area", read_only=False)

def _recompute_changed_lines(self) -> None:                       # 🔵 PRD FR-6
    """現在のパスについて get_changed_lines を呼び、
    AnnotatedTextArea.changed_lines に反映する。
    - _current_path が None / _loaded が None → 空辞書を反映
    - 例外時は空辞書を反映 (UI を壊さない)
    """

# load_file 末尾                                                  # 🔵 PRD FR-6
self._recompute_changed_lines()

# save 成功時 (post_message(Saved) の前)                           # 🔵 PRD FR-6
self._recompute_changed_lines()
```

#### services/file_io.py の差分

```python
_LANGUAGE_HINT_MAP: dict[str, str] = {                            # 🔵 PRD FR-3
    ...
    ".sh":  "bash",       # 🔵 既存 "shell" → "bash" に修正 (textual 表記)
    ".bash": "bash",      # 🔵 PRD FR-3
    ".cjs": "javascript", # 🔵 PRD FR-3
    ".mjs": "javascript", # 🔵 PRD FR-3
    ...
}
```

#### commands/tui_app.tcss に追記

```tcss
AnnotatedTextArea > .text-area--added-line    { background: $success 10%; }   /* 🔵 PRD §5.4 */
AnnotatedTextArea > .text-area--modified-line { background: $accent 10%; }
AnnotatedTextArea > .text-area--deleted-line  { color: $error; }
```

### diff hunk パース仕様 (PRD §3 / FR-4 補足)

```
input:
  @@ -10,2 +10,2 @@
  -old line A
  -old line B
  +new line A
  +new line B

→ {10: "modified", 11: "modified"}    # 同数 ± → 全て modified

input:
  @@ -10,0 +11,2 @@
  +added 1
  +added 2

→ {11: "added", 12: "added"}          # b == 0 → 純追加

input:
  @@ -10,2 +9,0 @@
  -deleted 1
  -deleted 2

→ {9: "deleted"}                      # d == 0 → 直前 new 行 (a-1) を deleted マーク
                                      # ※ new-side が 9 なので (9, "deleted") とする
```

実装方針:
- 各 hunk の `-a,b +c,d` をパース
- `+` 行と `-` 行をカウント
- new-side 行 c から d 個に対し、対応する `-` 行があれば modified、無ければ added
- 余った `-` 行 (b > d) は new-side の (c + d) 行 -1 (deleted は直前にマーク) に
  deleted を付与 (VSCode 同等)
- 衝突した場合は `modified > added > deleted` の優先で上書き

## Task Dependency Graph

```
001 (textual[syntax] + 動的判定) ─┐
                                   ├─▶ 004 (AnnotatedTextArea 骨組み) ─┐
003 (tree-sitter deps + scm 同梱) ─┘                                   │
                                                                        ├─▶ 007 (render_line) ─┐
002 (LANGUAGE_HINT_MAP 拡張)                                            │                       │
                                                                        │                       │
005 (_parse_diff_hunks) ─▶ 006 (get_changed_lines) ─────────────────────┤                       ├─▶ 009 (FileViewPane 統合) ─▶ 010 (統合スモーク)
                                                                        │                       │
008 (tcss component classes) ───────────────────────────────────────────┴───────────────────────┘
```

タスク数: 10 (PRD T1-V1-01 〜 T1-V1-12 を機能粒度で再編)

| ID  | タイトル                                                       | priority | complexity | depends      |
|-----|---------------------------------------------------------------|----------|-----------|---------------|
| 001 | pyproject.toml: textual[syntax] 移行 + 動的言語判定            | 1        | low       | -             |
| 002 | services/file_io.py: _LANGUAGE_HINT_MAP 拡張                   | 2        | low       | -             |
| 003 | tree-sitter-typescript / ruby 依存追加 + highlights.scm 同梱   | 1        | medium    | 001           |
| 004 | AnnotatedTextArea 骨組み + register_language                   | 2        | medium    | 001, 003      |
| 005 | git_info._parse_diff_hunks 純粋関数 + テスト                   | 1        | medium    | -             |
| 006 | git_info.get_changed_lines (subprocess 統合)                   | 2        | low       | 005           |
| 007 | AnnotatedTextArea.render_line (gutter マーカー＋行背景)         | 2        | high      | 004           |
| 008 | tui_app.tcss: text-area-- 系 component class 定義              | 3        | low       | -             |
| 009 | FileViewPane を AnnotatedTextArea へ統合                       | 2        | medium    | 006, 007, 008 |
| 010 | 統合スモークテスト (色付け + マーカー + 保存後再計算)           | 3        | medium    | 009           |

## Cross-Plan Dependencies

- 親 [`ai-tui-explorer`](../ai-tui-explorer/plan.md) で実装された `FileViewPane`
  (`commands/widgets/file_view_pane.py`) を拡張する形。既存の dirty/save/Diff タブ
  挙動 (TASK-008/009) は完全保持する (NFR-001 維持)。
- [`tree-git-status-color`](../tree-git-status-color/plan.md) と同じ `git_info`
  サービスに追記する形。既存 `get_status_map` / `compute_dirty_dirs` には触らない。

## Risks (PRD §8 抜粋)

- 🟡 `textual[syntax]` の wheel が CI/開発環境で解決できない → `uv sync` ログで確認、
  問題発生時は `optional extra` 化を検討 (フェーズ2)
- 🟡 `render_line` override が textual minor version で破綻 → `textual>=8.2,<9` で pin、
  回帰テスト (010) で検出
- 🟡 highlights.scm のライセンス (MIT/Apache-2.0) → `THIRD_PARTY_NOTICES.md` に出典記載
