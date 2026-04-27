---
id: "003"
title: "list_changed_files 純粋関数を実装する"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: list_changed_files 純粋関数を実装する

## Goal

`get_status_map` の結果を表示用 `ChangedFile` リストに整形する純粋関数を追加する。GitInfoPanel の OptionList に流し込む元データを提供する（FR-02 / FR-03）。

## Interfaces

```python
# 🔵 PRD §5.3.2
def list_changed_files(cwd: Path, root: Path) -> list[ChangedFile]:
    """更新ファイル一覧を表示用に整形する純粋関数。

    実装:
      1. get_status_map(cwd) を呼ぶ
      2. 各 (abs_path, code) について root からの相対パスを計算
         - root 配下でないものはスキップ（ValueError → continue）
      3. STATUS_DISPLAY_SYMBOL[code] を symbol に詰める
      4. rel_path（POSIX 形式）の自然順ソートで list 化

    エラーハンドリング:
      - get_status_map が空辞書を返すケース → 空 list
    """
```

> 信号機: 🔵（PRD §5.3.2 にアルゴリズム明記・`get_status_map` と `compute_dirty_dirs` の root 相対化パターンに準拠）

## Test Strategy

`tests/test_git_info_extra.py` に追加する。`get_status_map` を `monkeypatch` で差し替えてテストする。

- [ ] `get_status_map` が空辞書を返すと空 list が返る
- [ ] 1 件 modified のとき `[ChangedFile(abs_path=..., rel_path="src/foo.py", code="modified", symbol="M ")]` が返る
- [ ] 全 6 種類（modified/staged/deleted/renamed/untracked/conflict）が混在する辞書が、すべて期待 symbol で出力される
- [ ] `root` 配下にないパス（`Path("/tmp/outside.py")` 等）はスキップされ、結果に含まれない
- [ ] 結果は `rel_path` 昇順（POSIX 文字列）にソートされている（`["a.py", "src/b.py", "z.py"]` 等で順序検証）
- [ ] `rel_path` が POSIX 形式（`/` 区切り）で出力される（Windows パス区切り `\` が混入しない）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py:244-264`（`get_status_map`）
  - `src/aidd_fv/services/git_info.py:379-405`（`compute_dirty_dirs` — root 配下判定の先例）
- 実装のヒント:
  - 相対パス化は `abs_path.relative_to(root)` を `try/except ValueError` で囲み、root 外なら continue。
  - POSIX 整形は `Path.as_posix()` を使用（Windows でも `/` 区切りになる）。
  - ソートは `sorted(items, key=lambda c: c.rel_path)` で十分（PRD §5.3.2 の「自然順」は文字列辞書順を意味する）。
- 注意事項:
  - 001 で追加した `ChangedFile` / `STATUS_DISPLAY_SYMBOL` を再利用する。
  - rename の場合 `get_status_map` は new 側のみエントリ化済（既存 `_parse_porcelain_z` の挙動）なので追加処理不要。

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py`
- テスト: `tests/test_git_info_extra.py`
