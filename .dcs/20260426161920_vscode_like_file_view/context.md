# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 16:30:00

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv の TUI で、中央ペインの FileViewPane を VSCode 風エディタに強化する。

ユーザーの本音（追加発言）:
> languageが自動設定されてないのが気になるのかも

調査の結果、ユーザーの違和感の**真の原因**は、依存に `tree-sitter` が無いため**現状全てのファイルでシンタックスハイライトが効いていない**こと。これを起点に「拡張子色付け / 行表示 / 変更箇所」の三点を整理する。

---

## ユーザーストーリー

### As a aidd-fv の利用者（開発者）
I want to View タブで拡張子に合った色付け、行番号、変更マーカーを VSCode のように確認したい
So that ファイル内容と最近の変更を一目で把握しながら編集を続けられる

---

## 要件定義

### 機能要件

#### FR-1: 拡張子別シンタックスハイライト（自動 language 設定）
- **動機**: 現状 tree-sitter 不在で色付けが全く効いていない
- **必須**:
  - `textual[syntax]` extra を依存に追加 → 15 言語が動作
  - `_TEXTAREA_SUPPORTED_LANGUAGES` を `TextArea.available_languages` から動的取得（ハードコード解消）
- **拡張**:
  - `tree-sitter-typescript`, `tree-sitter-ruby`, `tree-sitter-bash`(sh.alias) 等を追加
  - サブクラスの `__init__` で `register_language()` を呼ぶ（highlight_query は各リポから借用）
- **優先度**: 高

#### FR-2: 行番号表示
- **動機**: 既に表示済み。ユーザー要望は実質 FR-1 / FR-3 の付随要素
- **必須**: 現状維持（`show_line_numbers=True` 既定）
- **オプション**: 行番号開始位置や、変更行の番号色変更
- **優先度**: 低（現状で要件達成）

#### FR-3: 変更箇所マーカー（VSCode 風 gutter + 行背景色）
- **動機**: View タブで diff 情報を一目で見たい
- **必須**:
  - `GitInfoService.get_changed_lines(cwd, path) -> set[int]` を新規追加
    - `git diff HEAD --unified=0 -- <path>` で unstaged + staged の合算
    - hunk header `@@ -a,b +c,d @@` をパースして新側行番号 1-based の集合を返す
  - `FileViewPane` 内で TextArea サブクラスを使用
    - `gutter_width` を +1〜+2 拡張
    - `render_line()` を override し、変更行の gutter 末尾に `▎` を描画
    - 変更行は背景色を薄く着色（`text-area--changed-line` component class 新設）
  - load_file / reload / save 成功時に変更行集合を再計算
- **優先度**: 高

### 非機能要件
- ファイル選択 100ms ガイドライン（NFR-001）を維持
- 変更行集合の計算は git CLI 1 回（`git diff HEAD`）で十分
- render_line override は textual 内部 API への依存を最小化（公式の `Strip`, `Segment` のみ使用）

---

## 技術的考慮事項

### 既存システムとの統合
- **`pyproject.toml`**: `textual` → `textual[syntax]` への移行（依存追加）
- **`file_view_pane.py`**:
  - `_TEXTAREA_SUPPORTED_LANGUAGES` ハードコード削除
  - TextArea サブクラス（`AnnotatedTextArea`等）を新設し、`changed_lines: set[int]` reactive を持たせる
  - `compose()` で TextArea ではなくサブクラスを yield
  - `load_file` / `reload` / `save` 成功時に `_recompute_changed_lines()` を呼ぶ
- **`git_info.py`**:
  - `get_changed_lines(cwd: Path, path: Path) -> set[int]` 純粋関数として追加
  - hunk parser ヘルパも追加（テスト容易な純粋関数として）
- **`file_io.py`**:
  - `_LANGUAGE_HINT_MAP` を拡張（`.sh→bash`, `.tsx→typescript` 等）

### 技術スタック
- **Textual 8.2** の `TextArea`（編集機能維持）
- **tree-sitter** 経由の Pygments 互換ハイライト
- subprocess + git CLI（既存の `_run_git` パターン踏襲）

### 制約条件
- TextArea の internal API（`_render_line` 内のスタイル取り回し）への依存は最小限に
- typescript / ruby 用 highlight_query は別途維持（ファイル同梱）

---

## ユーザーインターフェース

### 画面・機能一覧
1. **View タブ（編集可）**
   - 行番号 + シンタックスハイライト + gutter マーカー + 変更行背景
2. **Diff タブ（既存）**
   - 既存の Rich.Syntax 表示を維持

### gutter レイアウト案
```
   1 │   def hello():       ← 通常行
   2 │▎      print("hi")    ← 変更行（▎は緑/青）
   3 │       return 0       ← 通常行
   4 │▎  def added():       ← 追加行（▎は緑）
```

---

## 疑問点・未解決事項

- [x] View タブを Read-only にするか → **編集維持で全要件達成可能。撤回提案**（要ユーザー確認）
- [x] 変更箇所表示: gutter + 行背景色 → **採用**
- [x] 拡張子色付けスコープ: View 内シンタックス → **採用**
- [x] diff スコープ: unstaged + staged → **`git diff HEAD` で実装**
- [ ] tree-sitter-typescript 等の追加を MVP に含めるか、フェーズ2 に分けるか
- [ ] gutter マーカーの色: 単色（変更=青）か、追加/削除/変更を分ける（緑/赤/青）か
- [ ] highlight_query の入手方法（tree-sitter 公式 vs Textual の同梱コピー）
