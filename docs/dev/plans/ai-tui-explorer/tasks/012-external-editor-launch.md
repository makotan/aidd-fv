---
id: "012"
title: "外部エディタ起動（e キー / suspend / 再読込）"
status: done
priority: 3
dependencies: ["008"]
estimated_complexity: low
---

# Task: 外部エディタ起動（e キー / suspend / 再読込）

## Goal

`e` キーで `$EDITOR` を起動する。Textual の `App.suspend()` で TUI を一時停止し、エディタ終了後に `FileViewPane.reload()` で内容を再読み込みする。`$EDITOR` は **必ず argv 直接呼び**（FR-403, NFR-103）で起動する。

## Interfaces

```python
# tui_app.py 差分
from agent_tsumiki.services.file_io import EditorLaunchError, launch_editor


class TuiApp(App[None]):
    def action_external_editor(self) -> None:                # 🔵 FR-105
        if self.current_path is None:
            self.bell()
            return
        with self.suspend():                                  # 🔵 FR-106 / AC-011
            try:
                self._fio.launch_editor(self.current_path)
            except EditorLaunchError as e:
                self._notify_error(f"editor failed: {e}")
                return
        self.query_one(FileViewPane).reload()

    def _notify_error(self, msg: str) -> None:
        chat = self.query_one(AIChatPanel)
        chat._append_error(msg)                              # 🟡 RichLog 経由で表示
```

## Test Strategy

- [ ] Pilot で `current_path` を設定後 `pilot.press("e")` → fake fio の `launch_editor(path)` が呼ばれる（spy で argv 検証）
- [ ] エディタから戻った後 `FileViewPane.reload()` が呼ばれる（spy）
- [ ] `current_path is None` のとき `e` キーは no-op（`launch_editor` が呼ばれない）
- [ ] `EditorLaunchError` を投げる fake fio で RichLog にエラー表示、アプリは継続
- [ ] fake fio の `launch_editor` が `subprocess.run([editor, str(path)], shell=False, ...)` 相当の argv 形式で呼ばれることを TASK-003 のユニットテストで担保（cross-check）
- [ ] `EDITOR` 環境変数が `vi` の場合の挙動（既定値）と、未設定時の `vi` フォールバックがそれぞれ通る（モックで分岐確認、🟡）

## Implementation Notes

- `App.suspend()` は context manager。`with self.suspend():` ブロック内で標準入出力を呼び出し元に明け渡す。エディタ終了後ブロックを抜けると Textual が再開する。
- `launch_editor` の **argv 直接呼び**は TASK-003 で実装済。本タスクではそれを呼ぶだけ。再度シェル経由で呼ばないよう、行追加で `subprocess` を直接叩かないこと（コードレビューで要確認、AC-022）。
- `current_path is None` のとき、ベル + RichLog メッセージのどちらか好みで良いが、ユーザに気付かせるためには無音より bell の方が望ましい。
- `_notify_error` の表示先は RichLog を流用するのが MVP では十分。専用 status bar は後続。

## Files

- 変更: `src/agent_tsumiki/commands/tui_app.py`（action_external_editor + _notify_error）
- 新規: `tests/test_tui_app_editor.py`

## 関連要件

- FR-105, FR-106, FR-403
- NFR-103, NFR-203
- AC-011, AC-022
