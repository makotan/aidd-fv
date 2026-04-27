# PRD: GitInfoPanel 2 行表示（status+filename / parent dir）

**作成日**: 2026-04-27
**最終更新**: 2026-04-27
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
右上 Git ペイン (`GitInfoPanel`) の更新ファイル一覧を、現状の「`{symbol}  {rel_path}` 1 行表示」から「`{colored_symbol} {filename}` / `  {parent_dir}` の 2 行表示」に変更する。プロジェクトルート直下のファイルは 2 行目を省略して 1 行のままとする。クリック挙動と既存外部 API は完全維持する。

### 背景と目的
- 現状は `M  src/aidd_fv/commands/widgets/git_info_panel.py` のように深い相対パスがそのまま 1 行に並び、ファイル名が右端の細い領域に流れて視認性が低い
- VSCode の Source Control パネルと同等の「ファイル名を主・親ディレクトリを副」レイアウトに揃えることで、変更ファイルの即時識別性を高める
- ステータス記号にツリー側と同じカラーパレットを適用し、UI 全体の視覚的一貫性を強化する

### 期待される成果
- 深い階層のファイルでもファイル名が左端で即座に判読できる
- 親ディレクトリが副次情報 (dim) として穏やかに見え、認知的ノイズが減る
- ステータス記号の色付けでツリー側と同じ「色 = 状態」マッピングが学習される

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv ユーザー
I want to 右上 Git ペインの更新ファイル一覧でファイル名を即座に視認したい
So that 深い階層のファイルでも横スクロールせずに「何のファイルが変わったか」を瞬時に把握できる
```

### セカンダリーユーザーストーリー
```
As a aidd-fv ユーザー
I want to ステータス記号 (A/M/D/R/??/UU) を色付きで見たい
So that ツリー側と同じ色 = 同じ意味として直感的に状態を把握できる
```

---

## 3. 機能要件

### 3.1 MVP（Minimum Viable Product）範囲

#### 必須機能

1. **2 行レイアウト表示**
   - **説明**: `OptionList` の各 Option を以下の 2 行で描画する:
     - 1 行目: `{colored_symbol} {filename}` （`filename` = `PurePosixPath(rel_path).name`）
     - 2 行目: `  {parent_dir}` （2 スペースインデント、`parent_dir` = `PurePosixPath(rel_path).parent.as_posix()`、dim スタイル）
   - **受け入れ基準**:
     - [ ] `M src/aidd_fv/commands/widgets/git_info_panel.py` の場合、1 行目に `M  git_info_panel.py`、2 行目に `   src/aidd_fv/commands/widgets`（dim）が表示される
     - [ ] 1 つの Option = 1 ファイル として登録される（`option.id == str(abs_path)`）
   - **優先度**: 高
   - **見積もり**: 0.5 日

2. **ルート直下ファイルの 1 行フォールバック**
   - **説明**: `PurePosixPath(rel_path).parent == PurePosixPath(".")` の場合、2 行目を出力しない
   - **受け入れ基準**:
     - [ ] `M README.md` の場合、`M  README.md` の 1 行のみが表示され、空行も "." の行も出ない
     - [ ] `?? .gitignore` でも同様に 1 行
   - **優先度**: 高
   - **見積もり**: 0.1 日（必須機能 1 と同時実装）

3. **ステータス記号の色付け**
   - **説明**: `STATUS_DISPLAY_SYMBOL` の各記号を、`tui_app.tcss` の `directory-tree--git-*` と同じ HEX で着色する。`conflict` のみ bold。パス行は dim。
   - **受け入れ基準**:
     - [ ] `M ` → `#F9E2AF`（黄）
     - [ ] `A ` → `#89B4FA`（青、staged）
     - [ ] `D ` → `#F38BA8`（赤）
     - [ ] `R ` → `#CBA6F7`（紫）
     - [ ] `??` → `#A6E3A1`（緑、untracked）
     - [ ] `UU` → `#EBA0AC` + bold（conflict）
     - [ ] 2 行目の親ディレクトリパスは dim
   - **優先度**: 高
   - **見積もり**: 0.2 日

4. **クリック単位の維持（外部 API 不変）**
   - **説明**: 1 ファイル = 1 Option として扱う。2 行のどちらをクリック/Enter しても、既存の `FileChosen(abs_path)` Message が同様に発火する
   - **受け入れ基準**:
     - [ ] `GitInfoPanel.refresh_status()` のシグネチャ不変
     - [ ] `GitInfoPanel.FileChosen` Message クラス不変
     - [ ] 既存 e2e テスト (`tests/test_tui_app_git_panel.py`, `tests/test_git_info_panel.py`) のうち選択経路に関するアサーションがそのまま通る（ラベル文字列を assert している箇所のみ更新）
   - **優先度**: 高
   - **見積もり**: 0（既存挙動の維持確認のみ）

#### 除外する機能（将来的に実装予定）
- ソート順のカスタマイズ（status 別グルーピングなど） - 理由: 現状の rel_path 辞書順で十分実用的。要望が出てから検討。
- 親ディレクトリの省略表現（`.../widgets`） - 理由: 横スクロール対応が既にあるため不要。

### 3.2 フェーズ2以降の機能
- ステータス別グルーピング表示（Staged / Changes / Untracked のセクション化）
- ファイルサイズ・更新時刻の補助情報表示

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: `refresh_status()` の追加コストは Text 組み立てのみで、件数 N に対し O(N) 増。実用上の git status 件数（数件〜数十件）では知覚不可能
- **リソース使用量**: 行数が約 2 倍になるが、`_HScrollOptionList` の virtual_size 計算は既に動的高さ対応済み

### 4.2 セキュリティ
- 該当なし（UI 表示変更のみ、外部入力解釈なし）

### 4.3 可用性・信頼性
- **エラーハンドリング**: `rel_path` が空文字列・パスとして不正なケースは `list_changed_files()` 側で既に除外済みのため考慮不要

### 4.4 保守性・拡張性
- **コード品質**: ラベル組み立てを純粋関数 `format_changed_file_label(cf: ChangedFile) -> Text` として切り出し、UI 層のテスタビリティを確保する
- **テストカバレッジ**: 純粋関数の単体テスト 100%、統合テストで 1 行/2 行の両ケースを検証
- **ドキュメント**: PRD・タスクファイルへの参照コメント (`# 🔵 PRD §3.1`) を既存実装と同じスタイルで付与

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### システム構成
- 影響範囲は UI 層のみ（`widgets/git_info_panel.py`）+ サービス層に色定数 1 つ追加
- データレイヤ・サービス API・上位 `tui_app.py` への影響なし

#### コンポーネント
- **UI**: `widgets/git_info_panel.py` の `refresh_status()` を変更、純粋関数 `format_changed_file_label()` を追加
- **Service**: `services/git_info.py` に `STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]]` を追加（color hex, bold flag）
- **CSS**: 必要に応じて `tui_app.tcss` に `#git-list` 内の component-styles 微調整

### 5.2 データモデル

#### 新規データ構造
1. **`STATUS_CODE_COLOR`** (in `services/git_info.py`)
   - 目的: ステータス記号の色 + bold フラグを宣言的に管理
   - 型: `dict[StatusCode, tuple[str, bool]]`
   - 値:
     ```python
     STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]] = {
         "modified":  ("#F9E2AF", False),
         "staged":    ("#89B4FA", False),
         "deleted":   ("#F38BA8", False),
         "renamed":   ("#CBA6F7", False),
         "untracked": ("#A6E3A1", False),
         "conflict":  ("#EBA0AC", True),
     }
     ```

#### 既存データ構造の変更
- なし（`ChangedFile`, `STATUS_DISPLAY_SYMBOL` ともに不変）

### 5.3 API 設計

#### 新規関数
1. **`format_changed_file_label(cf: ChangedFile) -> rich.text.Text`** (in `widgets/git_info_panel.py`)
   - 目的: `OptionList` Option 用の Rich `Text` を構築する純粋関数
   - 仕様:
     - basename = `PurePosixPath(cf.rel_path).name`
     - parent = `PurePosixPath(cf.rel_path).parent`
     - color, bold = `STATUS_CODE_COLOR[cf.code]`
     - symbol_style = `Style(color=color, bold=bold)`
     - parent が `PurePosixPath(".")` のとき: `Text.assemble((cf.symbol, symbol_style), " ", basename)` を返す
     - それ以外: `Text.assemble((cf.symbol, symbol_style), " ", basename, "\n   ", (parent.as_posix(), "dim"))` を返す
     - 戻り値の `Text` は `no_wrap=False`（複数行のため折り返し許可）または `no_wrap=True` で横スクロール継続するかは実装時に既存挙動に合わせて選択
   - 引数: `cf: ChangedFile`
   - 戻り値: `rich.text.Text`

#### 変更する箇所
1. **`GitInfoPanel.refresh_status()`** (`widgets/git_info_panel.py:159-187`)
   - 変更内容: ループ内の Text 組み立てを `format_changed_file_label(cf)` 呼び出しに差し替え
   - 後方互換性: 外部 API・Message 型・`option.id` 規約はすべて不変

### 5.4 UI/UX 設計

#### 表示例（mock）

```
🌿 main
M  git_info_panel.py
   src/aidd_fv/commands/widgets
A  test_git_info_panel_options.py
   tests
M  README.md
M  pyproject.toml
?? new_module.py
   src/aidd_fv/services
```

色:
- 1 行目のステータス記号 → 上記 `STATUS_CODE_COLOR`
- 1 行目のファイル名 → デフォルト
- 2 行目（親ディレクトリ） → dim

#### ユーザーフロー
1. ユーザーが TUI を起動 → `GitInfoPanel.on_mount()` → `refresh_status()`
2. 各更新ファイルが 2 行（or ルート直下なら 1 行）で OptionList に並ぶ
3. ユーザーが上下キー or マウスクリックで Option を選択 → `OptionSelected` イベント
4. `on_option_list_option_selected()` が `FileChosen(Path(option.id))` を post（既存挙動・不変）
5. 上位 `TuiApp` が `FileChosen` を受け取りファイルを開く（既存挙動・不変）

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: コアロジック実装（見積もり: 0.5 日）

1. **TASK-008-A: `STATUS_CODE_COLOR` 定数追加**
   - 内容: `src/aidd_fv/services/git_info.py` の `STATUS_DISPLAY_SYMBOL` 直下に `STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]]` を追加。コメントで `tui_app.tcss` との対応を明記。
   - 担当: TBD
   - 見積もり: 0.1 日
   - 依存: なし

2. **TASK-008-B: `format_changed_file_label()` 実装**
   - 内容: `src/aidd_fv/commands/widgets/git_info_panel.py` の上部（クラス定義前）に純粋関数として追加。`PurePosixPath` でルート判定、Rich `Text.assemble` で構築。
   - 担当: TBD
   - 見積もり: 0.2 日
   - 依存: TASK-008-A

3. **TASK-008-C: `refresh_status()` をリファクタ**
   - 内容: `for cf in files:` ループを `format_changed_file_label(cf)` 呼び出しに差し替え。`option.id = str(cf.abs_path)` 規約を維持。
   - 担当: TBD
   - 見積もり: 0.1 日
   - 依存: TASK-008-B

#### フェーズ2: テスト追加・更新（見積もり: 0.4 日）

4. **TASK-008-D: 純粋関数の単体テスト**
   - 内容: `tests/test_git_info_panel_options.py` に `format_changed_file_label` のテストケースを追加:
     - 深い階層 (`src/foo/bar.py`) → 2 行
     - ルート直下 (`README.md`) → 1 行
     - 各 StatusCode で symbol style が期待色になる
     - `Text` のスタイル span を assert
   - 担当: TBD
   - 見積もり: 0.2 日
   - 依存: TASK-008-B

5. **TASK-008-E: 既存テストの期待値更新**
   - 内容: `tests/test_git_info_panel.py` および `tests/test_tui_app_git_panel.py` でラベル文字列を assert している箇所を新しいフォーマットに合わせて更新。`FileChosen` 発火経路のテストは不変であることを確認。
   - 担当: TBD
   - 見積もり: 0.2 日
   - 依存: TASK-008-C

#### フェーズ3: 確認・統合（見積もり: 0.1 日）

6. **TASK-008-F: 動作確認とドキュメント更新**
   - 内容:
     - `uv run aidd-fv tui` で実機確認（深い階層・ルート直下・各 StatusCode の混在ケース）
     - `uv run pytest` 全パス確認
     - `uv run ruff check .` / `uv run ruff format --check .` パス確認
     - `docs/dev/plans/git-panel-enhance/plan.md` に本変更を追記（or 新規プラン化）
   - 担当: TBD
   - 見積もり: 0.1 日
   - 依存: TASK-008-A〜E すべて

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: 純粋関数完成 | TASK-008-A, B, D 完了。単体テスト緑 | +0.5 日 |
| M2: UI 統合完成 | TASK-008-C, E 完了。e2e テスト緑 | +0.8 日 |
| M3: マージ可能 | TASK-008-F 完了。CI 全パス | +1.0 日 |

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**: `format_changed_file_label(cf)`
- **カバレッジ目標**: 100%（行・分岐）
- **重点項目**:
  - ルート直下ケース（1 行返却、改行なし）
  - 深い階層ケース（2 行返却、parent が POSIX 形式）
  - 全 6 StatusCode で正しい色 + bold が付与されるか
  - parent 行が dim スタイルか

### 7.2 統合テスト
- **対象**: `GitInfoPanel.refresh_status()` 実行後の `OptionList` 状態
- **シナリオ**:
  - 0 件 → display=True、Option 0 件
  - 混在ケース（M/A/D/?? + ルート直下 + 深い階層）→ 期待 Option 数・id・ラベル先頭文字
  - `FileChosen` Message が `option.id` から復元した Path で発火

### 7.3 E2E テスト
- **対象**: `tests/test_tui_app_git_panel.py`
- **ユーザーシナリオ**:
  - TUI 起動 → 右上ペインに更新ファイル一覧表示
  - 上下キー操作 → 選択カーソル移動
  - Enter → ファイルが中央ペインに開く（既存テストの期待値継承）

### 7.4 パフォーマンステスト
- 該当なし（実用範囲では計測対象外）

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| `_HScrollOptionList._update_lines` が複数行 Option で virtual_size を誤算定 | 中 | 低 | 実装後にスクロールバー挙動を実機確認。問題があれば `get_height` 呼び出し前に `Text.split_lines()` でフォールバック計算 |
| 行間 padding が想定外に開く | 低 | 中 | `OptionList` の component-styles `option-list--option { padding: 0; }` を CSS で明示。実機確認 |
| ターミナルが truecolor 非対応で色化け | 低 | 低 | Textual が 256 色フォールバックを自動処理（既存ツリー側で実績あり） |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 既存ユーザーの慣れたレイアウトが変わる違和感 | 低 | 中 | リリースノート・スクリーンショットで Before/After を提示 |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- Textual `OptionList`, Rich `Text.assemble`, `Style` - 既存導入済み
- `aidd_fv.services.git_info.ChangedFile`, `STATUS_DISPLAY_SYMBOL`, `list_changed_files()` - 既存実装済み

### 9.2 ビジネス的依存
- `git-panel-enhance` プラン（タスク 001-007）の `verify-2026-04-27` 完了 - **進行中**

### 9.3 前提条件
- 既存の `_HScrollOptionList` が複数行 Option をサポートする（調査 4 で確認済み）

---

## 10. 成功の指標（KPI）

### 定量的指標
- **テストカバレッジ**: `format_changed_file_label` 100%、`git_info_panel.py` 全体で既存値を維持
- **CI 成功率**: 100%（pytest / ruff check / ruff format）

### 定性的指標
- 深い階層のファイルでもファイル名が左端で即座に判読できる
- ステータス記号の色がツリー側と一致しており、ユーザーが「色 = 状態」を直感できる

---

## 11. リリース計画

### 11.1 リリース戦略
- **リリース方法**: 通常の機能追加コミット → main マージ。フィーチャーフラグ不要。
- **ロールバック計画**: コミット revert で完全に元の 1 行表示に戻る（外部 API 不変のため副作用なし）

### 11.2 移行計画
- 該当なし（UI 表示変更のみ。データマイグレーションなし）

### 11.3 トレーニング・ドキュメント
- **ユーザードキュメント**: `README.md` のスクリーンショット更新（任意）
- **開発者ドキュメント**: `docs/dev/plans/git-panel-enhance/plan.md` の追記、または `docs/dev/plans/git-panel-two-line-view/` を新規作成
- **トレーニング**: 不要

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md) - セッションの全対話記録
- [コンテキスト](./context.md) - 整理された要件情報
- [調査結果](./research.md) - 技術調査の詳細
- [既存プラン: git-panel-enhance](../../docs/dev/plans/git-panel-enhance/plan.md) - 関連する進行中プラン

---

## 13. 承認

| 役割 | 名前 | 承認日 | ステータス |
|------|------|--------|-----------|
| プロダクトオーナー | makotan | - | Pending |
| テックリード | makotan | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|---------|--------|
| 2026-04-27 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前に関係者のレビューと承認を得てください。*
