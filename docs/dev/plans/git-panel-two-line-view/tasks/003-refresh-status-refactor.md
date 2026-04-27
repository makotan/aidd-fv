---
id: "003"
title: "GitInfoPanel.refresh_status() のループを format_changed_file_label に置換"
status: done
priority: 2
dependencies: ["002"]
estimated_complexity: low
---

# Task: GitInfoPanel.refresh_status() のループを format_changed_file_label に置換

## Goal

`GitInfoPanel.refresh_status()` 内の OptionList 詰め直しループを `format_changed_file_label(cf)`
呼び出しに差し替える。外部 API（メソッドシグネチャ、`FileChosen` Message、`option.id == str(abs_path)`
規約）は不変。

## Interfaces

```python
# Before (src/aidd_fv/commands/widgets/git_info_panel.py:181-186):
option_list.clear_options()
files = list_changed_files(self._cwd, self._cwd)
for cf in files:
    label = f"{cf.symbol}  {cf.rel_path}"
    prompt = Text(label, no_wrap=True, overflow="ellipsis")
    option_list.add_option(Option(prompt, id=str(cf.abs_path)))
option_list.display = True

# After:
option_list.clear_options()
files = list_changed_files(self._cwd, self._cwd)
for cf in files:
    prompt = format_changed_file_label(cf)
    option_list.add_option(Option(prompt, id=str(cf.abs_path)))
option_list.display = True
```

> 信号機: 🔵 PRD §5.3 のリファクタ仕様に完全準拠。`option.id` 規約・Message 経路は不変。

## Test Strategy

本タスクは挙動を保ちつつ表現のみ変えるため、テスト追加よりも **既存テストの不破壊** を確認する
ことが主目的。新規テストは最小限。

- [ ] **2 行ラベルが OptionList に渡る**: `_patch_list_changed_files` で深い階層の `ChangedFile`
      を 1 件渡し、`refresh_status()` 後に `option_list.get_option_at_index(0).prompt` が
      `Text` インスタンスで、`.plain` が `"M  basename\n   parent"` 形式になっていること
- [ ] **option.id が abs_path の str 表現と一致**: 上記テストで `opt.id == str(cf.abs_path)` を確認
- [ ] **OptionList.display=True**: 1 件以上で表示が True
- [ ] **0 件 → display=True、option_count=0**: `_patch_list_changed_files(..., [])` で
      OptionList が空かつ display=True（既存の `test_panel_shows_branch_and_empty_status_clean_repo`
      に相当する経路を再確認）
- [ ] **非 git 経路は不変**: `is_repo=False` で `display=False` が維持される
      （既存 `test_panel_shows_not_a_git_repo_for_non_git` が pass し続ける）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py:159-187`（差し替え対象 `refresh_status()`）
  - `src/aidd_fv/commands/widgets/git_info_panel.py:36-120`（`_HScrollOptionList` — 複数行 Option
    を `get_height` 経由で line_cache に積むため、Option 本体は無加工で `add_option` に渡せばよい）
- 実装のヒント:
  - 既存 `from rich.text import Text` import は他の用途（ヘッダ Static の Text 構築）でも使うため
    残す。
  - 削除する変数: `label`（local string）。
  - `option.id = str(cf.abs_path)` 規約は厳守（既存 `_option_id_index` テストヘルパが依存）。
- 注意事項:
  - `_HScrollOptionList._get_visual(option).get_height(...)` が複数行 `Text` で正しい高さを返す
    ことを前提にしている（PRD §8.1 R-01）。実機確認は **005** で行う。本タスクでは Pilot テスト内で
    `option_list.virtual_size.height` が件数 × 2（深い階層）程度になることを **緩いアサーション**
    として 1 本入れるに留めるか、005 の目視確認に委ねる（テスト追加は不要 — 過度な内部依存 assertion
    は壊れやすいため）。

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/git_info_panel.py`（`refresh_status()` のループのみ）
- テスト: `tests/test_git_info_panel_options.py`（004 と統合される。本タスクでは既存テストが
  通ることを `uv run pytest tests/test_git_info_panel_options.py` で確認する）
