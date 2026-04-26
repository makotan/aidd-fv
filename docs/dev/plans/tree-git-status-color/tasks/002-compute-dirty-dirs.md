---
id: "002"
title: "services/git_info.py に compute_dirty_dirs を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: services/git_info.py に compute_dirty_dirs を追加

## Goal

`status_map` の各パスについて、`root` を上限とする全祖先ディレクトリ集合を返す
純粋関数を追加する。`root` 自身は集合に含めない (DirectoryTree のルートを集約色
にしないため)。

## Interfaces

```python
# src/agent_tsumiki/services/git_info.py に追記

def compute_dirty_dirs(                                   # 🔵 PRD §5.3
    status_map: dict[Path, StatusCode],
    *,
    root: Path,
) -> set[Path]:
    """status_map の各パスについて、root を上限とする全祖先ディレクトリ集合を返す。

    root 自身は集合に含めない。
    パスは絶対パス (`Path.resolve()` 済み) を前提にする。
    """
```

> 信号機: 🔵 (PRD §5.3 で明示)

## Test Strategy

`tests/test_git_info_dirty_dirs.py` (新規) に pytest で以下を実装する。

- [ ] 単一ファイル `root/a/b/c.txt` (status=任意) → `{root/a, root/a/b}` を返す
- [ ] `root` 自身は返り値の set に **含まれない**
- [ ] `c.txt` が `root` 直下のとき → 空 set (祖先は root のみで、root は除外される)
- [ ] 複数ファイルが共通祖先を持つ場合、ユニーク化されている (`{a, a/b}` が重複登録されない)
- [ ] 異なる兄弟ディレクトリ配下の複数ファイル → 両方の祖先パスが含まれる
- [ ] 空 `status_map` → 空 set
- [ ] `status_map` のパスが `root` の外を指している場合: 安全に動作する
      (`root` の外側のディレクトリは集合に含めない、または親探索を `root` 到達時点で止める)
- [ ] StatusCode の値 (untracked / modified / staged / 等) によらず同じ結果を返す
      (関数は status の中身を見ない)

## Implementation Notes

- 参照すべき既存コード:
  - 同ファイル内の `is_git_repo` 等の既存関数のスタイル (型ヒント・docstring) に揃える
  - `Path.parents` を使うとイテレーションが簡潔になる
- 実装のヒント:
  - 各 `path` について `path.parents` を回し、`root` に到達した時点で break する。
    `root` 自身は append しない。
  - 結果は `set[Path]` で重複自動排除。
  - 関数は純粋関数 (subprocess 呼び出し無し) なので Task 001 と独立に実装可能。
- 注意事項:
  - パスは絶対パス前提だが、`compute_dirty_dirs` 自身は `resolve()` を呼ばない。
    呼び出し側 (`get_status_map`) で正規化済みなことを前提にする。
  - root 比較は `Path.__eq__` (文字列比較) で十分。`samefile` は不要。

## Files

- 新規: -
- 変更: `src/agent_tsumiki/services/git_info.py`
- テスト: `tests/test_git_info_dirty_dirs.py` (新規)
