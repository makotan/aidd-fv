---
id: "006"
title: "git_info.get_changed_lines (subprocess 統合)"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: low
---

# Task: git_info.get_changed_lines (subprocess 統合)

## Goal

`services/git_info.py` に `get_changed_lines(cwd, path)` を追加し、`git diff HEAD --unified=0`
を `_run_git` 経由で 1 回だけ呼出して `_parse_diff_hunks` に解析を委譲する。非 git /
未追跡 / 変更なしのいずれでも例外を投げず空辞書を返す。

## Interfaces

```python
# services/git_info.py に追加
def get_changed_lines(                                              # 🔵 PRD §5.3
    cwd: Path,
    path: Path,
) -> dict[int, ChangeKind]:
    """new-side line number (1-based) → ChangeKind の辞書を返す。

    動作:
      - 非 git ディレクトリ → {}
      - git バイナリ不在 (FileNotFoundError) → {}
      - `git diff HEAD --unified=0 -- <path>` の returncode != 0 → {}
      - 変更なし (stdout 空) → {}
      - それ以外 → `_parse_diff_hunks(stdout)` の結果

    実装制約:
      - `git diff HEAD` は staged + unstaged を合算する (PRD FR-4)
      - subprocess は `_run_git` 経由 (shell=False, argv 渡し / NFR-002)
      - `is_git_repo` のキャッシュは行わない (毎回確認、コストは数 ms)
    """
```

> 信号機: 🔵 PRD §5.3 / FR-4 で全要素が明示

## Test Strategy

- [ ] 非 git ディレクトリ (`tmp_path` 直下) で呼ぶと `{}` を返す (例外無し)
- [ ] git init 直後の追跡されていないファイル → `{}` (HEAD が無いので
      `git diff HEAD` は失敗、returncode != 0 で `{}` フォールバック)
- [ ] HEAD と同一内容 (変更なし) → `{}`
- [ ] 1 ファイル 1 行を modified した unstaged 変更 → `{N: "modified"}` を返す
- [ ] 1 ファイル 2 行を追加した unstaged 変更 → `{N: "added", N+1: "added"}`
- [ ] staged のみの変更 (git add 後) も `git diff HEAD` で検出される
- [ ] staged + unstaged 両方ある場合に両方が合算される (1 回の subprocess 呼出)
- [ ] cwd と path の組合せで `<path>` は cwd 相対 / 絶対パスどちらでも動く
- [ ] 大ファイル (1000 行 + 100 変更行) でも 100ms 以内に返る (NFR-001 配慮、
      pytest-benchmark などは不要、time.perf_counter で計測する smoke で十分)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py:135-141` (`get_diff` の subprocess 呼出パターン)
  - `src/aidd_fv/services/git_info.py:215-235` (`get_status_map` の例外フォールバック)
- 実装のヒント:
  ```python
  def get_changed_lines(cwd: Path, path: Path) -> dict[int, ChangeKind]:
      try:
          if not is_git_repo(cwd):
              return {}
          result = _run_git(
              cwd, ["diff", "HEAD", "--unified=0", "--", str(path)]
          )
      except FileNotFoundError:
          return {}
      if result.returncode != 0:
          return {}
      if not result.stdout:
          return {}
      return _parse_diff_hunks(result.stdout)
  ```
- 注意事項:
  - 既存 `get_diff` (unstaged のみ) には触らない (Diff タブが利用中のため)
  - `path` を `cwd` 相対化する処理は git 側に任せる (`git diff --` は相対 / 絶対両対応)

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py` (`get_changed_lines` の追加)
- テスト: `tests/test_git_info_changed_lines.py` (新規、real git repo を tmp_path に作って
  使うか、`subprocess.run` を monkeypatch する。real git の方が integration として堅い)
