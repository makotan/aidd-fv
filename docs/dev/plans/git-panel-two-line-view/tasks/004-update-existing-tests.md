---
id: "004"
title: "既存テストのラベル assert を新フォーマットに更新"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: 既存テストのラベル assert を新フォーマットに更新

## Goal

003 で OptionList のラベル形式が変わったことに伴い、ラベル文字列を直接 assert している既存テストを
新フォーマットに合わせて更新する。`option.id` ベースの選択経路を assert している e2e テストは
不変であることを確認する。

## Interfaces

更新対象は以下の 1 ファイルのみ。

```python
# tests/test_git_info_panel_options.py:163-165
# Before:
assert "M   a.txt" in labels
assert "??  sub/b.py" in labels
assert "A   c.md" in labels

# After (a.txt, c.md はルート直下 → 1 行 / sub/b.py は 2 行):
assert "M  a.txt" in labels                 # ルート直下、1 行
assert "??  c.md" not in labels             # 念のため誤マッチ排除（オプション）
assert "A  c.md" in labels                  # ルート直下、1 行
assert "??  b.py\n   sub" in labels         # 2 行、parent="sub"
```

> 信号機:
> - 🔵 ラベル形式の更新: PRD §3.1 受け入れ基準
> - 🟡 `not in` の追加: 偶発的に旧形式が含まれていないことを保証する補助 assert（任意）

## Test Strategy

このタスク自体は「既存テストの期待値更新」が主体。新規テストケースは追加しない。
完了条件は以下を全て満たすこと。

- [ ] `uv run pytest tests/test_git_info_panel_options.py -q` が全て pass
- [ ] `uv run pytest tests/test_git_info_panel.py -q` が全て pass
      （`test_panel_with_real_git_repo_dirty_status` の `"file.txt" in label` /
      `"M" in label` substr 検査は新形式でも通ることを実行で確認）
- [ ] `uv run pytest tests/test_tui_app_git_panel.py -q` が全て pass
      （`_option_id_index` は `opt.id` ベースで形式に依存しないため修正不要の想定）
- [ ] `uv run pytest -q` 全件 pass

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_git_info_panel_options.py:133-166` (`test_changed_files_render_in_option_list`)
    — 主な更新対象
  - `tests/test_git_info_panel_options.py:206-208` (`test_refresh_clears_and_repopulates`)
    — `["??  c.txt"]` を `["??  c.txt"]`（c.txt はルート直下なので 1 行のまま）。
    実値は `f"{symbol} {basename}"` = `"??  c.txt"`（symbol "??" + " " + "c.txt"）→ 既存値そのまま
    通る可能性あり。**実行して確認** し、必要なら更新。
  - `tests/test_git_info_panel.py:392-394` — `"file.txt" in label` substr 検査は
    `"M  file.txt"` を含むので通る想定。実行で確認。
  - `tests/test_tui_app_git_panel.py:79-84` (`_option_id_index`) — `opt.id` のみ参照、変更不要
- 実装のヒント:
  - **ラベルの厳密値はテスト実行で得る** のが速い:
    1. 003 完了状態で `uv run pytest tests/test_git_info_panel_options.py::test_changed_files_render_in_option_list -q` を実行
    2. 失敗メッセージから現実の labels リストを把握
    3. それを `assert ... in labels` の右辺に反映
  - symbol は `"M "`（M + 半角スペース）の 2 文字幅 / `"??"` の 2 文字 / `"A "` の 2 文字。
    1 行目は `"{symbol} {basename}"` で symbol と basename の間にスペース 1 個（`format_changed_file_label`
    の `" "` 区切り）。よって `"M  a.txt"`（M + 半角 + 半角 + a.txt）= 文字列 `"M  a.txt"`。
    `"??  b.py"` も同様に `??` + 半角 + 半角 + `b.py`。**旧形式 `"M   a.txt"`（半角 3 個）から 1 つ減る**
    点に注意。
- 注意事項:
  - `\n` を含む文字列リテラルを assert するときは `"??  b.py\n   sub"` のように 1 文字列で書く。
    f-string や `"""..."""` を使うと余計な改行が入りやすい。
  - 既存の `test_long_path_renders_without_error` は `option_count == 1` のみ assert なので
    形式変更の影響を受けない。
  - `test_file_chosen_message_on_enter` / `test_file_chosen_message_on_click` は `received == [abs_path]`
    のみ assert なので不変。

## Files

- 新規: なし
- 変更:
  - `tests/test_git_info_panel_options.py`（labels assert の値更新）
  - 必要に応じて `tests/test_git_info_panel.py` / `tests/test_tui_app_git_panel.py`
    （実行結果次第で微調整）
- テスト: 上記
