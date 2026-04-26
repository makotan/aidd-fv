---
id: "011"
title: "E2E + 既存テスト regression 確認"
status: done
priority: 3
dependencies: ["001", "002", "003", "004", "005", "006", "007", "008", "009", "010"]
estimated_complexity: medium
---

# Task: E2E + 既存テスト regression 確認

## Goal

実 git fixture を使った E2E で Diff タブが side-by-side / inline / scope 切替 / 狭幅 fallback の全シナリオで動作することを確認する。既存 E2E テスト (vscode-like-file-view 系) への regression 影響もチェックする。

## Interfaces

(テストコードのみ。新規 production コードなし)

```python
# tests/test_diff_view_e2e.py (新規)

@pytest.mark.asyncio
async def test_diff_tab_shows_side_by_side_on_wide_terminal(
    tmp_git_repo: Path,
) -> None: ...

@pytest.mark.asyncio
async def test_diff_tab_scope_switching(
    tmp_git_repo: Path,
) -> None: ...

@pytest.mark.asyncio
async def test_diff_tab_mode_toggle(
    tmp_git_repo: Path,
) -> None: ...

@pytest.mark.asyncio
async def test_diff_tab_narrow_terminal_forces_inline(
    tmp_git_repo: Path,
) -> None: ...
```

## Test Strategy

- [ ] `tmp_git_repo` で hello.py を編集し、Diff タブ切替 → side-by-side で `print('world')` 等の変更行が表示される
- [ ] `1` キーで scope=unstaged: get_diff 引数が `unstaged` に変わり、unstaged のみの変更が表示される
- [ ] `2` キーで scope=staged: staged 変更のみが表示される (none なら "No changes")
- [ ] `3` キーで scope=head: staged + unstaged 合算
- [ ] `s` キーで mode=inline 切替: ヘッダが `[Inline]` に、レンダ結果が単一カラム
- [ ] `i` キーで mode=inline 強制
- [ ] terminal 80col 想定で起動: `mode=side_by_side` のままヘッダが `[Side-by-side*]` (forced) かつ inline render
- [ ] 既存 `tests/test_file_view_pane.py` 全 PASS
- [ ] 既存 `tests/test_vscode_like_file_view_e2e.py` (もしあれば) 全 PASS
- [ ] `uv run ruff check .` PASS
- [ ] `uv run ruff format --check .` PASS
- [ ] `uv run pytest --cov` で本 Plan 追加分のカバレッジが 80% 以上

## Implementation Notes

- 参照すべき既存コード:
  - 既存の `tests/test_vscode_like_file_view_e2e.py` (もしあれば) と `tests/conftest.py::tmp_git_repo`
  - `tests/conftest.py::FakeGitInfo` ではなく **実 git** を使うことで scope 別出力の正当性を担保
- 実装のヒント:
  - terminal size 変更は Pilot の API 制約があるため、`DiffView.NARROW_THRESHOLD = 100` を一時的に `200` に monkeypatch する形で「狭幅扱い」を再現する代替手法でも可
  - 各テストは `App.run_test()` の `size=(120, 40)` 等で実起動
  - 各キー操作は `await pilot.click("#diff-view")` で focus → `await pilot.press("s")` 等
  - render 結果の検証は `DiffView.renderable` を取り出して `Console(record=True).print(renderable)` で文字列キャプチャ
- 注意事項:
  - 1000 行 diff の perf 測定 (PRD NFR-P2) は本タスク範囲外 (測定が必要なら別 Plan)
  - 全テスト PASS 後に `git status` で未追跡ファイルが残っていないことを確認

## Files

- 新規: `tests/test_diff_view_e2e.py`
- 変更なし (既存テストが通ればそのまま)
