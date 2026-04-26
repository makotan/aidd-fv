# PRD: VSCode 風ファイル表示強化（シンタックス / 行番号 / 変更マーカー）

**作成日**: 2026-04-26
**最終更新**: 2026-04-26
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv の中央ペイン `FileViewPane` の View タブを VSCode 風に強化する。
具体的には、(1) 拡張子に応じたシンタックスハイライトの確実な動作、(2) 行番号表示、
(3) Git 変更行の gutter マーカー＋背景色、を提供する。

### 背景と目的
現環境では `tree-sitter` が依存に含まれておらず、`text_area.language` に値を設定しても
内部の `get_language()` が `None` を返すため、**全てのファイルでシンタックスハイライトが
無効化されている**ことが調査で判明した。ユーザーの違和感（「language が自動設定
されてない」）の根本原因はここにある。同時に「Git 変更行を View タブで一目で見たい」
という生産性要件もあり、これらを併せて改善する。

### 期待される成果
- 拡張子から自動でシンタックスハイライトが適用され、視認性が向上
- TypeScript / Ruby など現状未対応の言語も色付け
- Git の変更行が View タブで gutter と背景色で一目把握できる
- Diff タブと併せ、編集中の差分認識が VSCode 並に向上

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv の利用者（開発者）
I want to View タブで拡張子別のシンタックスハイライト・行番号・Git 変更マーカーを
     VSCode のように同時に確認したい
So that ファイル内容と最近の変更を一目で把握しながら編集を続けられる
```

### セカンダリーユーザーストーリー
```
As a TypeScript / Ruby を扱う開発者
I want to .ts / .rb ファイルでも色付けされた表示を見たい
So that 言語に関わらず一貫した編集体験を得られる
```

---

## 3. 機能要件

### 3.1 MVP 範囲

#### 必須機能

1. **FR-1: シンタックスハイライト基盤の復活**
   - **説明**: `pyproject.toml` の `textual` 依存を `textual[syntax]` 系に置き換え、
     tree-sitter と 15 言語の grammar を有効化する。
   - **受け入れ基準**:
     - [ ] `python -c "from textual._tree_sitter import TREE_SITTER; print(TREE_SITTER)"` が `True` を出力
     - [ ] .py / .md / .json / .toml ファイルを開くと色付けされる
     - [ ] `_TEXTAREA_SUPPORTED_LANGUAGES` ハードコードを `TextArea.available_languages` ベースの動的取得に置換
   - **優先度**: 高
   - **見積もり**: S（0.5日）

2. **FR-2: TypeScript / Ruby 言語の追加登録**
   - **説明**: `tree-sitter-typescript`, `tree-sitter-ruby` を依存追加し、
     TextArea サブクラスの `__init__` で `register_language()` を呼ぶ。
     highlight_query は各 tree-sitter リポジトリの公式 `highlights.scm` を同梱する。
   - **受け入れ基準**:
     - [ ] .ts / .tsx ファイルで TypeScript ハイライトが効く
     - [ ] .rb ファイルで Ruby ハイライトが効く
     - [ ] `_LANGUAGE_HINT_MAP` に `.tsx → typescript` 等が含まれる
     - [ ] highlight_query ファイルは `src/aidd_fv/resources/tree_sitter/<lang>/highlights.scm` に同梱
   - **優先度**: 高
   - **見積もり**: M（1日）

3. **FR-3: 拡張子マップの整備**
   - **説明**: `_LANGUAGE_HINT_MAP` を見直し、
     - `.sh / .bash → bash`（既存 `shell` を `bash` 別名に修正）
     - `.cjs / .mjs → javascript`
     - `.kt → kotlin`（未対応の場合は None だが拡張子認識のフックは設置）
     などのエントリを追加。
   - **受け入れ基準**:
     - [ ] `detect_language_hint(Path("a.sh"))` が `"bash"` を返す
     - [ ] 既存の python/json/yaml 等のマッピングは破壊しない
   - **優先度**: 中
   - **見積もり**: S（0.5日）

4. **FR-4: Git 変更行の集合取得サービス**
   - **説明**: `git_info.py` に `get_changed_lines(cwd: Path, path: Path) -> dict[int, ChangeKind]`
     を新規追加。`ChangeKind` は `"added" | "modified" | "deleted"` の Literal。
     - 内部で `git diff HEAD --unified=0 -- <path>` を呼び、unstaged + staged 合算を取得
     - hunk header `@@ -a,b +c,d @@` をパースし、新側の各行が added / modified を判定
       （旧側に対応行が無ければ added、有れば modified）
     - 削除行は新側の直前行に `deleted` をマーク（VSCode と同等）
   - **受け入れ基準**:
     - [ ] 純粋関数 `_parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]` を分離しテスト可能
     - [ ] 非 git / 変更なし / ファイル未追跡 → 空辞書
     - [ ] `git diff HEAD` を 1 回だけ呼ぶ（unstaged と staged を別々に呼ばない）
   - **優先度**: 高
   - **見積もり**: M（1日）

5. **FR-5: AnnotatedTextArea サブクラス（gutter マーカー＋行背景）**
   - **説明**: `widgets/annotated_text_area.py` に TextArea サブクラスを新設。
     - `changed_lines: reactive[dict[int, ChangeKind]]` を持つ
     - `render_line(y: int)` を override し、変更行に対して:
       - gutter 末尾 1 セルに記号を描画（added=`▎` 緑 / modified=`▎` 青 / deleted=`◢` 赤）
       - 行のテキスト部分に薄い背景色を適用
     - component class を 3 つ追加: `text-area--added-line` / `text-area--modified-line` / `text-area--deleted-line`
   - **受け入れ基準**:
     - [ ] 変更行で gutter に色付き縦バー / 三角が表示される
     - [ ] 変更行の背景色が薄く着色される
     - [ ] 変更行が無いファイルでは挙動が現状の TextArea と同一
     - [ ] 編集機能（Ctrl+S 保存、テキスト編集）は引き続き動作
   - **優先度**: 高
   - **見積もり**: L（2日）

6. **FR-6: FileViewPane との統合**
   - **説明**: `file_view_pane.py` を AnnotatedTextArea を使うよう改修。
     - `compose()` で AnnotatedTextArea を yield
     - `load_file()` 末尾で `_recompute_changed_lines()` を呼ぶ
     - `reload()` / `save()` 成功後にも再計算
     - `_recompute_changed_lines()`: `git_info.get_changed_lines()` を呼び、結果を AnnotatedTextArea に反映
   - **受け入れ基準**:
     - [ ] ファイル選択 → ハイライト＋変更マーカーが表示される
     - [ ] 編集して未保存状態 → 変更マーカーは load 時のスナップショット維持
     - [ ] Ctrl+S で保存後 → 変更マーカー再計算（保存内容が HEAD と一致した行はマーカー消える）
     - [ ] ファイル選択 100ms ガイドライン（NFR-001）を破らない
   - **優先度**: 高
   - **見積もり**: M（1日）

#### 除外する機能（将来的に実装予定）
- inline diff 表示（行ごとに old/new を並べる） - 理由: VSCode でもデフォルトオフ。MVPで不要
- ステージ行 / 未ステージ行の色分け - 理由: VSCode は単色。要望が出たら追加
- Lint / 型エラーマーカー - 理由: aidd-fv のスコープ外
- Mini-map（VSCode 右側のサムネイル） - 理由: TUI で視認性ゲイン少
- 編集中のリアルタイム diff 更新 - 理由: 大ファイルで負荷高、save 後の再計算で十分

### 3.2 フェーズ2 以降の機能
- Kotlin / Swift / C/C++ など追加言語の対応
- 行番号の VSCode 風スタイル（カーソル行は強調、他行は薄く）
- 折りたたみ（code folding）
- inline blame 表示

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: ファイル選択から View タブ描画完了まで 100ms 以内（NFR-001 維持）
- **git diff 呼出**: ファイル切替・保存時のみ。編集中は呼ばない
- **大ファイル対応**: 既存の `MAX_FILE_SIZE_BYTES = 2MB` を踏襲、超えるファイルでは変更マーカーは無効化（プレースホルダ表示）

### 4.2 セキュリティ
- git の subprocess 呼出は既存の `_run_git()` パターンを踏襲（`shell=False`、argv 渡し）
- highlight_query ファイルはパッケージ内同梱で改ざん非依存

### 4.3 可用性・信頼性
- 非 git ディレクトリ / ファイル未追跡 → 変更マーカー無し（エラー無し）
- tree-sitter インストール失敗環境（古い OS など）→ `TREE_SITTER=False` フォールバック、color なしの plain text 表示

### 4.4 保守性・拡張性
- `render_line()` override は textual 公式 API（`Strip`, `Segment`, COMPONENT_CLASSES）のみ使用
- `_render_line()` などアンダースコアの内部 API は呼ばない
- 純粋関数（`_parse_diff_hunks`, `detect_language_hint`）は単体テスト可能な形に分離
- テストカバレッジ目標: 新規追加コードは 90%以上

---

## 5. 技術仕様

### 5.1 アーキテクチャ

```
┌─────────────────────────────────────────────┐
│  FileViewPane (file_view_pane.py)           │
│  ┌──────────────────────────────────────┐   │
│  │ TabbedContent                         │   │
│  │  ├─ View tab                          │   │
│  │  │   └─ AnnotatedTextArea ◀── 新規   │   │
│  │  └─ Diff tab (既存)                   │   │
│  │      └─ Static + Rich.Syntax          │   │
│  └──────────────────────────────────────┘   │
└──────┬──────────────────────────────────────┘
       │ 利用
       ▼
┌──────────────────────┐  ┌─────────────────────┐
│ GitInfoService       │  │ FileIOService       │
│  + get_changed_lines │  │  detect_language    │
│    ▲ 新規            │  │  _LANGUAGE_HINT_MAP │
└──────────────────────┘  └─────────────────────┘
```

#### コンポーネント
- **AnnotatedTextArea**: TextArea サブクラス、gutter とライン背景に Git 変更状態を描画
- **GitInfoService 拡張**: `get_changed_lines` を追加（diff hunk 解析含む）
- **FileIOService**: `_LANGUAGE_HINT_MAP` 拡張のみ

### 5.2 データモデル

#### 新規型
```python
# git_info.py
ChangeKind = Literal["added", "modified", "deleted"]

def get_changed_lines(cwd: Path, path: Path) -> dict[int, ChangeKind]:
    """new-side line number (1-based) → ChangeKind の辞書を返す。

    - 非 git / 未追跡 / 変更なし → 空辞書
    - `git diff HEAD --unified=0 -- <path>` を 1 回呼出
    - hunk parser は `_parse_diff_hunks(diff_text)` に分離（純粋関数）
    """
```

```python
# annotated_text_area.py
class AnnotatedTextArea(TextArea):
    """変更行マーカー付き TextArea。"""

    changed_lines: reactive[dict[int, ChangeKind]] = reactive(dict, init=False)

    COMPONENT_CLASSES = TextArea.COMPONENT_CLASSES | {
        "text-area--added-line",
        "text-area--modified-line",
        "text-area--deleted-line",
    }

    def render_line(self, y: int) -> Strip: ...
```

#### 既存型の変更
- `_TEXTAREA_SUPPORTED_LANGUAGES`: 削除（`text_area.available_languages` を直接参照）
- `_LANGUAGE_HINT_MAP`: エントリ追加（.sh→bash 修正、.tsx/.cjs/.mjs 追加）

### 5.3 API 設計

新規 Python API:
- `git_info.get_changed_lines(cwd: Path, path: Path) -> dict[int, ChangeKind]`
- `git_info._parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]`（純粋関数、テスト用）
- `widgets.annotated_text_area.AnnotatedTextArea(TextArea)` クラス

### 5.4 UI/UX設計

#### gutter レイアウト（VSCode 風）
```
   1 │   def hello():       ← 通常行（gutter は line_number のみ）
   2 │▎      print("hi")    ← modified（青の▎、行背景: 薄青）
   3 │       return 0       ← 通常行
   4 │▎  def added():       ← added（緑の▎、行背景: 薄緑）
   5 │◢      pass           ← deleted がこの行の直前にあった（赤◢のみ、背景なし）
```

#### CSS（tcss）追加
```css
AnnotatedTextArea {
  /* added: 薄い緑 */
  & > .text-area--added-line { background: $success 10%; }
  /* modified: 薄い青 */
  & > .text-area--modified-line { background: $accent 10%; }
  /* deleted: gutter のみ赤 */
  & > .text-area--deleted-line { color: $error; }
}
```

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: 基盤整備（見積もり: 1日）
1. **TASK-V1-01**: `pyproject.toml` を `textual[syntax]>=8.2,<9` に変更し `uv sync`
   - 内容: 依存変更 → 動作確認（python ファイルで色付くこと）
   - 担当: 実装担当
   - 見積もり: S（0.5日）
   - 依存: なし

2. **TASK-V1-02**: `_TEXTAREA_SUPPORTED_LANGUAGES` ハードコードを動的取得に置換
   - 内容: `file_view_pane.py` の判定ロジック修正
   - 見積もり: S（0.25日）
   - 依存: TASK-V1-01

3. **TASK-V1-03**: `_LANGUAGE_HINT_MAP` に `.sh→bash`, `.tsx→typescript` 等を追加
   - 内容: `file_io.py` の修正＋既存テスト更新
   - 見積もり: S（0.25日）
   - 依存: なし

#### フェーズ2: 言語拡充（見積もり: 1日）
4. **TASK-V1-04**: `tree-sitter-typescript`, `tree-sitter-ruby` を依存追加
   - 内容: `uv add tree-sitter-typescript tree-sitter-ruby`
   - 見積もり: S（0.25日）
   - 依存: TASK-V1-01

5. **TASK-V1-05**: highlights.scm を `src/aidd_fv/resources/tree_sitter/<lang>/` に同梱
   - 内容: tree-sitter 公式リポジトリから `highlights.scm` をコピー（ライセンス確認）
   - 見積もり: M（0.5日）
   - 依存: TASK-V1-04

6. **TASK-V1-06**: AnnotatedTextArea で `register_language` を呼出
   - 内容: TextArea サブクラスの初期化で highlights.scm を読込み登録
   - 見積もり: S（0.25日）
   - 依存: TASK-V1-05

#### フェーズ3: 変更マーカー実装（見積もり: 3日）
7. **TASK-V1-07**: `_parse_diff_hunks` 純粋関数 + テスト
   - 内容: `git_info.py` に hunk parser 実装、`tests/test_git_info_diff_hunks.py`
   - 見積もり: M（1日）
   - 依存: なし

8. **TASK-V1-08**: `get_changed_lines` の実装 + テスト
   - 内容: `_run_git` 経由で `git diff HEAD --unified=0` を実行
   - 見積もり: S（0.5日）
   - 依存: TASK-V1-07

9. **TASK-V1-09**: `AnnotatedTextArea.render_line` 実装
   - 内容: `widgets/annotated_text_area.py` を新規作成、render_line override
   - 見積もり: L（1日）
   - 依存: TASK-V1-06

10. **TASK-V1-10**: tcss にコンポーネントクラスのスタイル定義
    - 内容: `tui_app.tcss` に `.text-area--added-line` 等を追加
    - 見積もり: S（0.25日）
    - 依存: TASK-V1-09

11. **TASK-V1-11**: `FileViewPane` を AnnotatedTextArea 利用に切替＋テスト
    - 内容: `file_view_pane.py` の compose / load_file / save / reload を修正
    - 見積もり: M（0.5日）
    - 依存: TASK-V1-08, TASK-V1-09

#### フェーズ4: 統合テスト（見積もり: 0.5日）
12. **TASK-V1-12**: 統合スモークテスト
    - 内容: TUI 起動 → 各種ファイル選択 → 色付け＋マーカー表示確認
    - 見積もり: S（0.5日）
    - 依存: TASK-V1-11

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: ハイライト復活 | TASK-01〜03 完了、Python ファイルで色付け | +1日 |
| M2: TS/Ruby 対応 | TASK-04〜06 完了、.ts/.rb で色付け | +2日 |
| M3: 変更マーカー | TASK-07〜11 完了、変更行が gutter で見える | +5日 |
| M4: リリース可能 | TASK-12 完了、全テスト pass | +5.5日 |

合計見積もり: **5.5 人日**

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**: `_parse_diff_hunks`, `detect_language_hint`, `get_changed_lines`（FakeGit）
- **カバレッジ目標**: 新規コード 90%
- **重点項目**:
  - 単一 hunk / 複数 hunk
  - 純追加 / 純削除 / 修正
  - unified=0 と unified=3 双方
  - 非 git / バイナリ / 未追跡

### 7.2 統合テスト
- **対象**: `FileViewPane` ↔ `AnnotatedTextArea` ↔ `GitInfoService`
- **シナリオ**:
  - リポジトリ内ファイル選択 → 色付け＋マーカー
  - 編集→保存→マーカー再計算
  - 非 git ディレクトリ → マーカー無しで色付けのみ

### 7.3 E2Eテスト
- **対象**: TUI 起動シナリオ
- **ユーザーシナリオ**:
  - aidd-fv 起動 → .py ファイル選択 → ハイライト確認
  - .ts ファイル選択 → TypeScript ハイライト確認
  - 既知の変更ファイル選択 → gutter マーカー確認

### 7.4 パフォーマンステスト
- **対象**: ファイル選択レスポンス
- **負荷条件**: 1000 行ファイル + 100 変更行
- **合格基準**: 100ms 以内

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| tree-sitter の wheel が CI 環境で見つからない | 高 | 低 | CI で `uv sync` ログ確認、必要なら `--prerelease=allow` |
| `render_line` override が textual minor version で破綻 | 中 | 中 | textual の version pin（`textual[syntax]>=8.2,<9`）と回帰テスト |
| highlights.scm のライセンス（MIT/Apache-2.0）の取扱い | 低 | 低 | `THIRD_PARTY_NOTICES.md` に出典記載 |
| 大ファイル + 多数の変更行で render が遅い | 中 | 低 | 行ごとの dict 参照は O(1)。問題出たら閾値で frame をスキップ |
| Ruby の `register_language` 用 highlight_query が大きい | 低 | 中 | リソース同梱で 100KB 以下なら問題なし |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 依存サイズ増加（tree-sitter grammar）がインストール時間を伸ばす | 低 | 高 | optional extra にして「色付け不要」ユーザー向けに最小構成も提供（フェーズ2以降検討） |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- `textual[syntax]>=8.2,<9` - 移行必要
- `tree-sitter-typescript>=0.23` - 新規追加
- `tree-sitter-ruby>=0.23` - 新規追加
- `git>=2.x`（既存依存、変更なし）

### 9.2 前提条件
- 開発環境で `uv sync` が走り tree-sitter wheel が解決できること
- Python 3.12 以上（tree-sitter 0.25 系の要求）

---

## 10. 成功の指標（KPI）

### 定量的指標
- **シンタックスハイライト適用率**: 対応 17 拡張子で 100% 色付け
- **変更行検出精度**: `git diff` 出力と完全一致（テストで検証）
- **ファイル選択レスポンス**: 100ms 以内（NFR-001）

### 定性的指標
- ユーザーの「language が自動で効かない違和感」が解消する
- View タブだけで diff の概観が掴め、Diff タブへの切替頻度が下がる

---

## 11. リリース計画

### 11.1 リリース戦略
- **リリース方法**: main ブランチへの段階 PR（フェーズ1 → 2 → 3 を順に）
- **ロールバック計画**: 各フェーズが独立 PR なので revert 可能

### 11.2 移行計画
- 既存の編集機能・キーバインドは無変更
- ユーザー向けには「色付けが復活し、変更マーカーが追加された」旨を README/CHANGELOG に記載

### 11.3 トレーニング・ドキュメント
- **ユーザードキュメント**: README に View タブの新機能セクションを追加
- **開発者ドキュメント**: `docs/dev/context.md` に AnnotatedTextArea の責務を追記
- **トレーニング**: 不要（既存 UI と互換）

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md) - セッションの全対話記録
- [コンテキスト](./context.md) - 整理された要件情報
- [調査結果](./research.md) - 技術調査の詳細

---

## 13. 承認

| 役割 | 名前 | 承認日 | ステータス |
|------|------|--------|-----------|
| プロダクトオーナー | makotan | - | Pending |
| 実装担当 | - | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|---------|--------|
| 2026-04-26 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前にレビューを推奨します。*
