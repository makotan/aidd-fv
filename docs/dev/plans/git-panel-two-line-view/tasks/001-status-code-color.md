---
id: "001"
title: "services/git_info.py に STATUS_CODE_COLOR 定数を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: services/git_info.py に STATUS_CODE_COLOR 定数を追加

## Goal

ステータス記号の色 + bold フラグを宣言的に保持する `STATUS_CODE_COLOR` 定数を `services/git_info.py` に
追加する。後続タスクの `format_changed_file_label()` がこの dict を参照する。

## Interfaces

```python
# 🔵 PRD §5.2 — ステータス記号の色 + bold フラグ。
# tui_app.tcss:78-83 の `directory-tree--git-*` と同じ HEX を採用する。
STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]] = {
    "modified":  ("#F9E2AF", False),
    "staged":    ("#89B4FA", False),
    "deleted":   ("#F38BA8", False),
    "renamed":   ("#CBA6F7", False),
    "untracked": ("#A6E3A1", False),
    "conflict":  ("#EBA0AC", True),
}
```

> 信号機: 🔵（PRD §5.2.1 で値まで明記済・既存 `STATUS_DISPLAY_SYMBOL` の隣接 dict として完全に
> 既存スタイル準拠）

## Test Strategy

- [ ] `STATUS_CODE_COLOR` のキー集合が `STATUS_DISPLAY_SYMBOL` のキー集合と完全一致する
      （`set(STATUS_CODE_COLOR) == set(STATUS_DISPLAY_SYMBOL)`）
- [ ] 全値が `(str, bool)` の 2-tuple であり、color が `#` で始まる 7 文字 HEX 文字列である
- [ ] `STATUS_CODE_COLOR["conflict"][1] is True`（conflict のみ bold）
- [ ] `STATUS_CODE_COLOR["modified"]  == ("#F9E2AF", False)`
- [ ] `STATUS_CODE_COLOR["staged"]    == ("#89B4FA", False)`
- [ ] `STATUS_CODE_COLOR["deleted"]   == ("#F38BA8", False)`
- [ ] `STATUS_CODE_COLOR["renamed"]   == ("#CBA6F7", False)`
- [ ] `STATUS_CODE_COLOR["untracked"] == ("#A6E3A1", False)`
- [ ] `STATUS_CODE_COLOR["conflict"]  == ("#EBA0AC", True)`

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py:13-20`（`StatusCode` Literal 定義）
  - `src/aidd_fv/services/git_info.py:85-92`（`STATUS_DISPLAY_SYMBOL` — 配置位置の参考）
  - `src/aidd_fv/commands/tui_app.tcss:78-83`（HEX 値の真実源 `directory-tree--git-*`）
- 実装のヒント:
  - `STATUS_DISPLAY_SYMBOL` の直下に同じスタイル（コメント `# 🔵 PRD §5.2 — ...` 付き）で追加。
  - HEX は **小文字ではなく PRD と tcss に合わせて大文字** で記述する（grep 性向上）。
- 注意事項:
  - `tui_app.tcss` の値と齟齬が出ると意味がなくなるため、コミットメッセージ or コメントで
    「tcss `directory-tree--git-*` と同じ HEX」を明記する。
  - `dir-dirty`（`#F9E2AF`、tcss 84 行）はファイルレベルでは出さないため本 dict には含めない。

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py`
- テスト: `tests/test_git_info_extra.py`（既存ファイルに追記。新規セクション
  `# STATUS_CODE_COLOR` を末尾に追加）
