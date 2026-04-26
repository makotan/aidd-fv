---
plan_name: vscode-file-view-phase2
mode: lightweight
parent_plan: vscode-like-file-view
created: 2026-04-26
---

# Plan: vscode-file-view-phase2

親 Plan [`vscode-like-file-view`](../vscode-like-file-view/plan.md)
([verify-2026-04-26](../vscode-like-file-view/reports/verify-2026-04-26.md)) で
残った Phase 2 課題と要確認事項を解消するための後追い Plan。

## Requirements Summary

親 Plan の verify レポートで残存している以下を解消する:

1. **tree-sitter ABI 整合 (最優先)**: `tree-sitter-typescript` /
   `tree-sitter-ruby` が返す `PyCapsule` を textual の `Parser(self.language)`
   が受理せず TypeError を発生させ、`AnnotatedTextArea._register_extra_languages`
   の例外フォールバックで plain text 表示にとどまっている。E2E 2 件は skip 中。
2. **textual API 依存箇所の防御的テスト**: `gutter_width`, `Strip.divide/crop/
   adjust_cell_length/join`, `register_language`, `available_languages`,
   `get_component_rich_style` などの textual 公開 API に依存しており、
   minor バージョン上げで破綻するリスクがある (verify レポートで 🟡)。
3. **`_parse_diff_hunks` 不均等 hunk の VSCode 整合**: b!=d (両方 >0) の hunk で
   「先頭 min(b,d) modified、余り d 行 added、余り b 行 deleted を c+min(b,d)-1 に
   付与」と実装したが、VSCode の git diff gutter ロジックと完全一致するかは
   未検証。
4. **highlights.scm のライセンス文書整備**: `THIRD_PARTY_NOTICES.md` は雛形が
   あるが、出典の commit ハッシュ / 取得日付 / LICENSE 全文の正確性が要確認。

### スコープ外

- pytest-cov の追加 (Fix Cycle 1 で対応済)
- wheel duplicate-name (Fix Cycle 1 で対応済)
- inline diff / Lint マーカー / Mini-map (親 Plan の非スコープを継承)

## Design Overview

### Scope A: TS/Ruby ハイライト実動作化

#### 問題分析

```
tree_sitter_typescript.language_typescript()  ─▶ PyCapsule
tree_sitter_ruby.language()                   ─▶ PyCapsule
        │
        ▼ self.register_language("typescript", capsule, scm)
TextArea.register_language: 内部で _build_highlight_query を呼ぶ
        │
        ▼ user が text_area.language = "typescript" を設定
TextArea._set_document → SyntaxAwareDocument が
  tree_sitter.Parser(language) を実体化
        │
        ▼  tree_sitter.Parser は tree_sitter.Language インスタンスを期待。
           PyCapsule を直接渡すと TypeError。
```

#### 解決アプローチ (impl 時に試行錯誤)

1. **`tree_sitter.Language(capsule, name)` でラップ** (本命)
   - `tree-sitter` (python wrapper) >= 0.21 では `Language(capsule, name)`
     コンストラクタで PyCapsule をラップして `Language` 型に変換できる。
   - `register_language` に渡す前に `Language(tst.language_typescript(),
     "typescript")` 等でラップする。
2. **textual / tree-sitter-* バージョン整合**
   - `textual[syntax]>=8.2,<9`、`tree-sitter-typescript>=0.23`、
     `tree-sitter-ruby>=0.23` の組合せで動かない場合、
     `uv add 'tree-sitter>=0.23,<0.24' 'textual[syntax]>=8.2,<9'` 等で
     具体バージョンを pin する。
3. **textual ソース確認**
   - `.venv/lib/python3.12/site-packages/textual/_tree_sitter.py` または
     `textual/document/_syntax_aware_document.py` を Read し、Parser 生成時に
     何型を期待しているか確認する。

#### ゴール

- `AnnotatedTextArea._register_extra_languages` 内で TS/Ruby 言語が
  `text_area.available_languages` に追加され、`text_area.language =
  "typescript"` を設定しても TypeError が出ない。
- `tests/test_vscode_like_file_view_e2e.py::test_typescript_file_gets_syntax_highlight` /
  `test_ruby_file_gets_syntax_highlight` の skip ガードを必要最小限化し、
  通常開発環境では skip されない。

### Scope B: textual API 依存契約テスト

`AnnotatedTextArea.render_line` は以下の textual API に依存している。
それぞれをピンポイント単体テストで回帰検出する:

| API | 利用箇所 | 検査内容 |
|-----|----------|----------|
| `TextArea.gutter_width` | `render_line` で gutter 幅取得 | 数値返却・>=0 |
| `Strip.divide(cuts)` | gutter / text 分割 | 戻り値が list[Strip] |
| `Strip.crop` | 既存利用箇所あれば | 戻り値が Strip |
| `Strip.adjust_cell_length(n)` | 行幅補正 | 戻り値が Strip、cell_length 一致 |
| `Strip.join([strips])` | gutter+marker+text 結合 | 戻り値が Strip |
| `Strip.apply_style(style)` | text に component_style 適用 | 戻り値が Strip |
| `TextArea.register_language(name, lang, scm)` | TS/Ruby 登録 | 呼出可能 |
| `TextArea.available_languages` | 登録結果検証 | iterable, "python" 含む |
| `Widget.get_component_rich_style(name, default=...)` | スタイル解決 | default キーワード受理 |

新規ファイル `tests/test_textual_api_contract.py` に集約する。
失敗時は textual の minor バージョン上げが疑わしいことを assertion message
に含める。

### Scope C: _parse_diff_hunks の VSCode 整合

#### 調査ステップ

1. **VSCode 実装調査**: WebFetch で VSCode の git diff gutter 実装
   (`vs/workbench/contrib/scm/browser/dirtydiffDecorator.ts` 等) と、
   monaco-editor の `IModelDeltaDecoration` で diff を表示するロジックを参照。
2. **比較表作成**: 7 パターンの hunk を `docs/dev/plans/vscode-file-view-phase2/
   diff-hunk-spec.md` に表として残し、現実装と VSCode の挙動を突き合わせる。

#### 比較対象パターン (7 ケース)

| # | hunk | 説明 | 現実装期待 | VSCode 期待 |
|---|------|------|------------|-------------|
| 1 | `@@ -10,2 +10,2 @@` (b=d=2) | 同数 | {10,11: modified} | (要調査) |
| 2 | `@@ -10,0 +11,2 @@` (b=0,d=2) | 純追加 | {11,12: added} | (要調査) |
| 3 | `@@ -10,2 +9,0 @@` (b=2,d=0) | 純削除 | {9: deleted} | (要調査) |
| 4 | `@@ -10,1 +10,3 @@` (b=1,d=3) | 1行を3行に変更 | {10:modified, 11,12:added} | (要調査) |
| 5 | `@@ -10,3 +10,1 @@` (b=3,d=1) | 3行を1行に変更 | {10:modified} (deleted は同位置で衝突→上書きされる) | (要調査) |
| 6 | `@@ -10,2 +10,3 @@` (b=2,d=3) | 2行→3行 | {10,11:modified, 12:added} | (要調査) |
| 7 | `@@ -1 +0,0 @@` (b=1,d=0,c=0) | 先頭削除 | {1:deleted} (max(c,1)) | (要調査) |

#### ゴール

- 差異あり → 実装更新 + 既存テスト (`tests/test_git_info_diff_hunks.py`) 更新。
- 差異なし → `_parse_diff_hunks` の docstring に「VSCode 同等仕様」と明記し、
  `diff-hunk-spec.md` を成果物として残す。

### Scope D: ライセンス文書整備

#### ゴール

`THIRD_PARTY_NOTICES.md` に以下を追記/確認:

- `tree-sitter-typescript` / `tree-sitter-ruby` の **公式 LICENSE 全文** が
  upstream の現行ファイルと一致していること。
- 同梱した `highlights.scm` の **commit ハッシュ** と **取得日付**。
- 取得元 URL を `raw.githubusercontent.com/.../<commit>/queries/highlights.scm`
  形式で記載し、後から再現可能にする。

WebFetch で取得し追記する。

## Task Dependency Graph

```
001 (tree-sitter API 互換調査 + PyCapsule ラップ実装) ─▶ 002 (E2E skip 解除)
003 (textual API 契約テスト)                          (独立)
004 (_parse_diff_hunks VSCode 整合)                   (独立)
005 (THIRD_PARTY_NOTICES 整備)                        (独立)
```

| ID  | タイトル                                                  | priority | complexity | depends |
|-----|-----------------------------------------------------------|----------|------------|---------|
| 001 | tree-sitter API 互換調査と PyCapsule ラップ実装          | 1        | high       | -       |
| 002 | TS/Ruby ハイライト E2E skip 解除                          | 3        | low        | 001     |
| 003 | textual API 依存契約テスト追加                            | 2        | medium     | -       |
| 004 | `_parse_diff_hunks` の VSCode 整合調査と仕様明文化       | 2        | medium     | -       |
| 005 | `THIRD_PARTY_NOTICES.md` にライセンス全文と取得情報を追加 | 4        | low        | -       |

## Cross-Plan Dependencies

- 親 [`vscode-like-file-view`](../vscode-like-file-view/plan.md) の以下ファイルを
  直接編集する:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py`
    (`_register_extra_languages` を更新)
  - `src/aidd_fv/services/git_info.py` (`_parse_diff_hunks` の docstring か
    実装を更新)
  - `tests/test_vscode_like_file_view_e2e.py`
    (`_tree_sitter_language_usable` の skip ガード調整)
  - `tests/test_git_info_diff_hunks.py` (差異が見つかれば更新)
  - `THIRD_PARTY_NOTICES.md` (ライセンス全文 + commit ハッシュ追加)
- 親 Plan の verify レポートが定義した「Phase 2 残課題」を本 Plan で消化する。

## Risks

- 🟡 `tree_sitter.Language(capsule, name)` API は `tree-sitter` Python wrapper
  バージョンに依存する。`>=0.21` で導入され、`>=0.23` では引数順序が変わる
  可能性あり。Implementation Notes でバージョン別フォールバックを明記する。
- 🟡 textual の内部実装変更 (Parser 期待型) で、Language ラップしても
  別の TypeError が出る可能性。その場合は textual バージョン pin を緩めるか、
  textual のソース読みで期待型を再特定する必要がある。
- 🟢 Scope B/C/D は外部依存が緩く、低リスク。

## Success Criteria

- 全タスク完了後、`uv run pytest` で skip が 0 (もしくは tree-sitter wheel
  が無い CI 環境のみ skip) になり、TS/Ruby ハイライトが実動作する。
- `tests/test_textual_api_contract.py` が追加され、現バージョンで全 pass する。
- `_parse_diff_hunks` の挙動が VSCode と一致する (もしくは差異が文書化されて
  いる) 状態で diff-hunk-spec.md が docs に存在する。
- `THIRD_PARTY_NOTICES.md` に commit ハッシュと取得日付が記載されている。
