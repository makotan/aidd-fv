---
id: "003"
title: "compute_word_diff 実装 (word-level)"
status: done
priority: 2
dependencies: ["002"]
estimated_complexity: medium
---

# Task: compute_word_diff 実装 (word-level)

## Goal

modified ペアの旧/新文字列に対して **word-level** の差分 span を返す純粋関数を実装する。新規モジュール `commands/widgets/diff_renderer.py` に `compute_word_diff` のみを追加する (`DiffRenderer` クラスは Task 004 で追加)。

## Interfaces

```python
# 🔵 PRD §FR-05 / §5.3 (粒度はユーザー確認により word-level に確定)
@dataclass(frozen=True)
class WordSpan:
    start: int                  # 🔵 文字オフセット (text 内)
    end: int                    # 🔵 排他的
    kind: Literal["equal", "added", "removed"]

WORD_DIFF_MAX_LEN: int = 500    # 🔵 PRD §8 リスク対策: 閾値超は equal 1 span のみ

def compute_word_diff(
    old: str, new: str
) -> tuple[list[WordSpan], list[WordSpan]]: ...
# 戻り値: (old_spans, new_spans)
#   old_spans: kind ∈ {"equal", "removed"}
#   new_spans: kind ∈ {"equal", "added"}
```

### word-level 分割の方針

```python
# 🔵 word トークン化: 単語と非単語 (空白・記号) を交互に分割
import re
TOKEN_RE = re.compile(r"\w+|\s+|[^\w\s]")
old_tokens = TOKEN_RE.findall(old)
new_tokens = TOKEN_RE.findall(new)

# difflib.SequenceMatcher(a=old_tokens, b=new_tokens).get_opcodes() で
# ("equal", i1, i2, j1, j2) / ("replace", ...) / ("delete", ...) / ("insert", ...)
# を得て、token を文字 offset に展開して WordSpan を作る
```

## Test Strategy

- [ ] 同一文字列入力 → `(old=[(0, len, "equal")], new=[(0, len, "equal")])`
- [ ] 全く異なる文字列 → `(old=[(0, len, "removed")], new=[(0, len, "added")])`
- [ ] 共通プレフィックス + 末尾差分 (`"foo bar"` vs `"foo baz"`) → old=[equal "foo ", removed "bar"], new=[equal "foo ", added "baz"]
- [ ] 中央のみ差分 (`"x = 1"` vs `"x = 2"`) → equal/removed/equal と equal/added/equal の 3 span
- [ ] 単語境界での差分が文字単位ではなく **語単位** で検出される (`"hello world"` vs `"hi world"` で `hello` 全体が removed、`hi` 全体が added)
- [ ] `old=""` → `(old=[], new=[(0, len, "added")])`
- [ ] `new=""` → `(old=[(0, len, "removed")], new=[])`
- [ ] 501 文字以上の `old` → `old=[(0, len, "equal")]`, `new=[(0, len, "equal")]` (短絡)
- [ ] 連続 span の同 kind は merge される (隣接 equal が分割されない)

## Implementation Notes

- 参照すべき既存コード: なし (新規)
- 実装のヒント:
  - `difflib.SequenceMatcher(a=old_tokens, b=new_tokens)` を使う (`ndiff` でも可だが SequenceMatcher の opcode の方が span 構築しやすい)
  - opcode ループ:
    - `"equal"`: old_spans に equal、new_spans にも equal
    - `"replace"`: old_spans に removed、new_spans に added
    - `"delete"`: old_spans に removed のみ
    - `"insert"`: new_spans に added のみ
  - token 列の各 token の文字長を累積して文字 offset を計算
  - 最後に隣接同 kind を merge (loop 後)
- 注意事項:
  - 戻り値の WordSpan は `start < end` を満たす (空 span は出さない)
  - 連続 equal token を 1 つの WordSpan に圧縮する
  - 500 文字超の判定は `len(old) > WORD_DIFF_MAX_LEN or len(new) > WORD_DIFF_MAX_LEN` で OR

## Files

- 新規: `src/aidd_fv/commands/widgets/diff_renderer.py` (本タスクで `compute_word_diff` と `WordSpan` のみ追加)
- テスト: `tests/test_compute_word_diff.py`
