---
name: theme_persistence_context
description: 配色永続化機能の整理されたコンテキスト
---
# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv の TUI（Textual）で、ユーザは Ctrl+P コマンドパレット経由で配色（theme）を切り替えられる。
しかし切り替えたテーマはセッション内のメモリ上に保持されるのみで、`config.yaml` には書き出されないため、次回起動時に Textual の規定テーマに戻ってしまう。
このセッションでは、ペイン幅・右ペイン可視性と同様に、テーマ名も `config.yaml` に永続化する変更を計画する。

---

## ユーザーストーリー

### As a aidd-fv のユーザ（開発者）
I want to TUI で選んだ配色を次回起動時にも保持してほしい
So that 起動のたびにテーマを選び直す手間をなくし、自分が好む可読性で作業に集中できる

---

## 要件定義

### 機能要件
1. **テーマ永続化フィールドの追加**
   - 説明: `AppConfig` dataclass に `theme: str | None = None` を追加。`None` は「ユーザ未指定（Textual デフォルト採用）」を意味する。
   - 優先度: 高
   - 実現方法: `services/config.py` の `AppConfig` を拡張し、`save_config` の YAML payload にトップレベル `theme` キーを追加。`load_config` は文字列 or None のみ許容、それ以外は None フォールバック+警告。

2. **テーマ変更の自動保存**
   - 説明: ユーザがコマンドパレットでテーマを変更した瞬間に、既存の 500ms debounce save パイプラインへ pending config を投げる。
   - 優先度: 高
   - 実現方法: `TuiApp` で `watch_theme(old, new)` を実装し、`_pending_config` の更新 + `_restart_save_timer()` を呼ぶ。

3. **起動時テーマ復元**
   - 説明: `on_mount` で `cfg.theme` が `None` でなければ `self.theme = cfg.theme` を実行。テーマが Textual に存在しない場合は警告し、デフォルトを維持する。
   - 優先度: 高
   - 実現方法: `tui_app.on_mount` で width 適用直後に theme を適用。例外（`textual.app.InvalidThemeError` 等）は notify_error に流す。

4. **後方互換**
   - 説明: 既存の `version=1` を据え置き、新しいキーは optional として扱う。旧 yaml も警告なく読み込める。
   - 優先度: 高
   - 実現方法: `_DEFAULT_CONFIG` に `theme=None` を含め、`load_config` で `theme` キー未存在は無視。

### 非機能要件
- **パフォーマンス**: 既存 debounce 設計を流用するため、追加の I/O は無し（save 1回に統合）
- **セキュリティ**: 文字列としてのテーマ名のみを保存。任意のコード実行はなく、Textual の theme 名空間に閉じる
- **可用性**: 不正テーマ名は警告のみで、UI 起動を阻害しない
- **保守性**: 既存テスト（`tests/test_config_service.py`）と同じスタイルで、theme フィールドのテストを追加

---

## 技術的考慮事項

### 既存システムとの統合
- `services/config.py:28` `AppConfig` に新フィールド追加（既存の3要素＋theme）
- `services/config.py:175` `load_config` の panes 検証ロジックの**外**で theme を読む（panes はペイン関連プロパティなので、theme はトップレベルが自然）
- `services/config.py:242` `save_config` の YAML payload に `theme` を追加
- `commands/tui_app.py:123` `on_mount` で `cfg.theme` 適用
- `commands/tui_app.py:153` `on_splitter_resized` と同じ `_pending_config` パターンで theme 変更を扱う `watch_theme` を追加

### 技術スタック
- **TUI**: Textual `>=8.2,<9`（`App.theme` は reactive、コマンドパレット内蔵）
- **設定保存**: PyYAML `>=6`（既存利用）
- **CLI**: Typer（変更なし）
- **テスト**: pytest + pytest-asyncio + textual.testing

### 制約条件
- `version` は 1 のまま据え置く（後方互換のため）
- 新規依存パッケージは導入しない
- 既存の atomic write + debounce 仕組みを再利用する

---

## ユーザーインターフェース

### 画面・機能一覧
1. Textual Command Palette（Ctrl+P）→ "Change theme" - 既存。変更はリアルタイム反映＋自動保存
2. 起動時 - 復元したテーマで MainScreen がレンダリング

### データフロー
1. ユーザが Ctrl+P → "Change theme" → 任意テーマ選択
2. Textual が `App.theme` を更新（reactive trigger）
3. `TuiApp.watch_theme(old, new)` 発火 → `_pending_config = AppConfig(..., theme=new)` + `_restart_save_timer()`
4. 500ms 後に `_flush_save()` → `save_config()` で YAML 書き込み
5. 次回起動時、`on_mount` が `cfg.theme` を読み出して `self.theme = cfg.theme` を実行

---

## 疑問点・未解決事項

- [x] 配色切替の手段は何か → Textual 標準コマンドパレット（Ctrl+P）の "Change theme"
- [x] テーマ名は何を保存するか → Textual の theme name 文字列（例: `textual-dark`, `nord`, `dracula` 等）
- [x] スキーマバージョンは上げるか → 上げない。optional フィールド追加のみで後方互換
- [ ] 不正なテーマ名が `config.yaml` に紛れた場合の挙動 → 適用時に try/except、警告して None にフォールバック（PRD で明文化）

---

*このコンテキストは対話を通じて継続的に更新されています。*
