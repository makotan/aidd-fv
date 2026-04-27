---
id: "001"
title: "AIChatPanel.set_agent を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: AIChatPanel.set_agent を追加

## Goal

`AIChatPanel` に `set_agent(agent: AIAgent | None) -> None` を新設し、稼働中の AIAgent インスタンスをメインスレッドから差し替えられるようにする (PRD F4 / §5.3)。差し替え時に Input の `disabled` / `placeholder` を再設定し、RichLog に `[dim]AI agent reloaded[/dim]` を追記する。

## Interfaces

```python
# src/aidd_fv/commands/widgets/ai_chat_panel.py
class AIChatPanel(Widget):
    def set_agent(self, agent: AIAgent | None) -> None:    # 🔵 新設 (PRD §5.3)
        """🔵 self._agent を差し替え、Input の状態を再設定し、
        RichLog に AI agent reloaded を追記する。メインスレッド限定。

        - agent is None: Input.disabled=True, placeholder="AI disabled - set ANTHROPIC_API_KEY etc."
        - agent あり:   Input.disabled=False, placeholder="Ask the AI..."
        """
```

## Test Strategy

- [ ] `set_agent(None)` 呼出後、`#ai-input` が `disabled=True` かつ `placeholder` が `"AI disabled - set ANTHROPIC_API_KEY etc."`
- [ ] `set_agent(<実体>)` 呼出後、`#ai-input` が `disabled=False` かつ `placeholder` が `"Ask the AI..."`
- [ ] `set_agent` 呼出後、`#ai-log` の RichLog 末尾行に `AI agent reloaded` を含む文字列が追記される
- [ ] `set_agent(None)` → `set_agent(<実体>)` の連続切替でも Input 状態と placeholder が正しく更新される
- [ ] `set_agent` 呼出後、内部 `self._agent` が引数の通りに更新される（後続 `_call_agent_worker` がその agent を参照する）
- [ ] エッジケース: 同じ agent を 2 回 `set_agent` してもクラッシュしない (RichLog には 2 行追記される)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py` (現 `AIChatPanel.__init__` / `compose` / `on_mount` で `placeholder` 文字列を確認)
- 実装のヒント:
  - `placeholder` 文字列は既存 `compose()` 内のリテラルと完全一致させる (テスト互換 / 視覚一貫性)
  - `query_one("#ai-input", Input)` / `query_one("#ai-log", RichLog)` を取得して属性を上書き
  - markup は `[dim]AI agent reloaded[/dim]` を維持 (PRD §5.4 ユーザーフロー 5)
- 注意事項:
  - `_call_agent_worker` 中に `set_agent` が呼ばれた場合は、進行中 worker は **古い `agent` を参照したまま走り切る** 設計でよい (PRD §8 リスク表参照)。本タスクでは `set_agent` 自体に worker 制御は入れない
  - メインスレッド呼出を前提とするため、`call_from_thread` ガードや lock は導入しない (NFR-005 / 既存設計準拠)

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/ai_chat_panel.py`
- テスト: `tests/test_ai_chat_panel.py` (新規ケース追加)
