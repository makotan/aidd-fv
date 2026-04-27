---
id: "003"
title: "GitInfoPanel ヘッダを Static → Select に置換"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: GitInfoPanel ヘッダを Static → Select に置換

## Goal

`GitInfoPanel.compose()` を `Static / Select` の出し分けに変更し、`refresh_status()` で
`list_worktrees` を呼んで Select の選択肢を更新する（PRD FR-01）。

## Interfaces

```python
# src/aidd_fv/commands/widgets/git_info_panel.py
from textual.widgets import Select

class GitInfoPanel(Vertical):
    def compose(self) -> ComposeResult:
        # 🔵 FR-01: Static の代わりに Select を mount。
        # 非 git 時は別途 Static を表示するため、両方 yield して
        # refresh_status で display を出し分ける戦略を採る。
        yield Static("", id="git-header-static")     # 🔵 非 git 用フォールバック
        yield Select([], id="git-header-select", prompt="")  # 🔵 worktree 選択
        yield _HScrollOptionList(id="git-list")

    def refresh_status(self) -> None: ...   # 既存 API。内部で Select.set_options を呼ぶ
```

選択肢ラベル仕様（PRD §5.4.1）:
- `🌿 main`（is_main=True）
- `🌴 <branch>`（linked & not detached）
- `🌴 (detached: <sha7>)`（detached HEAD: branch を `(detached: ...)` に置換）

`Select.set_options` に渡す `(label, value)` の `value` は `str(worktree.path)` を採用。

## Test Strategy

`tests/test_git_info_panel_select.py` を新設（pilot ベース）。

- [ ] worktree が複数あるとき Select に全 worktree が選択肢として並ぶ
- [ ] worktree が 1 個だけでも Select は表示される（項目 1 個）
- [ ] 現在の worktree が Select の初期値（`Select.value` が現在 worktree の path 文字列）
- [ ] 非 git ディレクトリでは Select は `display=False`、`#git-header-static` に `(not a git repo)`
- [ ] detached HEAD のラベルが `🌴 (detached: <sha7>)` 形式
- [ ] is_main と linked のアイコンがそれぞれ 🌿 / 🌴 になっている

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py:188-224` — 既存の compose / refresh_status
  - `WORKTREE_ICON_MAIN`, `WORKTREE_ICON_LINKED` 定数（既に services/git_info.py に存在）
- 実装のヒント:
  - `Select` は textual.widgets.Select。`Select.set_options(iter[(prompt, value)])` で再設定可能
  - 初期表示で `Select.value = str(self._cwd.resolve())` を設定
  - HEAD sha7 取得は別途必要なら `_run_git(cwd, ["rev-parse", "--short=7", "HEAD"])`
    の薄いヘルパを `services/git_info.py` に追加するか、`Worktree` に sha フィールドを追加する選択がある。
    🟡 シンプルさ重視で **Worktree dataclass に `head: str` を追加** する案を推奨（タスク 001 の小修正）。
    その場合は `is_detached=True` のとき `branch` を `f"(detached: {head[:7]})"` で組み立てる。
- 注意事項:
  - `current` worktree 判定は `(cwd).resolve()` と `Worktree.path.resolve()` の比較
  - `refresh_status` の既存 OptionList 更新ロジックは変更しない

## Files

- 新規:（無し）
- 変更:
  - `src/aidd_fv/commands/widgets/git_info_panel.py`
  - `src/aidd_fv/services/git_info.py`（必要なら `Worktree.head` 追加 = 001 への小修正）
- テスト: `tests/test_git_info_panel_select.py` (新規)
