# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27 13:38:00

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 AI 関連コードの全体像

**実施日時**: 2026-04-27 13:36:30
**目的**: 既存の AI チャット実装と設定永続化基盤を把握

### 調査方法
- `find` / `grep` でファイル列挙
- `Read` で主要ファイルを精読

### 調査結果

#### 関連ファイル
- [services/ai_agent.py](../../src/aidd_fv/services/ai_agent.py)
  - `AIAgent` Protocol、`_HermesAdapter`、`create_ai_agent` ファクトリ
  - 強制パラメータ: `save_trajectories=False`, `disabled_toolsets=("terminal",)`,
    `skip_memory=True`, `skip_context_files=True`
  - API キー検出: `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY`
- [services/config.py](../../src/aidd_fv/services/config.py)
  - `AppConfig` (frozen dataclass) は `version`, `tree_width`, `right_width`,
    `right_visible`, `theme` を持つ
  - `load_config()` / `save_config()` は既に YAML atomic write 実装済み
  - 後方互換のキー追加パターンが確立 (theme で実証済み)
- [commands/widgets/ai_chat_panel.py](../../src/aidd_fv/commands/widgets/ai_chat_panel.py)
  - `agent: AIAgent | None` を受け、`@work(thread=True)` で `chat()` 呼出
  - `AICallError` 発生時は `_append_error` で RichLog に赤字表示するのみ
- [commands/widgets/help_screen.py](../../src/aidd_fv/commands/widgets/help_screen.py)
  - `ModalScreen` + `TabbedContent` 構造。現状タブ 1 枚 (Shortcuts)
  - 拡張は `compose()` に `with TabPane("AI", id=...)` を追加するだけ
- [commands/tui.py](../../src/aidd_fv/commands/tui.py)
  - 起動時に `create_ai_agent(model=model, enabled=not no_ai)` を呼ぶ
  - 結果を `TuiApp(agent=...)` に渡す

### 結論
既存基盤は良く整理されており、provider 抽象を入れる余地が十分ある。
`AIAgent` Protocol を最小限拡張 (`last_error` 追加) し、`create_ai_agent` の
シグネチャを拡張するアプローチが最適。

---

## 調査2: hermes-agent の API シグネチャ

**実施日時**: 2026-04-27 13:38:00
**目的**: ローカル LLM (LM Studio) 接続のため、`base_url` / `api_key`
の受け渡し方を確認

### 調査方法
- `.venv/lib/python3.12/site-packages/run_agent.py` を直接 grep / 部分読み

### 調査結果
`run_agent.AIAgent.__init__` のシグネチャ抜粋:

```python
def __init__(
    self,
    base_url: str = None,
    api_key: str = None,
    provider: str = None,
    api_mode: str = None,
    model: str = "",
    max_iterations: int = 90,
    disabled_toolsets: List[str] = None,
    save_trajectories: bool = False,
    skip_context_files: bool = False,
    skip_memory: bool = False,
    ...
)
```

ファイル冒頭ドキュメント:
```python
# 19: agent = AIAgent(base_url="http://localhost:30000/v1", model="claude-opus-4-20250514")
```

### LM Studio 接続パターン (確認済み)
- Default base_url: `http://localhost:1234/v1`
- Default API key: 空文字 OK (LM Studio 側で認証なし)
- Default model: LM Studio で読み込んだモデル名 (例: `lmstudio-community/Llama-3.2-3B`)

### 結論
hermes-agent はそのまま LM Studio に接続可能。`_create_hermes` の引数を
拡張するだけで実装完了。新規依存ゼロ。

---

## 調査3: AppConfig 拡張パターン

**実施日時**: 2026-04-27 13:38:00
**目的**: `ai` セクション追加時の後方互換維持を確認

### 調査結果
既存実装で `theme` フィールドが「キー欠落時 None / 不正値時警告 + None」
のパターンで実装されている (config.py L242-251)。これと同じパターンを
`ai` セクションに適用する。

```yaml
# 後方互換のキー追加例
version: 1
panes:
  tree_width: 30
  right_width: 40
  right_visible: true
theme: "dark"
ai:                          # 新規追加 (なくても起動する)
  provider: "local"          # "local" | "cloud"
  local:
    base_url: "http://localhost:1234/v1"
    model: "lmstudio-community/Llama-3.2-3B-Instruct"
    api_key: ""              # オプショナル
  cloud:
    model: "anthropic/claude-sonnet-4"
```

### 結論
`AIConfig` を frozen dataclass で追加し、`AppConfig.ai: AIConfig | None`
で保持。warning 経路は既存パターンを踏襲。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - hermes-agent が LM Studio (OpenAI 互換) を素で受ける構造
  - 既存 `AppConfig` / `HelpScreen` / `AIChatPanel` の拡張ポイントが明確
  - 新規依存ゼロ
  - 既存テスト (test_ai_chat_panel.py / test_help_screen.py / test_config_*.py)
    の差分が局所化できる

### リスク
1. **LM Studio サーバ未起動時の失敗パス** -
   対策: `create_ai_agent` で接続確認はせず、初回 `chat()` で `AICallError`
   を発生させ `last_error` 経由で UI に出す（軽量起動）
2. **frozen dataclass の構造変更による既存テスト破壊** -
   対策: `AIConfig` は別 dataclass にし、`AppConfig.ai` を `AIConfig | None`
   とすることで既存コンストラクタ呼び出しに影響を与えない
3. **API キー誤って config.yaml に保存** -
   対策: ドキュメントで env vars 推奨を明記、`api_key` フィールドはオプショナル

### 推奨アプローチ
- **段階1 (MVP)**: `AIConfig` 追加 → `create_ai_agent` 拡張 → `AIAgent.last_error`
  追加 → HelpScreen の AI タブ追加 → CLI `--ai-provider` オプション
- **段階2**: TUI 内 AI 設定編集 UI、設定変更後の hot reload
- **段階3**: hermes-agent のツール実行解禁、コンテキストファイル扱い

---

*調査結果は時系列順に記録されています。*
