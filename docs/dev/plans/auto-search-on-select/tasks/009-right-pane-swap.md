---
id: "009"
title: "右ペイン GitInfoPanel ⇄ SearchResultPanel 差し替え"
status: done
priority: 3
dependencies: ["007", "008"]
estimated_complexity: medium
---

# Task: 右ペイン差し替え

## Goal

`SearchController.enter_search_mode` / `exit_search_mode` の中身を実装し、`#right` Vertical 内で `GitInfoPanel(#git)` と `SearchResultPanel(#search-result)` を mount(before=`#ai`) / remove で入れ替える。`AIChatPanel(#ai)` は触らない。`#right` の display 状態（toggle非表示中）を引き継ぐ。

## Interfaces

```python
# tui_search_state.py の SearchController に実装追加
def enter_search_mode(self, result: SearchResult) -> None:
    """#git があれば remove して SearchResultPanel を mount。
    既に #search-result があれば update のみ。"""                          # 🔵

def exit_search_mode(self) -> None:
    """#search-result を remove し、#git を mount。
    既に #git があれば noop。"""                                           # 🔵
```

## Test Strategy

- [ ] 初期状態（#git のみ）で `enter_search_mode(result)` 呼び出し → `#git` が消え `#search-result` が `#ai` の前に mount される
- [ ] 検索モード中に再度 `enter_search_mode(result2)` → mount/remove が起きず、既存 panel の `update(result2)` のみ呼ばれる
- [ ] `exit_search_mode()` → `#search-result` が消え `#git` が `#ai` の前に mount される
- [ ] 検索モードに入っていない状態で `exit_search_mode()` 呼び出し → noop（例外を出さない）
- [ ] `#right` が `display=False` の状態（右ペイン非表示）で `enter_search_mode` を呼んでも、子の差し替えは行われ display 状態は維持される（toggle復元時に SearchResultPanel が見える）
- [ ] `AIChatPanel(#ai)` の位置・状態・focus が差し替え前後で変わらない
- [ ] mount/remove はちらつき最小化のため `mount(before="#ai")` 後に旧 panel を remove する順序

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py` の `_safely_blur_right_pane` / 右ペイン制御
  - `src/aidd_fv/commands/tui_layout.py` の `#right` Vertical 構造
- 実装のヒント:
  - `app.query_one("#right", Vertical)` で親取得 → `mount(panel, before=app.query_one("#ai"))`
  - `query_one` は子が無いときに NoMatches を投げる。`try/except NoMatches` で防御的に
  - 順序: 1. 新panel生成 → 2. mount(before=#ai) → 3. 旧panelをremove。逆だと一瞬空白
  - GitInfoPanel の再生成時、`git: GitInfoService` と `cwd` が必要。`SearchController` 構築時に keep して渡す
- 注意事項:
  - 既存テスト `tests/test_tui_app_pane_persistence.py` / `tests/test_tui_app_toggle*.py` を壊さない
  - フォーカスが旧panel上にあった場合は `app.set_focus(None)` で退避してから remove

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_search_state.py`
- テスト: `tests/test_search_controller_pane_swap.py`（Pilot で SearchService をmockしモード遷移）
