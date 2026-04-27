---
id: "002"
title: "get_worktree_kind 純粋関数を実装する"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: get_worktree_kind 純粋関数を実装する

## Goal

`cwd` が main worktree か linked worktree かを判定する純粋関数を `services/git_info.py` に追加する。GitInfoPanel ヘッダのアイコン表示（FR-01 / US-02）の根拠となる。

## Interfaces

```python
# 🔵 PRD §5.3.1
def get_worktree_kind(cwd: Path) -> Literal["main", "linked"] | None:
    """worktree 種別を返す純粋関数。

    実装:
      1. _run_git(cwd, ["rev-parse", "--git-dir"])         # 失敗 → None
      2. _run_git(cwd, ["rev-parse", "--git-common-dir"])  # 失敗 → None
      3. 両 stdout を `(cwd / out).resolve()` で絶対化して比較
      4. 一致 → "main" / 不一致 → "linked"

    エラーハンドリング:
      - 非 git ディレクトリ（returncode != 0）           → None
      - FileNotFoundError（git バイナリ不在）            → None
      - stdout が空                                       → None（防御的）
    """
```

> 信号機: 🔵（PRD §5.3.1 にアルゴリズムまで記述・`_run_git` と `try/except FileNotFoundError` の既存パターンに準拠）

## Test Strategy

`tests/test_git_info_extra.py` に追加する。

- [ ] `monkeypatch` で `_run_git` を差し替え、`--git-dir` と `--git-common-dir` が同じパスを返すと `"main"` が返る
- [ ] 同様に異なるパスを返すと `"linked"` が返る（linked worktree の `.git/worktrees/<name>`）
- [ ] `_run_git` の returncode が非ゼロ（非 git ディレクトリ）のとき `None` が返る
- [ ] `_run_git` が `FileNotFoundError` を投げたとき例外を伝播せず `None` を返す（git 未インストール）
- [ ] `--git-dir` の stdout が空文字列のとき `None` を返す
- [ ] `tmp_path` を実体ディレクトリとして渡しても `Path.resolve()` 比較が落ちない（パス整形のみのスモーク）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py:98-107`（`_run_git` ヘルパ — そのまま使う）
  - `src/aidd_fv/services/git_info.py:244-264`（`get_status_map` — 非 git / FileNotFoundError ハンドリングの先例）
- 実装のヒント:
  - `--git-dir` / `--git-common-dir` の出力は cwd 相対の場合があるため `(cwd / out.strip()).resolve()` で絶対化してから比較する（PRD §5.3.1 ステップ 3 通り）。
  - 空 stdout / 改行のみの stdout は防御的に `None` フォールバックすること（git のバージョン差を吸収）。
- 注意事項:
  - 既存 `get_status_map` と同じく **例外を呼び出し側に投げない**（NFR-07: 障害耐性）。すべて `None` で返す。
  - ファイル冒頭の `from typing import Literal` を再利用するため追加 import 不要。

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py`
- テスト: `tests/test_git_info_extra.py`
