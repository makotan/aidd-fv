---
name: AI+TUI ファイルエクスプローラ - コンテキスト
description: 要件と技術情報の整理（対話で更新される）
---

# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 12:00:00

[← インデックスに戻る](./index.md)

---

## アイデアの概要

ターミナル上で動作する AI 機能付きファイルエクスプローラ。
左にディレクトリツリー、中央にファイルビュー / 簡易エディタ / diff、右に git 情報と AI チャット。
マウス操作対応。Textual で UI、hermes-agent で AI 機能を提供する。

agent-tsumiki の新規サブコマンド `agent-tsumiki tui [PATH]` として実装する。将来的に OSS 公開を見据える。

---

## ユーザーストーリー

### As a 開発者
I want to ターミナルから抜けずに、ディレクトリ閲覧 / ファイル確認 / diff 確認 / git 状態確認 / AI 支援 を一画面で行いたい
So that エディタ・git CLI・AI チャットツールを切り替える手間を減らして、コードレビューや変更追跡に集中できる

### As an OSS ユーザ
I want to API キーさえあればすぐ動かせるシンプルな TUI が欲しい
So that 重い IDE をインストールしない環境でも AI 支援を活かせる

---

## 要件定義（確定版・MVP）

### 機能要件
1. **ディレクトリツリー（DirectoryTree）** - 起動時の引数 PATH をルートに、マウス・キーボードで展開・選択
2. **ファイルビュー（読み取り中心）** - `TextArea` でシンタックスハイライト付き表示
3. **簡易編集 + 保存** - `Ctrl+S` で保存。本格編集は意図しない
4. **外部エディタ起動** - `e` キー等で `$EDITOR` を起動し、終了後に再読み込み
5. **diff タブ** - 選択ファイルに対して `git diff -- <path>` を Rich の `Syntax(language="diff")` で表示
6. **git 情報パネル** - 現在のブランチ、変更ファイル一覧、`git status -s` の結果を表示（読み取り専用）
7. **AI チャット（hermes-agent）** - 右下ペインで対話。コマンド: ファイル要約 / diff 説明 / 修正提案
8. **マウス操作** - クリックでツリー展開・ペイン選択・スクロール

### 非機能要件
- **応答性**: AI 呼び出しは Worker でバックグラウンド実行。UI を 100ms 以上ブロックしない
- **依存**: Textual / hermes-agent を `uv add` で追加
- **認証**: API キーは環境変数（`ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY` 等）
- **品質**: Ruff lint / format パス、pytest スモークテスト
- **OSS 公開可能性**: README / セットアップ手順 / ライセンス整備

---

## 技術的考慮事項

### 既存システムとの統合
- `src/agent_tsumiki/cli.py` に `tui` サブコマンドを Typer で登録
- `src/agent_tsumiki/commands/tui.py`（新規）に Textual `App` 実装
- `src/agent_tsumiki/services/git_info.py`（新規）で `git` サブプロセス呼び出しをラップ
- `src/agent_tsumiki/services/ai_agent.py`（新規）で hermes-agent をラップ（quiet_mode / disabled_toolsets / skip_memory を強制）

### 技術スタック
- **TUI**: Textual
- **AI**: hermes-agent（git+https://github.com/NousResearch/hermes-agent.git）
- **git**: 標準 `subprocess` で `git` コマンドを呼ぶ（pygit2 等は導入しない）
- **シンタックスハイライト**: Textual `TextArea` + Rich `Syntax`

### 制約条件
- ユーザは Textual / hermes-agent 初学者 → 構造をシンプルに保つ
- Python >= 3.12
- 行長 88、ruff 整形、絶対インポート
- hermes-agent は同期 API → Textual の `@work(thread=True)` で必ずワーカー化

---

## ユーザーインターフェース

### レイアウト
```
┌────────────────────────────────────────────────────────────┐
│ Header: agent-tsumiki tui                              [?] │
├──────────┬──────────────────────────────┬──────────────────┤
│ Tree     │  Tabs: [View][Diff]          │ Git Info         │
│ (Dir)    │  ┌──────────────────────┐    │  branch: main    │
│  src/    │  │  TextArea            │    │  M src/cli.py    │
│   cli.py │  │  ...                 │    │  ?? new.py       │
│   ...    │  │                      │    ├──────────────────┤
│          │  │                      │    │ AI Chat          │
│          │  └──────────────────────┘    │  > summarize     │
├──────────┴──────────────────────────────┴──────────────────┤
│ Footer: Ctrl+S=Save  e=$EDITOR  Ctrl+A=AI  Ctrl+Q=Quit     │
└────────────────────────────────────────────────────────────┘
```

### キーバインド（案）
- `Enter` / クリック: ツリー項目を開く
- `Tab`: ペイン切替
- `Ctrl+S`: 保存
- `e`: 外部エディタ（`$EDITOR`）起動
- `Ctrl+A`: AI コマンドパレット（要約 / diff 説明 / 修正提案）
- `Ctrl+R`: ファイル再読み込み
- `Ctrl+Q`: 終了

### データフロー
1. ツリーで選択 → ファイル内容を `TextArea` に読み込み + `git diff` を Diff タブに準備
2. ユーザが AI コマンド呼び出し → `@work` ワーカーで hermes-agent.chat() 実行 → 結果を `RichLog` にストリーム
3. git パネルは N 秒ごと or ファイル保存後に `git status -s` を再実行

---

## 疑問点・未解決事項

- [x] hermes-agent の正体・API → 調査済み（research.md 参照）
- [x] AI 機能のスコープ → 説明 + 修正提案
- [x] エディタの本格度 → 簡易 + 外部エディタ起動
- [x] git 操作の範囲 → 表示のみ
- [x] ターゲット → 将来 OSS 公開
- [ ] AI のデフォルトモデル選定（`anthropic/claude-sonnet-4` を提案）
- [ ] 起動引数の細かい仕様（`tui` の引数 / オプション）
- [ ] 修正提案 UI の詳細（diff 形式で提案 → コピー or 適用ボタン？）
