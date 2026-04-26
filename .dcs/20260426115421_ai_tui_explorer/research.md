---
name: AI+TUI ファイルエクスプローラ - 調査結果
description: hermes-agent / Textual 技術調査メモ
---

# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 11:54:21

[← インデックスに戻る](./index.md)

---

## 調査1: hermes-agent (Nous Research)

**実施日時**: 2026-04-26 11:54:21
**目的**: ライブラリ利用方法、API、依存、認証、組み込みやすさを把握

### 調査方法
- WebSearch + WebFetch で公式ドキュメント `hermes-agent.nousresearch.com` を確認

### 調査結果

**正体**: Nous Research が公開する OSS の self-improving AI agent。GitHub: NousResearch/hermes-agent。

**インストール**:
```bash
uv add git+https://github.com/NousResearch/hermes-agent.git
# ※ uv の場合 pyproject.toml に source 指定が必要
```

**Python API**:
```python
from run_agent import AIAgent

agent = AIAgent(
    model="anthropic/claude-sonnet-4",   # OpenRouter 形式
    quiet_mode=True,                      # TUI 組み込みでは必須
    skip_context_files=True,              # AGENTS.md ロードをスキップ
    skip_memory=True,                     # 永続メモリ無効化（軽量化）
    disabled_toolsets=["terminal"],       # 自前のTUIと衝突するため除外推奨
)
response: str = agent.chat("...")
```

`run_conversation()` で `final_response` / `messages` / `task_id` を取れる。会話履歴を渡し直せばマルチターン可能。

**環境変数 / 認証**:
- `OPENROUTER_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` のいずれか必須

**重要なポイント / 注意**:
- ⚠️ **同期API**。async/await は非対応に見える → Textual の event loop から呼ぶ場合は `asyncio.to_thread()` または Worker でラップする必要あり
- ⚠️ `quiet_mode=True` 必須（さもないと標準出力を汚染して TUI が崩れる）
- ⚠️ ツールセットに `terminal` が含まれる → 自前 TUI と競合するので `disabled_toolsets=["terminal"]` を推奨
- ✅ スレッドセーフではない → スレッドごとに新規 AIAgent インスタンスを作成
- ✅ `max_iterations` でツール反復制限可能（コスト制御）

### 結論
ライブラリとして組み込み可能。ただし「同期 API」「重い初期化」「terminal toolset との競合」の3点に注意。
Textual の `@work(thread=True)` または `asyncio.to_thread()` 経由で呼び出す設計が必要。

---

## 調査2: Textual のウィジェット

**実施日時**: 2026-04-26 11:54:21
**目的**: 必要な UI 部品が標準で揃うかを確認

### 調査結果

| 機能 | 利用ウィジェット | 備考 |
|-----|---------------|-----|
| ディレクトリツリー | `DirectoryTree` | ファイル/フォルダ構造、マウス展開対応 |
| ファイル表示 / 編集 | `TextArea` | シンタックスハイライト付き複数行エディタ |
| diff 表示 | `textual-diff-view`（3rd party） or 自前で `Static` + Rich の `Syntax`/`Text` | unified / split レイアウト両対応 |
| AIチャット出力 | `RichLog` | スクロール可能なログパネル |
| サイドバー / レイアウト | `Container` / `Horizontal` / `Vertical` / `TabbedContent` | DOMライクなレイアウト |
| キーバインド表示 | `Footer` / `Header` | 標準で用意 |
| マウス操作 | フレームワーク全体で対応 | クリック・スクロール・ドラッグ |

### 結論
必須ウィジェットは概ね標準で揃う。diff だけ第三者ライブラリ or 自作が必要。
Textual は Python ネイティブの `async` フレームワークなので、AI 呼び出しは `@work` デコレータでバックグラウンド実行する設計が自然。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 中〜高
- **理由**:
  - 必要な UI コンポーネントは Textual 標準でほぼ揃う
  - hermes-agent も Python ライブラリとして使える API を持つ
  - ただしユーザは両ライブラリ初学者 + hermes-agent の同期/非同期問題があり、習熟期間が必要

### リスク
1. **hermes-agent の同期 API による UI ブロッキング**
   - 対策: Textual の `@work(thread=True)` または `asyncio.to_thread()` でワーカー化
2. **hermes-agent のリソース消費**
   - 対策: `skip_memory=True`, `skip_context_files=True`, `enabled_toolsets` を絞る
3. **diff 表示の品質**
   - 対策: MVP は `git diff` の出力を Rich の `Syntax(language="diff")` で色付け表示。高度化は後フェーズ
4. **API キー管理**
   - 対策: 環境変数前提。CLI 起動時にキー未設定なら警告
5. **Textual TextArea を「エディタ」として使うときの保存挙動**
   - 対策: 明示的な「保存（Ctrl+S）」アクションを定義。自動保存しない
6. **ターミナル toolset 衝突**
   - 対策: `disabled_toolsets=["terminal"]` で固定

### 推奨アプローチ（MVP）
- **ペイン構成**: 左=DirectoryTree、中央=TextArea（読み取り or 編集）、右上=git ステータス、右下=AI チャット
- **diff モード**: ファイル選択時に「View / Edit / Diff」をタブ切り替え。Diff は `git diff -- <path>` の出力を `Syntax` で色付け
- **AI 連携**: コマンドパレット or キーバインド（例: `Ctrl+A`）で「現在のファイルを要約」「diff を説明」「修正案を提示」を hermes-agent に投げる
- **非同期化**: AI 呼び出しはすべて `@work(thread=True)` ワーカーで実行、結果は `RichLog` にストリーム表示
- **git 操作**: MVP は表示のみ（`git status`, `git diff` のサブプロセス呼び出し）。stage/commit は v2

### MVP に含めない（v2 以降）
- 高度な diff（textual-diff-view 統合）
- LSP 連携・コード補完
- マルチタブ編集
- ターミナル埋め込み
- AI による自動修正適用（提案表示まで）
