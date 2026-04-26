---
id: "004"
title: "_parse_diff_hunks の VSCode 整合調査と仕様明文化"
status: done
priority: 2
dependencies: []
estimated_complexity: medium
---

# Task: `_parse_diff_hunks` の VSCode 整合調査と仕様明文化

## Goal

`git_info._parse_diff_hunks` の不均等 hunk (b!=d, 両方 >0) の解釈が VSCode の
git diff gutter と一致するかを WebFetch で調査し、必要があれば実装/テストを
更新、差異が無ければ仕様を docstring と
`docs/dev/plans/vscode-file-view-phase2/diff-hunk-spec.md` に明文化する。

## Interfaces

```python
# src/aidd_fv/services/git_info.py
def _apply_hunk(acc: dict[int, ChangeKind], b: int, c: int, d: int) -> None:
    # 🔵 既存実装. 差異が見つかった場合のみロジックを更新する.
    # 🔵 差異が無い場合は docstring に「VSCode 同等仕様」と明記.
    ...

def _parse_diff_hunks(diff_text: str) -> dict[int, ChangeKind]:
    """🔵 PRD §5.4 / VSCode 同等仕様で git diff --unified=0 をパース.
    (本タスクで仕様コメントを更新)
    """
```

```markdown
<!-- docs/dev/plans/vscode-file-view-phase2/diff-hunk-spec.md (新規) -->
# diff hunk → ChangeKind マッピング仕様 (VSCode 整合)

| # | hunk | 説明 | aidd-fv | VSCode | 一致 |
|---|------|------|---------|--------|------|
| 1 | @@ -10,2 +10,2 @@ | 同数 | ... | ... | ✓/✗ |
| 2 | @@ -10,0 +11,2 @@ | 純追加 | ... | ... | ✓/✗ |
| 3 | @@ -10,2 +9,0 @@  | 純削除 | ... | ... | ✓/✗ |
| 4 | @@ -10,1 +10,3 @@ | 1→3   | ... | ... | ✓/✗ |
| 5 | @@ -10,3 +10,1 @@ | 3→1   | ... | ... | ✓/✗ |
| 6 | @@ -10,2 +10,3 @@ | 2→3   | ... | ... | ✓/✗ |
| 7 | @@ -1   +0,0 @@   | 先頭削除 | ... | ... | ✓/✗ |
```

> 信号機:
> - 🔵 比較表のフォーマットと 7 ケースは PRD §5.4 と現実装からの抽出
> - 🟡 VSCode 側の挙動は WebFetch 調査結果次第 (実装更新が必要かは調査後判断)

## Test Strategy

- [ ] WebFetch で VSCode の git diff gutter 実装を調査し、各パターンの
      期待値 (added/modified/deleted の付与位置) を表にまとめる.
      参照候補:
      - `https://github.com/microsoft/vscode/blob/main/src/vs/workbench/contrib/scm/browser/dirtydiffDecorator.ts`
      - `https://github.com/microsoft/vscode/blob/main/src/vs/editor/common/diff/legacyLinesDiffComputer.ts`
- [ ] 7 パターン全てについて `_parse_diff_hunks(<hunk_text>)` の戻り値と
      VSCode 期待値を比較し、`tests/test_git_info_diff_hunks.py` に
      テストケースを追加 (既存 8 ケース + 不足分).
- [ ] **差異なしの場合**:
      - `_parse_diff_hunks` の docstring に「VSCode 同等仕様」と明記.
      - `diff-hunk-spec.md` を `docs/dev/plans/vscode-file-view-phase2/`
        に成果物として作成.
- [ ] **差異ありの場合**:
      - `_apply_hunk` を更新して VSCode 挙動に合わせる.
      - 既存テストを更新 (既存期待値が現実装に合わせていた場合).
      - `diff-hunk-spec.md` で「実装を VSCode に合わせて更新した」と記載.
- [ ] エッジケース: ケース 5 (b=3, d=1) で deleted を c+min(b,d)-1 = c に
      付与 → modified と衝突 → modified が勝つ動作が VSCode と一致するか
      要確認.

## Implementation Notes

### 参照すべき既存コード

- `src/aidd_fv/services/git_info.py:_parse_diff_hunks` (line 289-)
- `src/aidd_fv/services/git_info.py:_apply_hunk` (line 260-)
- `src/aidd_fv/services/git_info.py:_CHANGE_PRIORITY` (line 243-)
- `tests/test_git_info_diff_hunks.py` (既存 8 ケース)

### 実装のヒント

- VSCode は内部的に Monaco の `IModelDeltaDecoration` で diff を表示している.
  `dirtydiffDecorator.ts` か `IDiffComputer` の実装で「modified line range
  + deleted-before-line marker」をどう抽出しているか確認する.
- WebFetch の代替として、`vscode.git` 拡張の README や
  `https://code.visualstudio.com/docs/editor/versioncontrol` ドキュメントも
  参考になる.
- VSCode は通常 "added gutter" / "modified gutter" / "deleted gutter
  (triangle)" の 3 種類で、deleted は次の行の上に三角マーカーを付与する.
  aidd-fv は `c+min(b,d)-1` (≒ 直前の new 行) に付与しているため、
  ここの一致確認が中心.

### 比較表作成の手順

1. 現実装の動作を pytest 単体で確認:
   ```python
   from aidd_fv.services.git_info import _parse_diff_hunks
   _parse_diff_hunks("@@ -10,3 +10,1 @@\n-x\n-y\n-z\n+w\n")
   ```
2. VSCode の挙動を上記ソースから読み取る (実機確認は手動).
3. 表に「✓ 一致 / ✗ 不一致 + 差分内容」を記入.

### 注意事項

- 実装変更を伴う場合、`tests/test_git_info_diff_hunks.py` の既存テストも
  期待値を更新する (現状は実装に合わせた期待値のため).
- `_CHANGE_PRIORITY` (modified > added > deleted) は VSCode と同じ前提.
  もし VSCode が「同位置なら deleted を別行に押し出す」挙動なら、優先度
  ロジック自体を見直す必要がある.
- 500 行ルール / ruff pass を維持.

## Files

- 新規:
  - `docs/dev/plans/vscode-file-view-phase2/diff-hunk-spec.md`
- 変更 (差異なしの場合):
  - `src/aidd_fv/services/git_info.py`
    (`_parse_diff_hunks` docstring に「VSCode 同等仕様」明記)
- 変更 (差異ありの場合):
  - `src/aidd_fv/services/git_info.py:_apply_hunk` ロジック更新
  - `tests/test_git_info_diff_hunks.py` 期待値更新 + 不足ケース追加
- テスト:
  - `tests/test_git_info_diff_hunks.py`
