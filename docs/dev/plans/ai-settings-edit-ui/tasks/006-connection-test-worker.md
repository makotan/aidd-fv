---
id: "006"
title: "接続テスト worker (local/cloud + 30s timeout)"
status: done
priority: 2
dependencies: ["004", "005"]
estimated_complexity: high
---

# Task: 接続テスト worker (local/cloud + 30s timeout)

## Goal

Test ボタン押下で `@work(thread=True)` 経由の接続テストを実行する (PRD F2 / F8 / §5.5)。**30 秒タイムアウト**を厳守し、テスト中はボタン群を `disabled=True` にして UI を非ブロックする。成功した場合のみ Save ボタンを有効化し、フォーム値タプルを `_test_ok_for_values` に保存する。`api_key` の生値はステータス行・notify・ログに出さない (NFR-004)。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py (HelpScreen クラスへ追加)

# Test 結果の型
@dataclass(frozen=True)
class _TestResult:
    ok: bool
    message: str  # status 行に表示する短文 (api_key 生値を含めない)

def _on_test_pressed(self) -> None:
    """🔵 PRD F2: バリデーション実行 → エラーならステータス行に表示して終了。
    OK ならボタン群 disabled、ステータス行を「テスト中...」、worker 起動。"""

@work(thread=True, exclusive=True)
def _run_connection_test(self, values: AIFormValues) -> None:
    """🔵 PRD §5.5: 接続テスト worker。
    - provider=local: urllib.request.Request(<base_url>.rstrip("/")+"/models",
        headers={"Authorization": f"Bearer {api_key or 'lm-studio'}"})
        を urlopen(req, timeout=30) で同期取得。HTTP 200 で成功
    - provider=cloud: temp_ai = AIConfig(provider="cloud", local=values から構築,
        cloud=AICloudConfig(model=values.cloud_model))
        agent = create_ai_agent(temp_ai, enabled=True)
        agent is None -> 失敗 ("API key not set or hermes unavailable")
        agent.chat("ping") を concurrent.futures.ThreadPoolExecutor + future.result(timeout=30) で実行
    - 結果は call_from_thread で _apply_test_result に渡す
    """

def _apply_test_result(self, values: AIFormValues, result: _TestResult) -> None:
    """🔵 メインスレッドで結果を反映。
    - 成功: status 行を "Test OK: <provider>", _test_ok_for_values = astuple(values),
      _set_save_enabled(True)
    - 失敗: status 行を "Test failed: <message>", _test_ok_for_values = None,
      _set_save_enabled(False)
    - いずれの場合もボタン群を再有効化 (Save は成功時のみ)"""
```

> 信号機:
> - 🔵 ほぼ全要素 (PRD §5.5 で文言・タイムアウト・分岐を明示)
> - 🟡 cloud で `Future.result(timeout=30)` ガード方式 (PRD §5.5 / リスク表ベストプラクティス)

## Test Strategy

- [ ] **バリデーション**: `local_base_url=""` のまま Test → status 行 `"Test failed: base_url is empty"`、`urlopen`/`agent.chat` は呼ばれない、Save は disabled のまま (PRD F8)
- [ ] **バリデーション**: `local_base_url="ftp://x/"` で Test → `"Test failed: base_url must start with http(s)://"`、urlopen 未呼出
- [ ] **バリデーション**: `local_model=""` で Test → `"Test failed: model is empty"`、urlopen 未呼出
- [ ] **local 成功**: `urllib.request.urlopen` をモック (status=200) → status 行 `"Test OK: local"`、Save 有効化、`_test_ok_for_values` 設定
- [ ] **local 失敗 HTTP 404**: `HTTPError` を raise させる → `"Test failed: HTTPError ..."` 等の短文、Save 無効
- [ ] **local 失敗 URLError**: `URLError` を raise → `"Test failed: URLError ..."`、Save 無効
- [ ] **local 失敗 timeout**: `socket.timeout` (もしくは `urlopen` 経由 timeout) → `"Test failed: timeout"` (PRD F2 受入基準)、Save 無効
- [ ] **base_url 末尾スラッシュ**: `http://localhost:1234/v1/` と `http://localhost:1234/v1` のどちらでも `/models` が **1 つだけ** 連結される (PRD F2 受入基準)
- [ ] **cloud 成功**: `create_ai_agent` をモックして agent を返し、`agent.chat("ping")` が文字列を返すように設定 → `"Test OK: cloud"`、Save 有効
- [ ] **cloud env キー無し**: `create_ai_agent` が `None` を返す → `"Test failed: API key not set or hermes unavailable"`、Save 無効 (PRD F2 受入基準)
- [ ] **cloud chat 例外**: `agent.chat` が `AICallError` を raise → `"Test failed: ..."`、Save 無効
- [ ] **cloud timeout**: `agent.chat` が 30 秒以上ブロック (`time.sleep(40)`) → 30 秒で `"Test failed: timeout"`、Save 無効 (Future.result(timeout=30) ガード)
- [ ] **api_key マスキング**: `local_api_key="secret-key-xyz"` で urlopen が `URLError("secret-key-xyz")` のように生キーを含むメッセージを raise した場合でも、status 行・log には `"secret-key-xyz"` が含まれない (NFR-004 — メッセージを汎用文言に整形する)
- [ ] **ボタン disabled**: テスト中 `#ai-form-test` / `#ai-form-save` / `#ai-form-reset` がすべて `disabled=True`、終了後に Test/Reset は再有効化、Save は成功時のみ
- [ ] **再テスト必須**: Test 成功後に Input を変更 → Save 再 disabled (この振る舞いはタスク005で実装済み、本タスクの worker 完了後にユーザが編集した場合の挙動を Pilot で確認)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py:92-101` (`@work(thread=True)` の使い方 / `call_from_thread` 経路)
  - `src/aidd_fv/services/ai_agent.py:213-228` (`AICallError` の発生条件)
  - `src/aidd_fv/services/ai_agent.py:231-304` (`create_ai_agent` シグネチャ)
- 実装のヒント:
  - `import urllib.request, urllib.error, socket` をモジュール冒頭に追加
  - `from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError` で cloud 側のタイムアウトガードを実装
  - cloud worker:
    ```python
    with ThreadPoolExecutor(max_workers=1) as ex:
        future = ex.submit(agent.chat, "ping")
        try:
            response = future.result(timeout=30)
        except FuturesTimeoutError:
            return _TestResult(False, "timeout")
    ```
    `@work(thread=True)` worker 内で `Future.result` を待つ二重ガード構造でよい (PRD §8 リスク表)
- 注意事項:
  - `api_key` の生値を含めないよう、catch する例外を `str(exc)` でそのまま流すのは避ける。例外型ごとに固定文字列 (`"HTTPError"`, `"URLError"`, `"timeout"`, `"unexpected error"`) に整形すること (NFR-004)
  - `urllib.error.HTTPError` で `code != 200` 扱い (urlopen は 4xx/5xx を HTTPError として raise する)
  - 200 以外の status_code (例: 300 系) も失敗扱い (PRD §5.5 — レスポンスステータス 200 以外は失敗)
  - cloud Test では `temp_ai.local` は **フォーム入力値そのままで構築**。チェック OFF でも api_key を反映する (`build_ai_config_for_runtime` 経由 / タスク 004)
  - Save ボタン有効化条件はフォーム値タプル一致のみ。テスト後にフォームが編集されたらタスク 005 の `_on_form_changed` が再 disabled する (本タスクは worker 完了時の状態反映のみ責任を持つ)

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/help_screen.py`
- テスト:
  - `tests/test_help_screen.py` (バリデーション + UI 制御部)
  - `tests/test_help_screen_connection_test.py` (新規 — local/cloud worker のモック検証)
