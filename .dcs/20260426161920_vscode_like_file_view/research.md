# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 16:25:00

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 FileViewPane の実装構造

**実施日時**: 2026-04-26 16:19
**目的**: 現状のシンタックスハイライト・行番号・diff 表示の実装把握

### 調査方法
- Read で `src/aidd_fv/commands/widgets/file_view_pane.py` を読了
- Read で `src/aidd_fv/services/git_info.py` を読了
- Read で `src/aidd_fv/services/file_io.py` を読了

### 調査結果

#### View タブ（行番号 / シンタックスハイライト）
- Textual の `TextArea` を使用（`file_view_pane.py:100`）
- 行番号は TextArea の組込み機能で標準表示
- `text_area.language` に文字列を設定するとシンタックスハイライト適用
- `_TEXTAREA_SUPPORTED_LANGUAGES`（`file_view_pane.py:31-49`）に列挙された 15 言語のみ受付
  - bash, css, go, html, java, javascript, json, markdown, python, regex, rust, sql, toml, xml, yaml
- `detect_language_hint()` は 17 拡張子をマップ（`file_io.py:70-88`）
  - `.ts/.tsx → typescript`, `.rb → ruby`, `.sh → shell` は TextArea 未対応のため `language=None` フォールバック

#### Diff タブ
- `Static` ウィジェットに Rich の `Syntax(diff_text, "diff", theme="monokai")` をレンダ（`file_view_pane.py:206`）
- `git diff -- <path>` の出力をそのまま色付きで表示（unstaged のみ）

#### Git サービス
- `git_info.get_diff(cwd, path)` で 単一パスの unstaged diff（`git diff -- <path>`）を取得
- ステージ済みの diff（`--cached`）取得 API は未実装

---

## 調査2: Textual TextArea のカスタマイズ可能性

**実施日時**: 2026-04-26 16:23
**目的**: gutter のカスタム描画、変更行ハイライト、言語追加登録の実現性

### 調査方法
- `textual==8.2.4` の `widgets/_text_area.py` ソース読了
- `TextArea.__dict__` の公開 API 列挙
- `_tree_sitter.py` のローダー仕様確認

### 調査結果

#### 言語拡張 API
- `TextArea.register_language(name: str, language: tree_sitter.Language, highlight_query: str)` で任意言語を登録可能
- 内部実装: `from textual._tree_sitter import TREE_SITTER, get_language`
  - `tree_sitter` パッケージが import 可能なら `TREE_SITTER=True`
  - `get_language("python")` は `tree_sitter_python` パッケージを `import_module` し `Language(module.language())` で取得

#### Textual の syntax extra
- `textual[syntax]` の追加で以下が入る:
  - `tree-sitter>=0.25.0`
  - `tree-sitter-{bash,css,go,html,java,javascript,json,markdown,python,regex,rust,sql,toml,xml,yaml}`
- typescript / ruby / shell（bash≠sh）は extra に含まれない → 個別 add 必要

#### gutter / 行レンダリング
- `render_line(y: int) -> Strip` を override 可能（`_text_area.py:1203`）
- gutter 部分の幅は `gutter_width` プロパティ
- gutter 内のレンダリングは `_text_area.py:1427-1444` 付近で `text-area--gutter` / `text-area--cursor-gutter` style class を使用
- COMPONENT_CLASSES: `text-area--gutter`, `text-area--cursor-line`, `text-area--cursor-gutter`, etc.（CSS でスタイル可）

#### 行背景色（変更行ハイライト）
- `highlight_cursor_line` reactive で「カーソル行」のみハイライト
- 任意行の背景色変更は `render_line` の override が必要
- `_text_area.py:1485` で `cursor_row == line_index` で cursor_line_style を適用 → ここを「変更行集合」に拡張する形が最小変更

---

## 調査3: 現環境での tree-sitter 状態（重要）

**実施日時**: 2026-04-26 16:25
**目的**: 実際にシンタックスハイライトが動いているか確認

### 調査方法
```bash
uv run python -c "from textual._tree_sitter import TREE_SITTER, get_language; \
  print('TREE_SITTER:', TREE_SITTER); \
  print('get_language(python):', get_language('python'))"
```

### 結果（重大）
```
TREE_SITTER: False
get_language(python): None
get_language(typescript): None
```

### 解釈
- **現プロジェクトの依存に `tree-sitter` が無い** → tree-sitter 自体が import 不可
- `textual>=8.2,<9` のみで `textual[syntax]` extra が指定されていない
- そのため `text_area.language = "python"` を設定しても、内部で `get_language("python")` が `None` を返し plain text にフォールバック
- **= 現状、どの拡張子のファイルを開いても色付けされていない**

これがユーザーの違和感「languageが自動設定されてないのが気になる」の真の原因。
表面上は `_TEXTAREA_SUPPORTED_LANGUAGES` でフィルタしてるが、それ以前に tree-sitter 不在で全滅。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - シンタックスハイライト: `textual[syntax]` を依存追加するだけで 15 言語が即動く
  - 言語拡充（typescript/ruby/shell）: `tree-sitter-typescript`等を `uv add` で追加可
  - gutter / 行背景色カスタマイズ: `render_line` override で実装可能

### リスク
1. **wheel が無い環境**: tree-sitter は C 拡張、Python 3.12 の macOS arm64 用 wheel は提供されているはず（要 `uv add` 試行）
2. **register_language 用の highlight_query**: typescript / ruby は Textual に含まれないため、各言語の `highlight.scm` を別途用意が必要（tree-sitter-ts のリポから借用可）
3. **render_line override の API 安定性**: textual 内部 API（`_render_line`, `_get_line_style`）に依存すると minor バージョンアップで壊れる可能性
4. **大ファイルでの diff 計算**: 行ごとの変更マーカー集合計算は save 後/明示的 reload のみに限定する

### 推奨アプローチ
**段階実装**:

#### フェーズ1: ハイライト復活（最小・最大効果）
- `pyproject.toml` の textual に `[syntax]` extra を追加（`textual[syntax]>=8.2,<9`）
- `_TEXTAREA_SUPPORTED_LANGUAGES` を `available_languages` 動的取得に変更
- これだけで 15 言語のシンタックスハイライトが即時有効化

#### フェーズ2: 言語拡充
- `uv add tree-sitter-typescript tree-sitter-ruby` 等
- TextArea サブクラスで起動時に `register_language` を呼ぶ
- `_LANGUAGE_HINT_MAP` を拡張

#### フェーズ3: 変更行マーカー（VSCode風 gutter + 行背景）
- `GitInfoService.get_changed_lines(cwd, path) -> set[int]` 新規追加
  - `git diff HEAD --unified=0 -- <path>` を hunk header `@@ -a,b +c,d @@` でパースし新側行番号集合を返す
  - unstaged + staged 両方カバー（HEAD 比較）
- `FileViewPane` 内に TextArea サブクラスを配置
  - `gutter_width` を override して幅 +2 確保
  - `render_line` を override し、変更行は gutter 末尾に `▎`（縦バー）を緑/青で描画
  - 変更行の背景色は `text-area--changed-line` 風の component class を新設し CSS で薄色指定
- 保存成功時 `Saved` 後と `reload()` 時に変更行集合を再計算

---

## 関連ファイル
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)
- [src/aidd_fv/services/git_info.py](../../src/aidd_fv/services/git_info.py)
- [src/aidd_fv/services/file_io.py](../../src/aidd_fv/services/file_io.py)
- [pyproject.toml](../../pyproject.toml)
- `.venv/lib/python3.12/site-packages/textual/widgets/_text_area.py`（参考）
- `.venv/lib/python3.12/site-packages/textual/_tree_sitter.py`（参考）

---

*調査結果は時系列順に記録されています。*
