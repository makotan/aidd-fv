---
id: "007"
title: "tui_layout.py に水平 Splitter と折りたたみボタンを追加"
status: done
priority: 2
dependencies: ["001", "005"]
estimated_complexity: medium
---

# Task: tui_layout.py に水平 Splitter と折りたたみボタンを追加

## Goal

`build_main_layout` の `#right` Vertical 内、`#git` と `#ai` の間に Y 軸 Splitter `#splitter-vertical-right` を配置し、その内部に `Button("▼", id="collapse-git")` と `Button("▲", id="collapse-ai")` を配置する。

## Interfaces

```python
def build_main_layout(
    *,
    root_path: Path,
    show_hidden: bool,
    fio: FileIOService,
    git: GitInfoService,
    agent: AIAgent | None,
    max_tree_w_fn: Callable[[], int],
    max_right_w_fn: Callable[[], int],
    max_git_h_fn: Callable[[], int],   # 🔵 NEW: #git 高さ上限関数 (terminal_h - MIN_AI_HEIGHT - 1)
) -> ComposeResult:
    """🔵 既存に水平 Splitter 追加。"""
    yield AppHeader()
    with Horizontal():
        # ... 既存の tree / splitter-left / view / splitter-right ...
        with Vertical(id="right"):
            yield GitInfoPanel(git=git, cwd=root_path, id="git")
            with Splitter(
                target_id="git",
                min_width=MIN_GIT_HEIGHT,
                max_width_fn=max_git_h_fn,
                axis="y",
                sign=+1,
                id="splitter-vertical-right",
            ):
                yield Button("▼", id="collapse-git")
                yield Button("▲", id="collapse-ai")
            yield AIChatPanel(agent=agent, id="ai")
    yield Footer()
```

> 信号機: 🔵 (PRD §5.1)。`Splitter` を `with` コンテキストとして使えるかは要確認 → 不可なら子 Button を `compose` 内で yield する派生 Splitter を作るか、別途 Container でラップして子を配置

## Test Strategy

- [ ] アプリ起動時に `#splitter-vertical-right` が `#right` 内、`#git` と `#ai` の間に存在する
- [ ] `#splitter-vertical-right` 内に `#collapse-git` (▼) Button と `#collapse-ai` (▲) Button が両方存在する
- [ ] `#git` のドラッグ target_id が "git" に設定されている
- [ ] `#ai` は `1fr` のまま残余を吸収 (高さは Splitter と #git から自動算出)
- [ ] 既存 X 軸 Splitter (`#splitter-left` / `#splitter-right`) の挙動に回帰がない

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_layout.py:28-60` (現 `build_main_layout`)
  - `src/aidd_fv/commands/widgets/splitter.py` (Static 派生; `compose` を持たない)
- 実装のヒント:
  - **Static は子要素を持たない** ため、Splitter を Container 派生に拡張するか、Splitter を本体としつつ `Horizontal(id="splitter-vertical-right-bar")` でボタンを別に並べる構造を検討
  - 推奨: Splitter は現行の Static 派生を維持し、`Horizontal(id="splitter-vertical-right-bar")` 内に [Button(▼), Splitter(axis=y, id="splitter-vertical-right"), Button(▲)] を配置するか、または Splitter を `Container` 派生にリファクタしつつ子 Button を yield する compose を追加する
  - `max_git_h_fn = lambda: self.size.height - MIN_AI_HEIGHT - 1` を `tui_app.py` で構築して渡す
  - `MIN_GIT_HEIGHT` import を `services/config.py` から追加
- 注意事項: ボタンクリック時の Splitter ドラッグ判定抑止は Task 010 で実装する。本タスクではレイアウトのみ。

## Files

- 変更: `src/aidd_fv/commands/tui_layout.py`
- 変更: `src/aidd_fv/commands/tui_app.py` (`max_git_h_fn` 引数の追加)
- (場合により) 変更: `src/aidd_fv/commands/widgets/splitter.py` (Container 化)
- テスト: 統合テストで間接検証 (013-pane-collapse-e2e-test)
