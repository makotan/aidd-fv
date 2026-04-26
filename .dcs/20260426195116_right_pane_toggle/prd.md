# PRD: 右ペイン開閉トグル機能

**作成日**: 2026-04-26
**最終更新**: 2026-04-26
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
`aidd-fv` の TUI 右ペイン (`GitInfoPanel` + `AIChatPanel`) を、Header 右端のトグルボタン 1 クリック、または `Ctrl+B` キーで開閉できるようにする。
閉じる前の幅は記憶し、再表示時に復元する。開閉状態は `config.yaml` に保存し、次回起動時に復元する。

### 背景と目的
- ファイル閲覧/編集に集中したい場面で、右ペインが画面を圧迫することがある
- AI 機能を使わないワークフローのユーザーにとって、右ペインの常時表示は無駄である
- VSCode などのモダンエディタと同じ「サイドバー toggle」体験を TUI でも実現したい

### 期待される成果
- ファイル閲覧/編集時に view ペインを最大化できる
- AI 機能を使わないユーザーが右ペインを完全に隠せる
- 状態が永続化されることで毎回の起動時に同じレイアウトで作業を再開できる

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv ユーザー
I want to TUI Header 右端のボタン 1 クリック（または Ctrl+B）で右ペインを開閉したい
So that ファイル閲覧/編集に集中したい時に画面を広く使え、AI/Git 情報を見たい時はすぐ呼び戻せる
```

### セカンダリーユーザーストーリー
```
As a AI 機能を使わない aidd-fv ユーザー
I want to 右ペインを閉じた状態を恒久的に記憶してほしい
So that 毎回起動するたびに右ペインを閉じる手間を省きたい
```

---

## 3. 機能要件

### 3.1 MVP（Minimum Viable Product）範囲

#### 必須機能

1. **右ペイン開閉トグルボタン (Header 右端)**
   - **説明**: `Header` ウィジェットの右端に Button を配置し、クリックで右ペインの表示/非表示を切り替える。ボタンのラベル/アイコンは現在の状態を反映する（開: `▶` / 閉: `◀`）。
   - **受け入れ基準**:
     - [ ] Header 右端にトグルボタンが視覚的に表示される
     - [ ] ボタンクリックで右ペイン (`#right`) と隣接 Splitter (`#splitter-right`) が同時に表示/非表示になる
     - [ ] ボタンのラベルが現在の開閉状態に応じて変化する
     - [ ] view ペインが残余幅を吸収して自然に拡張される
   - **優先度**: 高
   - **見積もり**: 0.5 日

2. **キーボードショートカット (`Ctrl+B`)**
   - **説明**: `Ctrl+B` を押すと右ペイン開閉が切り替わる。Footer の Bindings 表示にも `^B Right pane` として追加される。
   - **受け入れ基準**:
     - [ ] `BINDINGS` に `Binding("ctrl+b", "toggle_right_pane", "Right pane")` が追加される
     - [ ] `Ctrl+B` 押下でボタンクリックと同じ挙動になる
     - [ ] Footer に `^B Right pane` が表示される
   - **優先度**: 高
   - **見積もり**: 0.1 日

3. **閉じる前の幅の復元**
   - **説明**: 閉じる直前の `right_w` を `_last_right_width` に退避し、再表示時にその値を `clamp_widths` 経由で復元する。
   - **受け入れ基準**:
     - [ ] 右ペインを 30 桁幅でカスタマイズ → 閉じる → 開く で 30 桁幅に戻る
     - [ ] 復元時の幅は `clamp_widths` の下限/端末幅制約に従う
     - [ ] アプリ再起動時は `cfg.right_width` を初期値として使用する
   - **優先度**: 高
   - **見積もり**: 0.2 日

4. **`#splitter-right` の連動非表示**
   - **説明**: 右ペイン非表示時は `#splitter-right` も `display=False` にする。表示時は `display=True` に戻す。
   - **受け入れ基準**:
     - [ ] 右ペイン非表示中は `#splitter-right` が画面に表示されない
     - [ ] 右ペイン再表示時に `#splitter-right` が元の位置で再表示される
   - **優先度**: 高
   - **見積もり**: 0.1 日

5. **状態の永続化 (`config.yaml`)**
   - **説明**: 開閉状態を `panes.right_visible: bool` として `config.yaml` に保存。次回起動時に状態を復元する。既存の `config.yaml` (キー欠落) との後方互換を維持。
   - **受け入れ基準**:
     - [ ] `AppConfig` に `right_visible: bool | None = None` フィールドが追加される
     - [ ] `load_config` で `panes.right_visible` を読み込み、欠落時は `True` 扱い
     - [ ] `right_visible` の型が bool でない場合は警告を出して `True` 既定
     - [ ] トグル後 500ms debounce で `config.yaml` に保存される（既存の `_save_timer` を再利用）
     - [ ] アプリ起動時に `cfg.right_visible == False` なら右ペインを非表示で初期化
     - [ ] 既存ユーザーの `config.yaml` (`right_visible` キー無し) を読み込んでも警告無しで動作する
   - **優先度**: 中
   - **見積もり**: 0.4 日

6. **`Ctrl+B` 経由でのフォーカス管理**
   - **説明**: 右ペインに AIChatPanel の入力欄がフォーカスされている状態で `Ctrl+B` を押した場合は、フォーカスを view ペインに移動してからトグルする。
   - **受け入れ基準**:
     - [ ] AIChatPanel フォーカス中の `Ctrl+B` でクラッシュしない
     - [ ] トグル後はフォーカスが view ペインに移動する（または App ルート）
   - **優先度**: 中
   - **見積もり**: 0.1 日

#### 除外する機能（将来的に実装予定）

- **左ペイン (`#tree`) の同様トグル機能** - 理由: 今回の要望は右ペインのみ。同じパターンで後から追加可能。
- **GitInfoPanel と AIChatPanel の個別開閉** - 理由: スコープを広げ過ぎる。まずは右ペイン全体をトグルする MVP を提供。
- **アニメーション付き開閉** - 理由: Textual のアニメ API は使えるが MVP では不要。

### 3.2 フェーズ2以降の機能

- 左ペイン toggle (`Ctrl+Shift+B` など)
- AIChatPanel / GitInfoPanel の個別開閉
- 右ペインを画面下部に折り畳む別レイアウトモード

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: トグル操作（クリック/キー）の視覚反映は 100ms 以内
- **設定保存**: 500ms debounce で `config.yaml` 書き込み（既存と同じ）
- **リソース使用量**: 追加のメモリ消費は無視できる範囲

### 4.2 セキュリティ
- **認証・認可**: 該当なし（ローカル CLI ツール）
- **データ保護**: `config.yaml` の atomic write は既存の `save_config` をそのまま利用
- **監査ログ**: 該当なし

### 4.3 可用性・信頼性
- **後方互換**: 既存 `config.yaml` (`right_visible` キー無し) を読み込んでもエラー/警告なく動作
- **エラーハンドリング**: `config.yaml` 保存失敗時は既存の `_notify_error` パターンで通知
- **データバックアップ**: 既存の atomic rename パターンで保証

### 4.4 保守性・拡張性
- **コード品質**: 新規モジュール `app_header.py` を分離。Ruff lint clean。
- **テストカバレッジ**: 新規追加コードは単体テスト + Textual Pilot による E2E テストを必ず付ける
- **ドキュメント**: README に `Ctrl+B` のショートカットを追記、`docs/dev/context.md` に右ペイン制御フローを追記

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### システム構成
```
TuiApp (App)
 ├─ AppHeader (NEW: Header サブクラス)
 │   └─ Button#toggle-right (右端 dock)
 ├─ Horizontal
 │   ├─ #tree (_ExplorerTree)
 │   ├─ #splitter-left (Splitter)
 │   ├─ #view (FileViewPane)
 │   ├─ #splitter-right (Splitter)         ← display で表示制御
 │   └─ #right (Vertical)                  ← display で表示制御
 │       ├─ #git (GitInfoPanel)
 │       └─ #ai  (AIChatPanel)
 └─ Footer
```

#### コンポーネント

- **Frontend (TUI)**:
  - `AppHeader` (新規) - `widgets/app_header.py`
  - `TuiApp` (既存変更) - `commands/tui_app.py`
  - `tui_layout.py` (既存変更) - `Header` を `AppHeader` に差し替え
- **Backend**: なし
- **Database**: なし
- **設定永続化**: `services/config.py` (既存変更)

### 5.2 データモデル

#### 既存テーブル・リソースの変更

1. **`AppConfig` dataclass**
   - 変更内容: `right_visible: bool | None = None` を追加
   - 影響: 既存呼び出し全箇所に影響するが、デフォルト値付きで後方互換維持

2. **`config.yaml` スキーマ**
   - 変更内容: `panes.right_visible: bool` を optional フィールドとして追加
   - 影響: 既存ユーザーの設定ファイルは無変更で動作。新規保存時から `right_visible` が書かれる

#### 新規テーブル・リソース
なし

### 5.3 API設計

#### 内部 API（クラス/メソッド）の変更

1. **`TuiApp.action_toggle_right_pane(self) -> None`** (新規)
   - 目的: 右ペイン開閉トグル
   - 動作:
     ```
     if 右ペイン表示中:
         _last_right_width = #right.size.width
         #right.display = False
         #splitter-right.display = False
         _right_visible = False
         Header Button のラベル更新（◀）
     else:
         #right.display = True
         #splitter-right.display = True
         restore_w = _last_right_width or cfg.right_width or initial_right
         tree_w, restore_w = clamp_widths(#tree.size.width, restore_w, terminal_w)
         #right.styles.width = restore_w
         _right_visible = True
         Header Button のラベル更新（▶）
     _schedule_save_config(right_visible=_right_visible)
     ```

2. **`TuiApp` フィールド追加**
   - `_last_right_width: int | None = None`
   - `_right_visible: bool = True` (reactive にしない: トグル単発処理で十分)

3. **`load_config()` の変更**
   - 戻り値型は不変 (`tuple[AppConfig, list[str]]`)
   - 内部ロジック: `panes.get("right_visible", True)` を読み、bool 厳格チェック → 不正型なら警告 + `True` 既定

4. **`save_config(cfg)` の変更**
   - YAML payload に `panes.right_visible: cfg.right_visible if cfg.right_visible is not None else True` を含める

### 5.4 UI/UX設計

#### 画面一覧

1. **メイン TUI 画面（変更）**
   - 目的: 右ペインの開閉操作 UI を提供
   - 主要要素:
     - Header 右端のトグル Button (`▶` / `◀`)
     - 既存 3 ペイン構造 (右ペインは display 制御)
     - Footer の Bindings に `^B Right pane` を追加

#### ユーザーフロー

```
[起動]
  ↓
load_config() → cfg.right_visible 取得
  ↓
on_mount() で
  cfg.right_visible == False なら #right と #splitter-right の display=False
  ↓
[ユーザー: ボタンクリック or Ctrl+B]
  ↓
action_toggle_right_pane() 実行
  ↓
display プロパティ切り替え + 幅復元
  ↓
500ms debounce で config.yaml 保存
```

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: 設定スキーマ拡張（見積もり: 0.5 日）

1. **task-001: `AppConfig` に `right_visible` フィールド追加**
   - 内容: `services/config.py` の `AppConfig` に `right_visible: bool | None = None` を追加
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: なし

2. **task-002: `load_config` / `save_config` を `right_visible` 対応**
   - 内容: 後方互換を保ちつつ新フィールドを読み書き
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-001

3. **task-003: config の単体テスト追加**
   - 内容: `tests/test_config_*.py` に right_visible の保存/読み込み/欠落/型不正テストを追加
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-002

#### フェーズ2: AppHeader と Layout 変更（見積もり: 0.5 日）

4. **task-004: `AppHeader` ウィジェット新設**
   - 内容: `src/aidd_fv/commands/widgets/app_header.py` に `AppHeader(Header)` を実装。compose() で右端に Button を dock
   - 担当: 開発者
   - 見積もり: 0.3 日
   - 依存: なし

5. **task-005: `tui_layout.py` の `Header` を `AppHeader` に置換**
   - 内容: `build_main_layout()` 内の `Header()` を `AppHeader()` に変更
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: task-004

6. **task-006: `tui_app.tcss` にトグルボタン用スタイル追加**
   - 内容: `#toggle-right` の見た目（border、padding、hover 時の色）
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: task-004

#### フェーズ3: トグルアクション実装（見積もり: 0.5 日）

7. **task-007: `action_toggle_right_pane()` 実装**
   - 内容: `TuiApp` に `_last_right_width` フィールドとアクションメソッドを追加
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-005

8. **task-008: `BINDINGS` に `Ctrl+B` 追加**
   - 内容: `TuiApp.BINDINGS` に `Binding("ctrl+b", "toggle_right_pane", "Right pane")` を追加
   - 担当: 開発者
   - 見積もり: 0.05 日
   - 依存: task-007

9. **task-009: `Header` Button の `Pressed` イベントハンドラ**
   - 内容: `on_button_pressed` で `id == "toggle-right"` を検出して `action_toggle_right_pane()` を呼ぶ
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: task-007

10. **task-010: `on_mount` で起動時の状態復元**
    - 内容: `cfg.right_visible == False` なら起動時に右ペインを非表示で初期化
    - 担当: 開発者
    - 見積もり: 0.1 日
    - 依存: task-007

#### フェーズ4: 永続化と保存連携（見積もり: 0.3 日）

11. **task-011: トグル時の `_pending_config` 更新**
    - 内容: `action_toggle_right_pane()` 末尾で `_pending_config` に `right_visible` を含めて保存予約
    - 担当: 開発者
    - 見積もり: 0.15 日
    - 依存: task-007, task-002

12. **task-012: `on_splitter_resized` の `right_visible` ガード**
    - 内容: 右ペイン非表示時は `right_width` を上書き保存しない / `right_visible: False` を保存値に含める
    - 担当: 開発者
    - 見積もり: 0.15 日
    - 依存: task-011

#### フェーズ5: テスト・統合（見積もり: 0.7 日）

13. **task-013: `AppHeader` ユニットテスト**
    - 内容: ボタンが Header 内に表示されること、id が正しいことを検証
    - 担当: 開発者
    - 見積もり: 0.2 日
    - 依存: task-006

14. **task-014: トグルアクションの E2E テスト (Textual Pilot)**
    - 内容: ボタンクリック → 右ペイン非表示、Ctrl+B → 切替、幅復元、起動時復元の各シナリオ
    - 担当: 開発者
    - 見積もり: 0.4 日
    - 依存: task-010, task-012

15. **task-015: README とドキュメント更新**
    - 内容: README に `Ctrl+B` を追記。`docs/dev/context.md` 更新
    - 担当: 開発者
    - 見積もり: 0.1 日
    - 依存: task-014

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: 設定スキーマ拡張完了 | task-001〜003 完了、後方互換テスト通過 | 着手+1 営業日 |
| M2: トグル UI 実装完了 | task-004〜010 完了、手動操作で動作確認 | 着手+2 営業日 |
| M3: 永続化完了 | task-011〜012 完了、再起動で状態復元確認 | 着手+3 営業日 |
| M4: テスト・ドキュメント完了 | task-013〜015 完了、CI green | 着手+4 営業日 |

総工数見積もり: 約 2.5 日（営業日換算 4 日: バッファ込み）

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**:
  - `AppConfig` の `right_visible` フィールド
  - `load_config` の右_visible 関連分岐（欠落/正常/型不正）
  - `save_config` の YAML 出力に `right_visible` が含まれること
- **カバレッジ目標**: 95%+
- **重点項目**: 後方互換シナリオ（既存 `config.yaml` の読み込み）

### 7.2 統合テスト
- **対象**: `TuiApp.action_toggle_right_pane()` と config 保存の連動
- **シナリオ**:
  - トグル → debounce 内に再トグル → 最終状態のみ保存
  - トグル → アプリ終了 → `on_unmount` で flush → 起動時に復元

### 7.3 E2Eテスト (Textual Pilot)
- **対象**: 実 TUI の動作
- **ユーザーシナリオ**:
  1. アプリ起動 → 右ペインが表示されている
  2. Header 右端のボタンをクリック → 右ペイン非表示、view 拡張
  3. `Ctrl+B` → 右ペイン再表示、元の幅で復元
  4. splitter で右ペインを 30 桁に → 閉じる → 開く → 30 桁
  5. 閉じた状態でアプリ再起動 → 起動時に右ペイン非表示

### 7.4 パフォーマンステスト
- **対象**: トグル操作の応答時間
- **負荷条件**: 該当なし（単発操作）
- **合格基準**: トグル後の視覚反映 100ms 以内

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| Textual `Header.compose()` のオーバーライドが将来バージョンで動作しなくなる | 中 | 低 | フォールバックとして「独自 Horizontal ヘッダー」案を準備。Textual は `pyproject.toml` で minor version pin |
| `AppConfig` フィールド追加で既存テストが大量に壊れる | 中 | 中 | `right_visible: bool \| None = None` をデフォルト値付きで追加。テスト fixture に追加修正は不要 |
| 右ペイン非表示時に `_max_tree_w` の計算で view が圧迫される | 低 | 低 | `right_w = 0` の場合の上限値を明示的にチェックする単体テスト追加 |
| トグル中に splitter ドラッグが発生して状態が不整合になる | 低 | 低 | `display=False` の widget はドラッグイベントを発火しないため自然に防止される |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| ユーザーが Ctrl+B を別の用途で慣れている (vim/tmux 等) | 中 | 中 | デフォルト bind は `Ctrl+B` だが、将来的に keybindings 設定可能化を検討 |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- Textual (既存) - `Header` ウィジェットの compose 拡張可能性に依存
- pyyaml (既存) - 設定 YAML 読み書き

### 9.2 ビジネス的依存
- なし

### 9.3 前提条件
- 既存の 3 ペインレイアウト (`#tree` / `#view` / `#right`) が変更されないこと
- `services/config.py` の `AppConfig` を中心とした永続化パターンを継続使用

---

## 10. 成功の指標（KPI）

### 定量的指標
- **トグル応答時間**: 100ms 以内、計測方法: Textual Pilot による wait_for_idle
- **テストカバレッジ**: 新規追加コード 95%+、計測方法: `uv run pytest --cov`
- **後方互換**: 既存 `config.yaml` 読み込みでエラー 0 件、計測方法: 後方互換テスト

### 定性的指標
- ユーザーが「ファイル編集に集中できる」と感じる
- AI 機能を使わないユーザーが右ペインを完全に隠せる

---

## 11. リリース計画

### 11.1 リリース戦略
- **リリース方法**: 通常の version bump（パッチリリースで十分）
- **ロールバック計画**: `right_visible` フィールドは optional なので、機能を revert しても既存 `config.yaml` への影響なし

### 11.2 移行計画
- 既存ユーザー: 何もしなくて良い。次回のトグル操作時に `config.yaml` に `right_visible` キーが追記される
- 新規ユーザー: デフォルト `True` で表示状態スタート

### 11.3 トレーニング・ドキュメント
- **ユーザードキュメント**: README にショートカット一覧を追加（既存セクションがあれば追記）
- **開発者ドキュメント**: `docs/dev/context.md` の「TUI レイアウト」節に右ペイン制御フローを追記
- **トレーニング**: 不要（TUI の自然な操作で発見可能）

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
| テックリード | - | - | Pending |
| アーキテクト | - | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|---------|--------|
| 2026-04-26 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前に関係者のレビューと承認を得てください。*
