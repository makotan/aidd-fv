---
id: "006"
title: "DiffView Widget 骨格 (compose, reactive, show_diff)"
status: done
priority: 1
dependencies: ["001", "002"]
estimated_complexity: medium
---

# Task: DiffView Widget 骨格

## Goal

`Static` を継承した `DiffView` Widget を新規作成し、`mode` / `scope` reactive、`show_diff(path)`、`refresh_diff()` を実装。`get_diff` → `parse_diff_to_pairs` → `DiffRenderer` → `update()` の配線を入れ、フォールバック表示 (非 git / 空 / バイナリ) も含める。

> Task 003〜005 の `DiffRenderer` 実装と並行で進める場合は、本タスク内で `DiffRenderer` をモックして配線テストのみ通し、後で結合する。本依存グラフでは `DiffRenderer` 完成 (005) を待たずに 006 着手可能とする。

## Interfaces

```python
# 🔵 PRD §FR-06 / §FR-07 / §FR-08 / §FR-10 / §5.3
DiffMode = Literal["side_by_side", "inline"]

class DiffView(Static):
    DEFAULT_CSS = ""    # 🔵 Task 009 で本格定義

    mode: reactive[DiffMode] = reactive[DiffMode]("side_by_side")  # 🔵 FR-08
    scope: reactive[DiffScope] = reactive[DiffScope]("head")       # 🔵 FR-08

    can_focus: ClassVar[bool] = True   # 🔵 BINDINGS が効くため必須 (Task 007 と整合)

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        renderer: DiffRenderer | None = None,  # 🟡 テスト容易性のため DI
        id: str | None = None,
    ) -> None: ...

    def show_diff(self, path: Path) -> None: ...
    # 🔵 path を保存して refresh_diff() を呼ぶ

    def refresh_diff(self) -> None: ...
    # 🔵 _path が None なら何もしない
    # 🔵 git.get_diff(scope=self.scope) で取得 → バイナリ判定 → parse_diff_to_pairs
    # 🔵 hunks をキャッシュ (mode 切替時の再 git 起動回避; PRD NFR-P3)
    # 🔵 renderer.render_*(hunks) → self.update(renderable)

    def watch_mode(self, _old: DiffMode, _new: DiffMode) -> None: ...
    def watch_scope(self, _old: DiffScope, _new: DiffScope) -> None: ...
```

### フォールバック表示 (PRD §FR-10)

| ケース | 表示 |
|--------|------|
| `NotAGitRepoError` | `"Not a git repository"` |
| `parse_diff_to_pairs` 結果が `[]` かつ diff が空文字 | `"No changes"` |
| diff 文字列が `"Binary files "` を含む | `"Binary file"` |

## Test Strategy

- [ ] 初期化直後: `mode == "side_by_side"`, `scope == "head"`, `_path is None`
- [ ] `show_diff(path)` 後: `git.get_diff(cwd, path, scope="head")` が呼ばれる (FakeGitInfo)
- [ ] `scope="staged"` に reactive 変更 → `get_diff(scope="staged")` が呼ばれて再描画
- [ ] `mode="inline"` に reactive 変更 → `get_diff` は **再呼出されず** hunks キャッシュから render が呼ばれる (call count を assert)
- [ ] 非 git: FakeGitInfo が `NotAGitRepoError` を raise → `update("Not a git repository")` が呼ばれる
- [ ] 空 diff (`get_diff` が `""`) → `update("No changes")`
- [ ] バイナリ (`get_diff` が `"Binary files X and Y differ\n"`) → `update("Binary file")`

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` の Diff タブ周辺 (`show_diff`)
  - `src/aidd_fv/services/git_info.py` の例外型 (`NotAGitRepoError`, `GitCommandError`)
  - `tests/conftest.py` の `FakeGitInfo`
- 実装のヒント:
  - `_hunks_cache: list[DiffHunk] | None` と `_last_scope: DiffScope | None` を private 属性で保持
  - `watch_scope` は `_hunks_cache = None` に invalidate してから `refresh_diff()` を呼ぶ
  - `watch_mode` はキャッシュを使ったまま `refresh_diff()` (= 再 render のみ)
  - `renderer is None` なら `__init__` でデフォルト `DiffRenderer(self._build_styles())` を構築 (Task 009 で `_build_styles` 完成)
  - 暫定 placeholder: Task 009 完成までは `DiffStyles(*[Style()]*7)` で空 Style を渡す
  - `refresh_diff` のレンダ呼出は: `effective_mode == "inline"` ? `renderer.render_inline(hunks)` : `renderer.render_side_by_side(hunks, width)` (effective_mode 計算は Task 008 で導入。本タスクでは `self.mode` をそのまま使い、`width = self.size.width or 120` をフォールバックする)
- 注意事項:
  - `Static` の `update(renderable)` を使う。`render()` のオーバーライドはしない
  - `show_diff` は同期 API (Textual 側 `call_later` 不要)。ただし `refresh_diff` 内の git 起動はブロッキングなので、Diff タブ activated 時のみ呼ばれる前提を維持する (PRD NFR-P1)

## Files

- 新規: `src/aidd_fv/commands/widgets/diff_view.py`
- テスト: `tests/test_diff_view_basic.py`
