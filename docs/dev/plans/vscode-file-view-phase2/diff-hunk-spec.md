# `_parse_diff_hunks` VSCode 整合仕様

`src/aidd_fv/services/git_info.py:_parse_diff_hunks` / `_apply_hunk` の動作を
VSCode の dirty diff (quick diff) decoration 実装と比較し、整合性を取った結果
の仕様メモ。Task `004-parse-diff-hunks-vscode-alignment` の成果物。

## 1. VSCode 側の参照実装

- `src/vs/workbench/contrib/scm/common/quickDiff.ts:getChangeType`
- `src/vs/workbench/contrib/scm/browser/quickDiffDecorator.ts`
- `src/vs/editor/common/diff/legacyLinesDiffComputer.ts` (`IChange` の生成)

`getChangeType` 抜粋:

```ts
export function getChangeType(change: IChange): ChangeType {
    if (change.originalEndLineNumber === 0) {
        return ChangeType.Add;
    } else if (change.modifiedEndLineNumber === 0) {
        return ChangeType.Delete;
    } else {
        return ChangeType.Modify;
    }
}
```

`IChange` は以下の構造で、原本側 / 修正側それぞれの開始・終了行番号を持つ。
原本行が 0 行 (純追加) のときは `originalEndLineNumber === 0`、修正行が 0 行
(純削除) のときは `modifiedEndLineNumber === 0` でマークされる。

decoration 適用 (`quickDiffDecorator.ts`) は次の通り:

- `Add`    → `modifiedStartLineNumber..modifiedEndLineNumber` 全行に
  added decoration を塗る
- `Modify` → `modifiedStartLineNumber..modifiedEndLineNumber` 全行に
  modified decoration を塗る
- `Delete` → `modifiedStartLineNumber` 1 行の末尾に三角マーカー (deleted)

つまり VSCode は **不均等 hunk でも修正側の全行を一律 Modify として塗る**。
追加分だけを別色にしたり、削除分を modified の外に塗ったりはしない。

## 2. aidd-fv の `git diff --unified=0` hunk header との対応

`@@ -a,b +c,d @@` を以下のように解釈すると VSCode と等価:

| 条件 | VSCode 分類 | new-side 行に対する塗り |
| --- | --- | --- |
| `b == 0 and d > 0` | `Add` | `c..c+d-1` を `added` |
| `b > 0 and d == 0` | `Delete` | `max(c, 1)` を `deleted` (1 行) |
| `b > 0 and d > 0`  | `Modify` | `c..c+d-1` を `modified` (b/d 比に依らず) |

衝突時の優先度は `_CHANGE_PRIORITY = {modified: 3, added: 2, deleted: 1}`。
VSCode 側にもオーバーレイ時の優先度は明示されていないが、Modify が gutter
全幅、Add は線、Delete は三角マーカーで重ねるため、視覚的優先度は
modified > added > deleted となり aidd-fv の優先度と一致する。

## 3. 7 ケース比較表

c は new-side の hunk 開始行。`-` 区切りで old/new を表記。

| # | パターン | hunk header | aidd-fv 旧実装 | aidd-fv 新実装 | VSCode 期待値 | 一致 |
| - | --- | --- | --- | --- | --- | --- |
| 1 | 同数 (b=d=2) | `@@ -10,2 +10,2 @@` | {10,11: modified} | {10,11: modified} | {10,11: modified} | OK |
| 2 | 純追加 (b=0, d=2) | `@@ -10,0 +11,2 @@` | {11,12: added} | {11,12: added} | {11,12: added} | OK |
| 3 | 純削除 (b=2, d=0) | `@@ -10,2 +9,0 @@` | {9: deleted} | {9: deleted} | {9: deleted} (三角) | OK |
| 4 | 1→3 (b=1, d=3) | `@@ -10,1 +10,3 @@` | {10: modified, 11,12: added} | {10,11,12: modified} | {10,11,12: modified} | **修正で OK** |
| 5 | 3→1 (b=3, d=1) | `@@ -10,3 +10,1 @@` | {10: modified} | {10: modified} | {10: modified} | OK |
| 6 | 2→3 (b=2, d=3) | `@@ -10,2 +10,3 @@` | {10,11: modified, 12: added} | {10,11,12: modified} | {10,11,12: modified} | **修正で OK** |
| 7 | 先頭削除 (b=2, d=0, c=0) | `@@ -1,2 +0,0 @@` | {1: deleted} | {1: deleted} | (三角を 1 行目の上に) | OK (max(c,1) で 1 行目に集約) |

旧実装ではケース 4 / 6 のような不均等 hunk で「先頭 min(b,d) 行を modified、
余り d 側を added」と分割していた。これは VSCode の挙動と差異があり、修正側
全行を modified として塗る方が正しい。

## 4. 実装方針の判断

- **差異あり** だったため `_apply_hunk` のロジックを VSCode に合わせて更新。
- `b > 0 and d > 0` のケースで b/d 比に関わらず全 d 行を `modified` とする。
- 旧実装にあった「不均等 hunk の余り部分を added/deleted にする」分岐は削除。
- `_parse_diff_hunks` の docstring に「VSCode 同等仕様」と参照元 (`quickDiff.ts:
  getChangeType`) を明記。

## 5. テスト追跡

`tests/test_git_info_diff_hunks.py` に 7 ケース全網羅:

- ケース 1: `test_equal_count_modified`
- ケース 2: `test_pure_addition_two_lines`
- ケース 3: `test_pure_deletion_marks_only_one_line`
- ケース 4: `test_one_to_three_all_modified` (新規追加)
- ケース 5: `test_three_to_one_all_modified` (旧
  `test_b_greater_than_d_deleted_outside_modified_range` を改名)
- ケース 6: `test_b_smaller_than_d_all_modified` (旧
  `test_b_smaller_than_d_modified_then_added` を仕様更新)
- ケース 7: `test_pure_deletion_clamps_c_to_one`

加えて以下の補助ケースを継続:

- `test_empty_string_returns_empty_dict`
- `test_omitted_count_treated_as_one`
- `test_multiple_hunks_independent`
- `test_invalid_hunk_header_lines_are_ignored`
- `test_priority_modified_overwrites_added`
- `test_priority_added_overwrites_deleted`
- `test_context_lines_are_ignored`
- `test_b_greater_than_d_all_modified` (b=3, d=2 のサブケース)

合計 15 ケースが pass。

## 6. 既知の意図的な乖離

- VSCode は Delete 時に「直前行の末尾に三角」を別 decoration として描画する
  が、aidd-fv の戻り値型 `dict[int, ChangeKind]` は 1 行に 1 種類しか持てない
  ため、deleted は `max(c, 1)` 1 行に集約する。表現上のロスがあるが、行ごと
  classification としては VSCode と矛盾しない。
- `b > 0 and d > 0` で b > d の場合 (例: b=3, d=1) 、VSCode は modified d 行
  に加えて削除分の三角マーカーを別途塗るが、aidd-fv は modified d 行のみ。
  上記同様、行ごと classification の範囲では一致。
