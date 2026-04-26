---
id: "005"
title: "git_info._parse_diff_hunks 純粋関数の実装"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: git_info._parse_diff_hunks 純粋関数の実装

## Goal

`services/git_info.py` に `ChangeKind` 型と `_parse_diff_hunks` 純粋関数を追加する。
`git diff --unified=0` の出力テキストを解析し、new-side 行番号 (1-based) →
`"added" | "modified" | "deleted"` の辞書を返す。subprocess 起動を伴わないため単体
テストで網羅的に検証可能。

## Interfaces

```python
# services/git_info.py に追加
from typing import Literal

ChangeKind = Literal["added", "modified", "deleted"]            # 🔵 PRD §5.2

# 衝突時の優先度 (modified > added > deleted)
_CHANGE_PRIORITY: dict[ChangeKind, int] = {                     # 🟡 PRD では暗黙
    "deleted":  1,
    "added":    2,
    "modified": 3,
}


def _parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]: # 🔵 PRD §5.3
    """`git diff --unified=0` 出力をパースし、new-side 行番号 → ChangeKind を返す。

    パース仕様:
      - 各 hunk header `@@ -a,b +c,d @@` をマッチ。`,b` `,d` 省略時は b=d=1。
      - `+` 行と `-` 行をカウント:
          * 同数 (b == d) かつ両者あり → 全 d 行を modified
          * b == 0, d > 0           → c 〜 c+d-1 を added
          * b > 0, d == 0           → max(c, 1) を deleted (削除の直前 new-side 行)
                                      ※ d == 0 のとき c は「削除の直前行」を示す
                                         (git diff の規約)
          * b > 0 かつ d > 0        → 先頭 min(b,d) 行を modified、
                                      余り d 行を added、余り b 行を deleted で
                                      c+min(b,d)-1 行に付与
      - 衝突時 `_CHANGE_PRIORITY` に従い上書き
      - 入力空文字列 → 空辞書
      - hunk header に一致する行が一つも無い → 空辞書
    """
```

> 信号機:
> - 🔵 シグネチャ・基本仕様: PRD §5.3
> - 🟡 衝突時の優先度: PRD では「VSCode と同等」とのみ記述。実装上必要なため暫定定義

## Test Strategy

- [ ] 空文字列 → `{}` を返す
- [ ] hunk header 1 つの純追加 `@@ -10,0 +11,2 @@\n+a\n+b` → `{11:"added", 12:"added"}`
- [ ] hunk header 1 つの純削除 `@@ -10,2 +9,0 @@\n-a\n-b` → `{9:"deleted"}`
- [ ] hunk header 1 つの修正 (同数) `@@ -10,2 +10,2 @@\n-a\n-b\n+A\n+B`
      → `{10:"modified", 11:"modified"}`
- [ ] hunk header に `,d` 省略 `@@ -5 +5 @@\n-x\n+X` → `{5:"modified"}`
- [ ] 複数 hunk が独立して合算される
      `@@ -1,0 +2,1 @@\n+x\n@@ -10,1 +11,1 @@\n-y\n+Y` → `{2:"added", 11:"modified"}`
- [ ] 修正と純追加が混じる hunk (b=2, d=3) → 先頭 2 行 modified + 1 行 added
- [ ] 不正な hunk header (regex 不一致) を含む行は無視され他の hunk は処理される
- [ ] new-side range が衝突した場合、modified が added/deleted を上書きする
      (e.g. 既存 added → modified で上書き)
- [ ] hunk 内の context line (空白で始まる行) は無視される (unified=0 では出ないが防御)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py` (StatusCode の Literal 定義パターンを踏襲)
  - `_parse_porcelain_z` (`git_info.py:184-212`) の純粋関数スタイルを踏襲
- 実装のヒント:
  - hunk header regex: `r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@"`
  - 走査は単純な `for line in diff_text.splitlines():` で十分 (大ファイルでも 100ms 以内)
  - 「衝突時に優先度で上書き」は `_merge_status` (既存) と同じパターンで `_merge_change`
    ヘルパとして分離するとテストしやすい
  - 削除のみ hunk の `+c,0` で c=0 が来るケース (ファイル先頭直前) は max(c, 1) で 1 行目に
    deleted を付与する (VSCode 同等)
- 注意事項:
  - 改行は `\n` 前提だが `splitlines()` は CRLF も吸収するので問題ない
  - パース失敗時は **例外を投げない**。Best-effort で空辞書 or 部分結果を返す

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py` (`ChangeKind`, `_CHANGE_PRIORITY`,
  `_parse_diff_hunks` の追加)
- テスト: `tests/test_git_info_diff_hunks.py` (新規)
