---
id: "010"
title: "FileViewPane の Diff タブを DiffView に差し替え"
status: done
priority: 1
dependencies: ["006"]
estimated_complexity: medium
---

# Task: FileViewPane の Diff タブを DiffView に差し替え

## Goal

`FileViewPane` の `compose()` で yield していた `Static(id="diff-static")` を `DiffView(git=..., cwd=..., id="diff-view")` に置換し、`show_diff(path)` を `DiffView` へ delegate する。`on_tabbed_content_tab_activated` の lazy 取得は維持。

## Interfaces

```python
# 🔵 PRD §5.4 (file_view_pane.py の変更)
class FileViewPane(Vertical):
    def compose(self) -> ComposeResult:
        ...
        with TabbedContent(id="file-view-tabs"):
            with TabPane("View", id="view-tab"):
                yield AnnotatedTextArea(...)
            with TabPane("Diff", id="diff-tab"):
                yield DiffView(
                    git=self._git,
                    cwd=self._cwd,
                    id="diff-view",
                )

    def show_diff(self, path: Path) -> None:
        # 🔵 単純な delegate。エラーハンドリング・フォールバックは DiffView 側に集約
        self.query_one("#diff-view", DiffView).show_diff(path)
```

## Test Strategy

- [ ] 既存 `tests/test_file_view_pane.py` の load / reload / dirty / save 系が全 PASS (regression)
- [ ] Diff タブに切替えると `DiffView.show_diff(path)` が呼ばれる (FakeGitInfo の get_diff_calls 増)
- [ ] Diff タブ切替の **初回のみ** `get_diff` が呼ばれる (View タブ操作中は 0 回; PRD NFR-P1)
- [ ] 別ファイル選択 → Diff タブで該当 path の `get_diff` が呼ばれる
- [ ] Diff タブで再度同じファイルを選んで戻ってきたとき、必要に応じて `get_diff` が再呼出される (現行と同等のキャッシュ方針)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` の `compose` / `show_diff` / `on_tabbed_content_tab_activated`
  - 旧 `_diff_renderable` 等のヘルパが既存テストから参照されていれば段階的に削除する
- 実装のヒント:
  - `FileViewPane.__init__` が `git: GitInfoService`, `cwd: Path` を既に保持しているので、それを `DiffView` の `__init__` にそのまま渡す
  - `on_tabbed_content_tab_activated` で Diff タブ activated → `self.show_diff(self._loaded.path)` を呼ぶ既存ロジックを維持
  - DiffView の focus 取得: TabActivated 時に `self.query_one("#diff-view", DiffView).focus()` を追加 (Task 007 の BINDINGS が効くため必須)
- 注意事項:
  - 旧 `Static(id="diff-static")` を参照している既存テストがあれば、新 `id="diff-view"` または `DiffView` instance への参照に書き換える
  - `compose` 内に直接 `DiffRenderer` を構築するのは避け、`DiffView.__init__` 内部で構築する (Task 006 で配線済み)
  - `_loaded` が `None` の状態で Diff タブ activated → `show_diff` は呼ばない (current path がない)

## Files

- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト (regression): `tests/test_file_view_pane.py` (旧 Static 参照を更新)
- テスト (新規): `tests/test_file_view_pane_diff_tab.py` (DiffView 連携と TabActivated の挙動)
