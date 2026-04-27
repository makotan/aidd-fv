---
name: theme_persistence_prd
description: TUI 配色（app.theme）永続化機能のPRD
---
# PRD: TUI 配色（テーマ）の永続化

**作成日**: 2026-04-27
**最終更新**: 2026-04-27
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv の TUI（Textual）で、Ctrl+P コマンドパレットから配色（テーマ）を変更しても、現状はメモリ上の `App.theme` 反映のみで `config.yaml` に書き出されないため、再起動でデフォルトに戻ってしまう。
`AppConfig` に `theme: str | None` フィールドを追加し、変更時は既存の 500ms debounce save パイプラインに乗せて永続化する。起動時は `on_mount` で復元する。

### 背景と目的
ペイン幅・右ペイン可視性は既に永続化済み。テーマだけが永続化されていないため UX の一貫性が崩れている。
ユーザは毎回手動でテーマを選び直すストレスを抱えている。

### 期待される成果
- 一度選んだテーマが次回起動時に自動復元される
- UX の一貫性（幅・可視性・テーマすべて永続化される状態）が達成される
- 設定スキーマ拡張パターン（optional フィールド追加 + 既存 debounce 再利用）の実例が増える

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv のユーザ（開発者）
I want to TUI で選んだ配色を次回起動時にも保持してほしい
So that 起動のたびにテーマを選び直す手間をなくし、自分が好む可読性で作業に集中できる
```

### セカンダリーユーザーストーリー
```
As a 別マシンへ config をコピーしたユーザ
I want to その環境に存在しないテーマ名でも TUI が起動失敗しない
So that 設定の可搬性を保てる
```

---

## 3. 機能要件

### 3.1 MVP（Minimum Viable Product）範囲

#### 必須機能

1. **AppConfig への `theme` フィールド追加**
   - **説明**: `services/config.py` の `AppConfig` dataclass に `theme: str | None = None` を追加。`None` は未指定（Textual 既定を採用）を意味する。
   - **受け入れ基準**:
     - [ ] `AppConfig(version=1, tree_width=None, right_width=None)` が（既存テスト同様）theme=None で生成できる
     - [ ] `AppConfig(version=1, tree_width=None, right_width=None, theme="nord")` が生成できる
     - [ ] dataclass は `frozen=True` を維持
   - **優先度**: 高
   - **見積もり**: 0.25h

2. **`save_config` の YAML payload 拡張**
   - **説明**: YAML payload にトップレベル `theme` キーを追加して書き出す。`None` の場合は `null` を出力するか、キーごと省略するかは後者（キー省略）でユーザの YAML を綺麗に保つ。
   - **受け入れ基準**:
     - [ ] `theme is None` のとき `theme` キーは YAML に出ない（または明示的に `null`）
     - [ ] `theme="nord"` のとき YAML に `theme: nord` が含まれる
     - [ ] 既存 atomic write（tempfile + os.replace）を維持
   - **優先度**: 高
   - **見積もり**: 0.25h

3. **`load_config` の `theme` 読み出し**
   - **説明**: トップレベル `theme` キーを読む。`str` 型のみ採用、それ以外（int, list, dict, bool 等）は `None` フォールバック + 新警告 `_WARN_THEME_INVALID`。キー欠落は警告なしで `None`。
   - **受け入れ基準**:
     - [ ] `theme` キー無しの旧 yaml が警告なくロードできる（後方互換）
     - [ ] `theme: "nord"` が `AppConfig.theme == "nord"` でロードできる
     - [ ] `theme: 123` で警告 `_WARN_THEME_INVALID` が返り `theme is None`
     - [ ] `theme: null` も `None` として解釈される
   - **優先度**: 高
   - **見積もり**: 0.5h

4. **起動時テーマ復元（`on_mount`）**
   - **説明**: `commands/tui_app.py:on_mount` で `cfg.theme is not None` のとき `self.theme = cfg.theme` を try/except で適用。失敗時は notify_error で警告のみ、保存値は維持。
   - **受け入れ基準**:
     - [ ] `config.yaml` に `theme: nord` が保存されていれば、起動後 `app.theme == "nord"` になる
     - [ ] 不正なテーマ名でも TUI は正常に起動し、エラー通知のみ出る
     - [ ] `cfg.theme is None` のときは Textual のデフォルトテーマが使われる（`self.theme` を触らない）
   - **優先度**: 高
   - **見積もり**: 0.5h

5. **テーマ変更時の自動保存（`watch_theme`）**
   - **説明**: `TuiApp.watch_theme(old: str, new: str) -> None` を実装し、`_pending_config = AppConfig(..., theme=new)` を作成して `_restart_save_timer()` を呼ぶ。`on_splitter_resized` 等の既存 pending 生成箇所も `theme=self.theme` を含めて整合させる。
   - **受け入れ基準**:
     - [ ] テーマ変更後 500ms 経過で `config.yaml` に新テーマ名が書かれている
     - [ ] テーマ連打しても save は debounce で 1 回に集約される
     - [ ] 既存 `on_splitter_resized` 経由の保存後も theme が消えない（同一 pending に統合される）
     - [ ] `on_unmount` の最終 flush でも theme が保存される
   - **優先度**: 高
   - **見積もり**: 0.5h

6. **後方互換性の確認**
   - **説明**: `version` を 1 のまま据え置き、旧 yaml も警告なしで読めることをテストで保証する。
   - **受け入れ基準**:
     - [ ] `theme` キーが存在しない既存 yaml が `_WARN_*` を 1 件も追加せずロードできる
     - [ ] スキーマ migration ロジックは追加しない
   - **優先度**: 高
   - **見積もり**: 0.25h

#### 除外する機能（将来的に実装予定）
- **テーマプレビュー機能** - 理由: Textual 標準のコマンドパレットがリアルタイムプレビューを既に提供している
- **CLI フラグ `--theme nord` で起動** - 理由: 永続化が達成できればまず十分。CLI override は別 PRD で扱う
- **独自テーマ JSON の登録機能** - 理由: 標準テーマで十分なケースが大半。要望が出たら別途検討

### 3.2 フェーズ2以降の機能
- CLI override (`--theme`) と環境変数（`AIDD_FV_THEME`）対応
- 独自テーマ登録 API（`~/.config/aidd-fv/themes/*.yaml` 等）

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: テーマ切替 → save 完了は 500ms 以内（debounce 仕様どおり）
- **スループット**: 連打されても save は 1 回に集約
- **リソース使用量**: 追加メモリは theme 文字列分のみ（数十バイト）

### 4.2 セキュリティ
- **認証・認可**: 該当なし（ローカル設定ファイルのみ）
- **データ保護**: 保存値は文字列としてのテーマ名のみ。任意コード実行経路無し
- **監査ログ**: 該当なし

### 4.3 可用性・信頼性
- **稼働率**: 該当なし（TUI 単体）
- **エラーハンドリング**: 不正テーマ名は notify_error のみで起動継続。YAML I/O 失敗は既存と同様 `notify_error` に流す
- **データバックアップ**: atomic write（tempfile + os.replace）で破損リスク低減（既存仕様を踏襲）

### 4.4 保守性・拡張性
- **コード品質**: Ruff lint/format pass、型ヒント完備、絶対インポート維持
- **テストカバレッジ**: 新規ユニットテストで `theme` round-trip / 不正値 / 後方互換 の3シナリオを網羅
- **ドキュメント**: `docs/dev/context.md` または該当の開発者ノートに schema 拡張を 1 行追記

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### システム構成
```
┌──────────────────────┐     watch_theme()      ┌──────────────────────┐
│ Textual App.theme    │ ────────────────────▶ │ _pending_config      │
│ (Ctrl+P で変更)       │                        │ AppConfig(theme=new) │
└──────────────────────┘                        └──────────┬───────────┘
                                                            │
                                            500ms debounce  │
                                                            ▼
                                                  ┌──────────────────┐
                                                  │ save_config()    │
                                                  │ (atomic write)   │
                                                  └────────┬─────────┘
                                                            │
                                                            ▼
                                                  ┌──────────────────┐
                                                  │ ~/.config/       │
                                                  │ aidd-fv/         │
                                                  │ config.yaml      │
                                                  └──────────────────┘
```

#### コンポーネント
- **TUI 側**: `commands/tui_app.py` の `on_mount` / `watch_theme` / `on_splitter_resized` を編集
- **設定サービス**: `services/config.py` の `AppConfig` / `load_config` / `save_config` を拡張
- **テスト**: `tests/test_config_service.py`（追加）、`tests/test_tui_app_e2e.py`（拡張）

### 5.2 データモデル

#### `AppConfig` の拡張

```python
@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None    # ← 新規追加
```

#### YAML スキーマ

```yaml
# 変更後（theme 設定済の場合）
version: 1
panes:
  tree_width: 30
  right_width: 20
  right_visible: true
theme: nord                    # ← トップレベルに追加（panes と同階層）

# 変更前（旧 yaml も警告なくロード可能）
version: 1
panes:
  tree_width: 30
  right_width: 20
  right_visible: true
```

### 5.3 API設計

該当なし（CLI / HTTP API の変更なし）。

### 5.4 UI/UX設計

#### 画面一覧
1. **Textual Command Palette（Ctrl+P）**
   - 目的: テーマ切替（既存 Textual 機能をそのまま使う）
   - 主要要素: "Change theme" 項目 → テーマ一覧
2. **TUI 起動直後**
   - 目的: 復元したテーマで描画
   - 主要要素: `cfg.theme` を反映した配色

#### ユーザーフロー
1. ユーザが Ctrl+P → "Change theme" → テーマ選択
2. Textual が `App.theme` を更新（reactive）
3. `watch_theme` が pending config 作成 + debounce 起動
4. 500ms 経過で `save_config()` 実行
5. ユーザがアプリを再起動
6. `on_mount` で `cfg.theme` を読み出し `self.theme` に適用
7. ユーザは前回選んだ配色で TUI に復帰

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: 設定サービス拡張（見積もり: 1.0h）

1. **タスク1: `AppConfig` に `theme` 追加**
   - 内容: `services/config.py:28` の dataclass に `theme: str | None = None` 追加。`_DEFAULT_CONFIG` も更新。
   - 担当: Claude Code
   - 見積もり: 0.25h
   - 依存: なし

2. **タスク2: `save_config` 拡張**
   - 内容: `services/config.py:242` の payload に `theme` キー追加。`None` のときはキーを省略（pyyaml `safe_dump` で `if cfg.theme is not None: payload["theme"] = cfg.theme` の条件付き挿入）。
   - 担当: Claude Code
   - 見積もり: 0.25h
   - 依存: タスク1

3. **タスク3: `load_config` 拡張**
   - 内容: `services/config.py:175` で `data.get("theme")` を読み、`str` 型なら採用、欠落は無警告で `None`、不正型は `_WARN_THEME_INVALID` を追加し `None` フォールバック。新警告定数を追加。
   - 担当: Claude Code
   - 見積もり: 0.5h
   - 依存: タスク1

4. **タスク4: `tests/test_config_service.py` 追加**
   - 内容: 以下 5 ケースを追加
     - `theme` 往復（save → load）
     - 旧 yaml（theme キー無し）が警告 0 件でロード
     - `theme: 123` で `_WARN_THEME_INVALID` + `theme is None`
     - `theme: null` で `None`
     - 既存 panes ロジックに theme 追加が干渉しないこと（既存テスト全 pass）
   - 担当: Claude Code
   - 見積もり: 0.5h
   - 依存: タスク2, タスク3

#### フェーズ2: TUI 統合（見積もり: 1.0h）

5. **タスク5: `on_mount` で theme 適用**
   - 内容: `commands/tui_app.py:123` で width 適用後に `if cfg.theme is not None: try: self.theme = cfg.theme except Exception as exc: self._notify_error(...)` を追加。
   - 担当: Claude Code
   - 見積もり: 0.25h
   - 依存: タスク3

6. **タスク6: `watch_theme` 追加 + 既存 pending との統合**
   - 内容:
     - `TuiApp.watch_theme(self, old: str, new: str) -> None` を追加し pending を構築
     - `on_splitter_resized` 内の `_pending_config` 構築箇所も `theme=self.theme` を含めるよう更新
     - ヘルパ `_make_pending_config(self, *, tree_width, right_width, right_visible) -> AppConfig` を抽出して 2 箇所から共有するとよい
   - 担当: Claude Code
   - 見積もり: 0.5h
   - 依存: タスク1, タスク5

7. **タスク7: TUI E2E テスト追加**
   - 内容: `tests/test_tui_app_e2e.py` に
     - 起動時 `cfg.theme="nord"` を読んで `app.theme == "nord"` になる
     - `app.theme = "dracula"` を代入後、debounce flush で yaml に書かれている
     - 不正テーマ名でも起動が落ちず notify が出る
   - 担当: Claude Code
   - 見積もり: 0.25h
   - 依存: タスク5, タスク6

#### フェーズ3: 動作確認・ドキュメント（見積もり: 0.25h）

8. **タスク8: lint / format / 全テスト**
   - 内容: `uv run ruff check .` / `uv run ruff format --check .` / `uv run pytest`
   - 担当: Claude Code
   - 見積もり: 0.25h
   - 依存: タスク4, タスク7

9. **タスク9（任意）: 開発者ノートへの追記**
   - 内容: `docs/dev/context.md` の config 章に「`theme` キー追加（v1 後方互換）」の 1〜2 行追記
   - 担当: Claude Code
   - 見積もり: 0.1h
   - 依存: なし

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: スキーマ拡張完了 | タスク1〜4 完了 / `pytest tests/test_config_service.py` 全 pass | 2026-04-28 |
| M2: TUI 統合完了 | タスク5〜7 完了 / E2E テスト pass | 2026-04-29 |
| M3: リリース可能状態 | タスク8 完了 / ruff・pytest フル pass | 2026-04-29 |

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**: `services/config.py` の `AppConfig` / `load_config` / `save_config`
- **カバレッジ目標**: 既存 90%+ を維持
- **重点項目**:
  - theme round-trip（str / None）
  - 後方互換（theme キー無し yaml）
  - 不正型（int, list, dict, bool）の警告

### 7.2 統合テスト
- **対象**: TUI ↔ config の連携
- **シナリオ**:
  - `on_mount` で yaml の theme が `app.theme` に反映される
  - `app.theme` 変更が 500ms debounce 後に yaml に書き出される
  - 不正な theme 文字列でも TUI が落ちない

### 7.3 E2Eテスト
- **対象**: `tests/test_tui_app_e2e.py`
- **ユーザーシナリオ**: 上記 3 シナリオを Pilot ベースで検証

### 7.4 パフォーマンステスト
- 該当なし（追加 I/O は既存 debounce に統合されるため計測不要）

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| Textual 9 系で `App.theme` の API が変わる | 中 | 低 | 依存上限 `<9` でピン済。9系移行時の breaking change は別途追跡 |
| 不正テーマ名による起動失敗 | 高 | 低 | `on_mount` の theme 適用を try/except で防御し、保存値は維持して通知のみ |
| テーマ変更が他の `_pending_config` 生成箇所と干渉して保存値が消える | 中 | 中 | `_make_pending_config` ヘルパに集約して `theme=self.theme` を必ず含める |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 旧バージョンに戻った際に `theme` キーが警告対象になる | 低 | 低 | `version` 据え置きで対応。さらに旧 `load_config` は不明キーを無視するため実質影響なし |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- `textual[syntax]>=8.2,<9` - 既存採用、`App.theme` reactive を提供
- `pyyaml>=6` - 既存採用、追加なし

### 9.2 ビジネス的依存
- なし

### 9.3 前提条件
- ユーザの環境に Textual 標準テーマが揃っている（既定で同梱）
- `~/.config/aidd-fv/` への書き込み権限がある（既存 config 機能の前提）

---

## 10. 成功の指標（KPI）

### 定量的指標
- **テーマ復元成功率**: 100%（保存→再起動で同じ theme が `app.theme` になる）。測定方法: E2E テスト
- **回帰テスト pass 率**: 100%（既存 `tests/test_config_service.py` 全 pass を維持）

### 定性的指標
- ユーザが「再起動するたびにテーマを選び直す」という体験から解放される
- config 拡張のパターン（optional フィールド + 既存 debounce 再利用）が再利用可能な実例として残る

---

## 11. リリース計画

### 11.1 リリース戦略
- **リリース方法**: 通常リリース（破壊的変更なし）
- **ロールバック計画**: 旧バイナリに戻すだけで完了。旧 `load_config` は `theme` キーを無視するため yaml は壊れない

### 11.2 移行計画
- 不要（後方互換維持のため）

### 11.3 トレーニング・ドキュメント
- **ユーザードキュメント**: README またはヘルプスクリーンに「テーマは Ctrl+P から選択でき、自動的に保存されます」の 1 行を追記（任意）
- **開発者ドキュメント**: `docs/dev/context.md` の config 章に schema 追加の旨を追記（任意）
- **トレーニング**: 不要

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
| テックリード | makotan | - | Pending |
| アーキテクト | makotan | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|---------|--------|
| 2026-04-27 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前に関係者のレビューと承認を得てください。*
