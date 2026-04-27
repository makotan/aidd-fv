---
id: "008"
title: "Pilot 統合テストと ruff/format クオリティゲート"
status: done
priority: 3
dependencies: ["001", "002", "003", "004", "005", "006", "007"]
estimated_complexity: medium
---

# Task: Pilot 統合テストと ruff/format クオリティゲート

## Goal

タスク 001-007 を組み合わせた **エンドツーエンドのユーザーフロー** を `textual.pilot` で検証し、PRD §10 「成功の指標」を満たすことを保証する (PRD §7 統合テスト)。最後に `uv run pytest` / `uv run ruff check .` / `uv run ruff format --check .` をすべて pass させる。

## Interfaces

統合テストファイル `tests/test_help_screen_e2e.py` を新規追加し、以下のユーザーフローを Pilot で検証する。

```python
# 検証シナリオ (テストケース)
async def test_ai_settings_save_and_reload_flow(monkeypatch, tmp_path):
    """🔵 PRD §5.4 ユーザーフロー全体:
    1. TuiApp 起動 (env XDG_CONFIG_HOME を tmp_path に固定)
    2. ? で HelpScreen 開、AI タブを選択
    3. Local Base URL を編集
    4. Test ボタン押下 (urlopen をモックして 200 を返す)
    5. status 行が "Test OK: local" になり Save が enabled
    6. Save ボタン押下
    7. config.yaml が tmp_path に書かれる
    8. TuiApp._agent が新インスタンスに差替、AIChatPanel._agent も更新
    9. RichLog 末尾行に "AI agent reloaded"
    10. ESC で HelpScreen 閉じてもチャット入力が再開できる
    """

async def test_cloud_test_failure_keeps_save_disabled(monkeypatch):
    """🔵 PRD F4 受入基準: cloud 切替時に env キー無しで create_ai_agent が None
    を返す場合、Test 失敗 → Save disabled のまま、現 agent も差し替えられない。"""
```

## Test Strategy

### 統合テスト (Pilot)

- [ ] **正常系フロー**: 上記 `test_ai_settings_save_and_reload_flow` が pass する
- [ ] **cloud 失敗フロー**: `create_ai_agent` をモックして None を返させ、Test 失敗 → Save disabled の状態で `replace_ai_agent` が呼ばれないことを確認
- [ ] **未保存破棄**: HelpScreen で編集後 ESC で閉じる → `config.yaml` が更新されない / 再度 `?` で開くと最後に保存された (or 初期) `ai_config` が表示される (PRD F7)
- [ ] **CLI override 非反映**: `--ai-provider cloud` 相当で起動しても、フォーム初期値 Provider は `AppConfig.ai.provider` (CLI 反映前の値) を表示する (PRD F5)
- [ ] **agent 再生成では CLI override を渡さない**: Save 後の `replace_ai_agent` 呼出で `create_ai_agent` の引数が `(self._ai_config, enabled=True)` のみであることを確認 (override 系 None)
- [ ] **api_key マスキング目視確認**: 統合テスト中に RichLog / status 行 / notify 全てに生 api_key 文字列が含まれないことを `expect_text_not_in` 相当で検証

### 既存テスト互換

- [ ] `tests/test_help_screen.py` の既存「Static で Provider/Model/Base URL を表示」系テストは新フォーム構造へ書き換え済み (タスク 005 で対応済みのはずだが、本タスクで全件 grep で確認)
- [ ] `HelpScreen()` / `HelpScreen(current_pane)` の引数なし呼出は依然として動作する (NFR-005)
- [ ] `AIChatPanel(agent=None)` で disabled モード初期化が壊れていない (タスク 001 の `set_agent` 追加で `compose` 既存挙動を破壊しないこと)

### クオリティゲート

- [ ] `uv run pytest` 全 pass
- [ ] `uv run ruff check .` 警告ゼロ
- [ ] `uv run ruff format --check .` 差分ゼロ
- [ ] (任意) `uv run pytest --cov` でカバレッジ低下が無いことを目視確認

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_help.py` (Pilot ベースの HelpScreen push 検証パターン)
  - `tests/test_ai_chat_panel.py` (`monkeypatch` で agent をモックするパターン)
  - `tests/test_config_service.py` (`tmp_path` + `monkeypatch.setenv("XDG_CONFIG_HOME", ...)` で config.yaml ラウンドトリップ)
- 実装のヒント:
  - Pilot 起動: `async with app.run_test() as pilot: ... await pilot.press("?") ... await pilot.click("#ai-form-test")` のパターンを使う
  - `urlopen` モック: `monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=...: ResponseStub(status=200))` でクラス stub を返す
  - `create_ai_agent` モック: `monkeypatch.setattr("aidd_fv.commands.widgets.help_screen.create_ai_agent", lambda *a, **kw: stub_agent)`
  - 30 秒タイムアウトのテストは `monkeypatch.setattr("aidd_fv.commands.widgets.help_screen.urlopen", lambda *a, **kw: time.sleep(40) or stub)` のような長時間スリープを **小さい timeout でショートサーキット**して検証 (実テストで 30 秒待つのは避ける)
- 注意事項:
  - `app.run_test()` 内では `tmp_path` への config パス置換のため、`monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))` を **App 構築前に**設定する
  - Textual のフォーカス挙動でフォーム要素にフォーカスを移すために `await pilot.press("tab")` を活用する
  - `replace_ai_agent` が **メインスレッドから呼ばれる** ことの検証は、worker 完了後の `call_from_thread` 経由で発火していれば自動的に保証される (個別の thread ID 検証は不要)

## Files

- 新規:
  - `tests/test_help_screen_e2e.py`
- 変更: なし
- テスト: 自タスクが Pilot 統合テスト本体
