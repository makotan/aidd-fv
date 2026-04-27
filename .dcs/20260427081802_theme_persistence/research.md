---
name: theme_persistence_research
description: 配色永続化機能の技術・コード調査結果
---
# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 config 実装の把握

**実施日時**: 2026-04-27
**目的**: テーマ永続化を「最小変更」で組み込めるか、既存 YAML スキーマと保存導線を確認する。

### 調査方法
- `Explore` エージェントで `src/aidd_fv/`, `tests/` を横断的に grep
- `services/config.py` を全文 Read

### 調査結果
- `services/config.py` に YAML ベースの `AppConfig` と load/save が完全実装済み
  - パス: `services/config.py:28-39`（dataclass）
  - `save_config()`: `services/config.py:242` （atomic write）
  - `load_config()`: `services/config.py:175`（型・version 検証付き）
  - `get_config_path()`: `services/config.py:140`（XDG 準拠）
- 警告体系も完備
  - `_WARN_PARSE_FAILURE`, `_WARN_VERSION_MISMATCH`, `_WARN_SCHEMA_INVALID`,
    `_WARN_VALUE_CLAMPED`, `_WARN_RIGHT_VISIBLE_INVALID` (`services/config.py:124-129`)
- `tests/test_config_service.py` に 400+ 行のテスト
  - YAML round-trip / XDG パス / version 不一致 / 警告判定など
  - **theme 関連テストは存在しない**

### 関連ファイル
- [src/aidd_fv/services/config.py](../../src/aidd_fv/services/config.py)
- [tests/test_config_service.py](../../tests/test_config_service.py)

### 結論
- 新規スキーマ拡張は **AppConfig に optional フィールドを 1 つ追加** + **load/save の YAML 構造に theme キーを追加** で十分
- `version` は 1 のまま（optional フィールド追加は破壊的変更に当たらない）

---

## 調査2: TUI 側の保存パイプライン

**実施日時**: 2026-04-27
**目的**: テーマ変更時の保存トリガーを既存 debounce 機構に乗せられるか確認する。

### 調査方法
- `commands/tui_app.py` を Read

### 調査結果
- `on_mount`: `commands/tui_app.py:123-151`
  - `load_config()` → 幅・可視性を適用 → warnings を notify
  - **theme 適用ポイントとしてここが最適**
- 保存パイプライン
  - `on_splitter_resized`: `commands/tui_app.py:153-171` で `_pending_config` を作成
  - `_restart_save_timer`: `commands/tui_app.py:189`（500ms debounce）
  - `_flush_save`: `commands/tui_app.py:195`（save_config + エラー通知）
  - `on_unmount`: `commands/tui_app.py:206`（pending を flush）
- **このパイプラインは AppConfig 全体を上書き保存する設計**なので、`_pending_config` を作る箇所で `theme=self.theme` を含めれば、ペイン幅変更とテーマ変更どちらの経路でも整合した状態で保存される

### 関連ファイル
- [src/aidd_fv/commands/tui_app.py](../../src/aidd_fv/commands/tui_app.py)

### 結論
- `watch_theme(old, new)` を `TuiApp` に追加し、そこで `_pending_config = AppConfig(version=CURRENT_VERSION, tree_width=..., right_width=..., right_visible=..., theme=new)` を作って `_restart_save_timer()` を呼ぶ
- 既存の `on_splitter_resized` も `theme=self.theme` を渡すよう更新する必要あり

---

## 調査3: Textual の `App.theme` 仕様

**実施日時**: 2026-04-27
**目的**: theme reactive の watch 可否、デフォルト値、不正値ハンドリングを確認する。

### 調査方法
- 既存依存 `textual[syntax]>=8.2,<9` の範囲を `pyproject.toml:14` で確認
- Textual 8.x のドキュメント / 公開情報を参照

### 調査結果
- Textual 8.x の `App.theme` は **reactive** 属性で、`watch_theme(old, new)` をオーバーライド可能
- 組み込みテーマ（`textual-dark`, `textual-light`, `nord`, `gruvbox`, `dracula`, `tokyo-night`, `solarized-light`, `monokai`, `flexoki`, `catppuccin-mocha`, `catppuccin-latte` など）は標準で同梱されている
- **不正なテーマ名を `self.theme = "..."` に代入すると `InvalidThemeError`（または `ThemeDoesNotExist`）が送出される**
- 起動時のデフォルトは `App.theme = "textual-dark"`（環境による）
- コマンドパレット（Ctrl+P）の "Change theme" は標準で組み込まれており、独自 Provider を書かなくても動作する

### 結論
- `on_mount` で `cfg.theme is not None` のときだけ `self.theme = cfg.theme` を try/except で適用
- 例外時は notify_error で「保存されたテーマ名が不正なため既定を維持」と通知し、保存値はそのまま残す（次回ユーザが変更したタイミングで上書き保存される）

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - 既存 YAML スキーマに optional フィールドを 1 つ追加するだけで永続化できる
  - 保存導線は完成した debounce パイプラインを再利用可能
  - Textual `App.theme` の watch_X コールバックで変更検知が標準提供されている
  - 新規依存なし、既存テストパターンを流用できる

### リスク
1. **後方互換破壊**: 旧 `config.yaml`（theme キー無し）が読めなくなる
   - 対策: `theme` を optional フィールド扱いとし、`version` は据え置く。`load_config` で theme キー欠落は警告無しで `None`
2. **不正テーマ名**: 別環境からコピーされた config が当該環境に無いテーマを指すケース
   - 対策: 適用は `try/except`、失敗時は notify_error + 保存値は維持（次回上書き保存に委ねる）
3. **保存頻度の増加**: テーマ切替のたびに save が走る
   - 対策: 既存 500ms debounce 設計に乗せるため、連打しても save は 1 回に集約される

### 推奨アプローチ
1. `AppConfig` に `theme: str | None = None` を追加（既存テストへの影響を最小化するため default 付き）
2. `save_config` の YAML payload に `theme` をトップレベルキーとして追加
3. `load_config` を str-only バリデータで拡張（型不一致は `_WARN_THEME_INVALID` の新警告）
4. `TuiApp.on_mount` で `cfg.theme` を try/except 適用
5. `TuiApp.watch_theme` を追加し、`_pending_config` 更新 + debounce save
6. `on_splitter_resized` 等の既存 pending 生成箇所も `theme=self.theme` を含めるよう統一

---

*調査結果は時系列順に記録されています。*
