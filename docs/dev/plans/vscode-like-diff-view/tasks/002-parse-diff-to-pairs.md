---
id: "002"
title: "parse_diff_to_pairs パーサ実装"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: parse_diff_to_pairs パーサ実装

## Goal

unified diff text を `list[DiffHunk]` に変換する純粋関数を新規モジュール `services/diff_parser.py` に実装する。連続 `-` / `+` ブロックを greedy zip で modified ペア化し、余りは pure removed / added として残す。

## Interfaces

```python
# 🔵 PRD §5.2 / §5.3
LineKind = Literal[
    "context", "added", "removed", "modified_old", "modified_new"
]

@dataclass(frozen=True)
class DiffLine:
    kind: LineKind
    text: str                   # 🔵 leading +/- /スペース を除いた中身
    old_lineno: int | None      # 🔵 context/removed/modified_old のみ非 None
    new_lineno: int | None      # 🔵 context/added/modified_new のみ非 None

@dataclass(frozen=True)
class DiffPair:
    """side-by-side で同一行に並ぶ左右ペア。inline では順序通り展開する。"""
    left: DiffLine | None       # 🔵 旧側 (None → 純追加)
    right: DiffLine | None      # 🔵 新側 (None → 純削除)

@dataclass(frozen=True)
class DiffHunk:
    header: str                 # 🔵 "@@ -a,b +c,d @@" 行 (全文)
    old_start: int
    new_start: int
    pairs: list[DiffPair]

# 🔵 純粋関数 (副作用なし、I/O なし)
def parse_diff_to_pairs(diff_text: str) -> list[DiffHunk]: ...
```

### Modified ペア化アルゴリズム (PRD §5.2)

```
hunk 内の連続 "-" ブロック (M 行) と直後の連続 "+" ブロック (N 行) を取得:
  K = min(M, N)
  最初の K ペアを (modified_old, modified_new) として zip
  残った |M-N| 行は pure removed / added として並べる
context 行 (" ") は left=right=context の DiffPair
```

## Test Strategy

- [ ] 空文字列入力 → `[]` を返す
- [ ] バイナリヘッダ `"Binary files X and Y differ"` のみの入力 → `[]` を返す
- [ ] 単純追加: `+` のみの hunk → 各 pair が `(None, added)` で `new_lineno` が `new_start` から連番
- [ ] 単純削除: `-` のみの hunk → 各 pair が `(removed, None)` で `old_lineno` が `old_start` から連番
- [ ] 同数 `-` / `+` (e.g., 2 行ずつ) → 全て `(modified_old, modified_new)` で zip される
- [ ] 不均等 `-` 3 / `+` 1 → 最初の 1 ペアが modified、残る 2 つが pure removed
- [ ] 不均等 `-` 1 / `+` 3 → 最初の 1 ペアが modified、残る 2 つが pure added
- [ ] 複数 hunk + context 混在 → `DiffHunk` 2 件、各 `pairs` に `(context, context)` が含まれる
- [ ] `\ No newline at end of file` 行は無視される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py` の `_parse_diff_hunks` (既存。changed_lines 用なので構造が異なるが hunk header の正規表現は同じ)
- 実装のヒント:
  - hunk header 正規表現: `r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@"` (count 省略時は 1)
  - 入力を行単位で `splitlines(keepends=False)` してステートマシンで処理
    - state = `BEFORE_HUNK` / `IN_HUNK`
    - `IN_HUNK` で `-` 連続を一時 buffer (`removed_buf`)、`+` 連続も buffer (`added_buf`)、`-` か context が来たら buffer を flush
  - flush 時に modified zip ロジック適用
  - `\ No newline...` は `if line.startswith("\\ No newline"): continue`
- 注意事項:
  - rename / new file / deleted file ヘッダ (`diff --git a/.. b/..`, `new file mode`, `--- /dev/null`) は **無視して通過** すれば OK (`@@` から始まる hunk ヘッダだけ拾う)
  - `parse_diff_to_pairs` は **副作用なし、git 起動なし**。unit test で完結させる。

## Files

- 新規: `src/aidd_fv/services/diff_parser.py`
- テスト: `tests/test_diff_parser.py`
