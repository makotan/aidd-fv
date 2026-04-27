---
name: theme_persistence_index
description: 配色（app.theme）永続化機能の検討セッション・インデックス
---
# ラバーダックセッション - インデックス

**開始日時**: 2026-04-27
**最終更新**: 2026-04-27
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
TUI でユーザが配色（テーマ）を切り替えても、アプリ再起動時に既定値に戻ってしまう。
config を拡張して選択中のテーマを `config.yaml` に保存し、次回起動時に復元する。

### カテゴリ
既存機能の改善

### 優先度
中 - 近い将来必要（UX 上のストレスが顕在化）

### 現在のステータス
- **イテレーション**: 1/10
- **フェーズ**: PRD作成完了
- **進捗**: 既存 config 構造の調査完了。Textual `App.theme` reactive を起点とした保存導線を確定。

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document

---

## クイックサマリー

### 主要な要件
1. `AppConfig` に `theme: str | None` を追加し YAML へ往復保存する
2. テーマ変更を `watch_theme` で検知し、500ms debounce save に乗せる（既存ペイン幅と同じ仕組み）
3. 起動時 `on_mount` で `cfg.theme` を `self.theme` に適用する

### 技術的な考慮事項
- Textual 8.x の `App.theme` は reactive（builtin command palette で切替）
- 既存 schema version は 1。`theme` を任意キーとして追加し、`version` は据え置きで後方互換維持
- `pyyaml` のみで対応可。新規依存なし
- 不正なテーマ名は Textual 側が `ThemeDoesNotExist` を投げるため、適用時に try/except で握って警告フォールバック

### 次のステップ
- PRD レビュー → タスク分解（dev-plan）→ 実装（dev-impl）

---

*セッションの詳細は各ファイルを参照してください。*
