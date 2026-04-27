---
id: "005"
title: "HelpScreen の AI タブをフォーム化"
status: done
priority: 2
dependencies: ["002", "004"]
estimated_complexity: medium
---

# Task: HelpScreen の AI タブをフォーム化

## Goal

`HelpScreen._render_ai_tab` を Static/Label ベースから `Input` / `RadioSet` / `Checkbox` / `Button` のフォームへ刷新する (PRD F1 / F5 / F6 / §5.4)。フォーム初期値スナップショット (`_initial_ai_config`) を保持し、入力変更時に Save を再 disabled する状態遷移を実装する。本タスクでは Test / Save / Reset の **ハンドラ本体は scaffolding のみ** とし、実装はタスク 006 / 007 で行う。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py (HelpScreen クラスへ追加)

# 内部状態
self._initial_ai_config: AIConfig         # タブ初期化時のスナップショット (Reset 用)
self._test_ok_for_values: tuple | None    # Test 成功フォーム値タプル (Save 直前検証用)
self._app_config: AppConfig | None        # タスク002で受領済み

# Widget id
"#ai-form-provider"           # RadioSet
"#ai-form-local-base-url"     # Input
"#ai-form-local-model"        # Input
"#ai-form-local-api-key"      # Input(password=True)
"#ai-form-save-api-key"       # Checkbox
"#ai-form-test"               # Button
"#ai-form-save"               # Button (初期 disabled=True)
"#ai-form-reset"              # Button
"#ai-form-status"             # Static (ステータス行)

def _render_ai_tab(self) -> None:
    """🔵 PRD §5.4 のフォーム構造に差し替え。直近通信エラー / Config パスは末尾に維持。"""

def _current_form_values(self) -> AIFormValues:
    """🔵 現在の Widget 群から AIFormValues を構築 (タスク004 純関数を使う)。"""

def _set_save_enabled(self, enabled: bool) -> None:
    """🔵 #ai-form-save の disabled 切替ヘルパ。"""

def _on_form_changed(self) -> None:
    """🔵 入力変更時のフック。_test_ok_for_values をクリアし Save を再 disabled にする。"""

# Textual イベントハンドラ
def on_input_changed(self, event: Input.Changed) -> None: ...
def on_radio_set_changed(self, event: RadioSet.Changed) -> None: ...
def on_checkbox_changed(self, event: Checkbox.Changed) -> None: ...
```

> 信号機: すべて 🔵 (PRD F1 / §5.4 で構造・id を明示)。

## Test Strategy

- [ ] AI タブを開くと `ai_config` の値で各 Input/RadioSet/Checkbox が初期化される (provider RadioSet の選択状態 / Local Input 群の value / Checkbox=False)
- [ ] `ai_config=None` でも UI が壊れず、`AIConfig()` 既定値で描画される (Provider=local, Local Base URL=`http://localhost:1234/v1` 等)
- [ ] Cloud Model は **Label** で表示され、Input にはなっていない (PRD F1 受け入れ基準)
- [ ] Hint Static `Note: CLI override は UI 編集値より優先されません` が常に AI タブ上部に表示される
- [ ] 初期状態の `#ai-form-save` ボタンは `disabled=True`
- [ ] `#ai-form-status` の初期文言は `テスト未実行` 等の中立文言
- [ ] `_initial_ai_config` がタブ初期化時に渡された `ai_config` (or `AIConfig()`) のスナップショットになっている
- [ ] Input.Changed イベントで `_test_ok_for_values` が None にクリアされ、Save が disabled に戻る
- [ ] RadioSet.Changed (`local`→`cloud`) イベントでも同様に Save が disabled に戻る
- [ ] Checkbox.Changed (Save API Key オプトイン) でも同様
- [ ] 既存の「直近通信エラー」セクションと「Config パス」表示はフォームの下に維持される
- [ ] `_current_form_values()` が現在の Widget 値で `AIFormValues` を返す

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/help_screen.py:239-339` (現 `_render_ai_tab` / `_mount_active_agent_section` / `_mount_ai_config_section`)
  - `src/aidd_fv/services/config.py:30-61` (`AIConfig` 既定値)
  - `src/aidd_fv/commands/tui_app.tcss` (フォーム要素のスタイル追加が必要なら)
- 実装のヒント:
  - 既存の `_mount_active_agent_section` / `_mount_ai_config_section` は agent あり時の表示で参照されているため、フォーム化後も `_render_ai_tab` の **直近通信エラー以降** は既存の挙動 (agent.last_error 表示 / config_path 表示) を残すことに注意
  - フォーム要素の縦並びは `body.mount(...)` の順で組み立てる。ボタン群は `Horizontal()` コンテナを mount してその中に追加
  - RadioSet の選択状態は `RadioSet(*RadioButton(...), value="local")` で初期化、もしくは初期化後に `radio_set.action_toggle_button(index)` 等で設定
  - `_initial_ai_config = self._ai_config if self._ai_config is not None else AIConfig()` を `_render_ai_tab` 冒頭で確定させる
  - `_test_ok_for_values` 比較用には `dataclasses.astuple(values)` を使う (タスク004 の `AIFormValues` をそのまま渡す形でもよい)
- 注意事項:
  - 本タスクでは Test / Save / Reset の **ボタン押下ハンドラ本体は実装しない**。`on_button_pressed` で id を分岐し、各ハンドラを呼ぶ skeleton (`pass`) を置くだけにする
  - フォーム化により既存の `_render_ai_tab` テスト (Static で「Provider: ...」を表示など) が破綻する。テスト側を新フォーム構造へ書き換える必要あり
  - `Cloud Model: <model>` は `Label` で表示。**編集 UI ではない** ことを明示 (PRD F1 受入基準)

## Files

- 新規: なし (`help_screen_ai_form.py` はタスク004 で新規作成済み)
- 変更:
  - `src/aidd_fv/commands/widgets/help_screen.py`
  - `src/aidd_fv/commands/tui_app.tcss` (フォーム要素のレイアウト調整が必要な場合)
- テスト: `tests/test_help_screen.py` (フォーム初期化と状態遷移のケースを追加 / 既存 Static ベース検証を更新)
