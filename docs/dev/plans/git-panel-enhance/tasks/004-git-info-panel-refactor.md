---
id: "004"
title: "GitInfoPanel を Vertical(Static, OptionList) にリファクタしクリック Message を発火する"
status: done
priority: 2
dependencies: ["002", "003"]
estimated_complexity: medium
---

# Task: GitInfoPanel を Vertical(Static, OptionList) にリファクタしクリック Message を発火する

## Goal

現状 `Static` 単体の `GitInfoPanel` を `Vertical(Static, OptionList)` 構成に差し替え、worktree アイコン併記ヘッダ + 更新ファイル一覧 + クリック連動 Message 発火を実装する（FR-01, FR-02, FR-04, FR-06, FR-09, FR-10）。

## Interfaces

```python
# 🔵 PRD §5.3.3 — Static → Vertical へ変更し FileChosen Message を新設
class GitInfoPanel(Vertical):
    class FileChosen(Message):
        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        id: str | None = None,
    ) -> None: ...

    def compose(self) -> ComposeResult:  # 🔵 Static#git-header + OptionList#git-list を yield
        ...

    def on_mount(self) -> None:          # 🔵 既存挙動: 初回 refresh_status を呼ぶ
        ...

    def refresh_status(self) -> None:    # 🔵 既存外部 API（NFR-06 で維持）。内部は両ペイン更新へ拡張
        ...

    def on_option_list_option_selected(  # 🔵 FR-06: クリック / Enter で発火
        self, event: OptionList.OptionSelected
    ) -> None: ...
```

> 信号機:
> - 🔵 `FileChosen` クラス・`compose` 構造・`refresh_status` の呼び出し経路（PRD §5.3 / §5.4 で確定）
> - 🔵 `on_option_list_option_selected` のハンドラ命名は Textual の規約準拠（`on_<widget>_<event>`）

## Test Strategy

`tests/test_git_info_panel.py` を拡張する。`FakeGitInfo` を DI して deterministic にテストする。

- [ ] main worktree 想定（`get_worktree_kind` を `"main"` 固定にモック）でヘッダに `"🌿 <branch>"` が表示される
- [ ] linked worktree 想定でヘッダに `"🌴 <branch>"` が表示される
- [ ] 非 git（`NotAGitRepoError` → `get_worktree_kind` も `None`）でヘッダが `(not a git repo)` のみ、OptionList は空 or 非表示
- [ ] `list_changed_files` が 3 件返すモック状態で OptionList に 3 行が描画される（各行が `f"{symbol}  {rel_path}"` 形式）
- [ ] `Pilot` で OptionList の特定行を選択して Enter（`pilot.press("enter")`）すると `GitInfoPanel.FileChosen` Message が post され、`event.path` が選択行の `abs_path` と一致する
- [ ] `pilot.click` で同様に `FileChosen` が発火する
- [ ] `refresh_status()` 再呼び出しで OptionList が clear → 再追加され、件数が新しい状態と一致する
- [ ] 200 文字パスを持つ 1 件のとき OptionList が描画され例外を出さない（FR-05 の崩れ無し確認）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py`（全 60 行・現行 `Static` ベース実装）
  - `tests/test_git_info_panel.py`（既存テスト・`FakeGitInfo` パターン）
  - `src/aidd_fv/services/git_info.py:82-95`（`GitInfoService` Protocol — DI 経由で利用）
- 実装のヒント:
  - 親クラス変更（`Static` → `Vertical`）に伴い `super().__init__(id=id)` のままでよい（Vertical も同 signature）。
  - `compose()` は `yield Static("", id="git-header"); yield OptionList(id="git-list")` の 2 行で十分。
  - `refresh_status()` 内部では `self.query_one("#git-header", Static).update(...)` と `self.query_one("#git-list", OptionList).clear() / add_option(...)` を順に呼ぶ。
  - ヘッダ整形: `get_worktree_kind(self._cwd)` を呼んでアイコンを決定し、`f"{icon} {branch}"`（アイコンと branch の間は半角スペース 1 個・PRD §5.4.1）で `Text` を生成。`bold` style は維持。
  - OptionList の各 option には `id` または `data` に `abs_path` を埋める。`OptionList.add_option(Option(label, id=str(abs_path)))` 等で `event.option.id` から `Path` に戻す。
  - `on_option_list_option_selected` 内で `Path(event.option.id)` を取り出し `self.post_message(self.FileChosen(path))`。
  - 非 git 時は OptionList を `display=False` または空状態に保つ（PRD §5.4.2）。
- 注意事項:
  - `refresh_status()` の **呼び出し側 API は不変**（NFR-06）。`tui_app.py:248` の `panel.refresh_status()` は変更不要。
  - `Vertical` への切替で既存の `self.update(text)` 呼び出しは使えなくなる → ヘッダの `Static` に対する `.update()` に置き換える。
  - `OptionList` のオプション数が 0 のとき Textual の挙動に依存しないよう、空のときは `OptionList.display = False` にしておくと PRD §5.4.2 の「(not a git repo) のみ」表示と整合する。

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/git_info_panel.py`
- テスト: `tests/test_git_info_panel.py`（既存ファイルに追加）
