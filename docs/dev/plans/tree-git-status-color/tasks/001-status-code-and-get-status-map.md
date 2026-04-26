---
id: "001"
title: "services/git_info.py に StatusCode と get_status_map を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: services/git_info.py に StatusCode と get_status_map を追加

## Goal

`git status --porcelain=v1 -z` をパースし、絶対パス → `StatusCode` の辞書を返す
純粋関数 `get_status_map` を追加する。FR-05 優先順位ルールで XY コードを 1 つの
StatusCode に丸める。非 git / git 不在は空辞書を返す (例外を投げない)。

## Interfaces

```python
# src/agent_tsumiki/services/git_info.py に追記

from typing import Literal

StatusCode = Literal[                                     # 🔵 PRD §5.2
    "untracked", "modified", "staged",
    "deleted", "renamed", "conflict",
]


def get_status_map(cwd: Path) -> dict[Path, StatusCode]:  # 🔵 PRD §5.3
    """git status --porcelain=v1 -z を解析し、絶対パス→StatusCode を返す。

    - 非 git ディレクトリ / `git` バイナリ不在 → 空辞書を返す (例外無し)。
    - rename `R\\0orig\\0new` は new 側のみエントリ化する (orig 側は無視)。
    - XY → StatusCode は FR-05 優先順位 (conflict > deleted > renamed
      > untracked > staged > modified) で 1 つに丸める。
    - パスは `(cwd / rel).resolve()` で絶対化する。
    - `!!` (ignored) およびマッピング表に無いコードは無視する。
    """
```

> 信号機: シグネチャ・データ仕様はすべて 🔵 (PRD §5.2/§5.3 で明示)

## Test Strategy

`tests/test_git_info_status_map.py` (新規) に以下を pytest で実装する。
共通 fixture として `tmp_path` で `git init` 済みディレクトリを作る。

- [ ] `??` のみのファイル → `{abs_path: "untracked"}` を返す
- [ ] ` M` のみのファイル → `{abs_path: "modified"}` を返す
- [ ] `M ` (index に変更) → `{abs_path: "staged"}`
- [ ] `MM` (index + work tree 両方) → FR-05 優先順位で `staged` を返す
- [ ] `A ` / `AM` → `staged`
- [ ] ` D` / `D ` → `deleted`
- [ ] `R  orig\0new` → `{new_abs_path: "renamed"}` のみ (orig は含まれない)
- [ ] `UU` / `AA` / `DD` → `conflict` (最優先で勝つ)
- [ ] `MM` と `UU` が混在しても `UU` 行は conflict、`MM` 行は staged になる
- [ ] 空白を含むパス (`-z` 区切り) を正しくパースする
- [ ] マルチバイトファイル名 (例: `日本語.txt`) を含む porcelain 出力をパース可能
- [ ] `!!` (ignored) 行は無視され辞書に含まれない
- [ ] **非 git ディレクトリ** (`git init` 未実行の `tmp_path`) → 空辞書
- [ ] **git バイナリ不在**: `subprocess.run` を `FileNotFoundError` を投げるよう
      monkeypatch しても空辞書を返す (例外を伝搬させない)
- [ ] パフォーマンス: 1 万エントリの porcelain 出力のパースが 1 秒以内
      (`test_perf_10k_files`、PRD S2 / NFR-01)

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/services/git_info.py` の `_run_git`, `is_git_repo`
    (既存の `subprocess.run([...], shell=False, text=True, check=False)` パターンを踏襲)
  - 既存テスト `tests/test_git_info_service.py` のセットアップ (一時 git リポジトリ)
- 実装のヒント:
  - `git status --porcelain=v1 -z` を呼び出す。`-z` で区切り文字が `\0` になる。
  - rename は `Rxy\0NEW\0ORIG` の形式 (XY が `R ` / `RM` / `RD`)。
    NEW を絶対パス化して renamed として登録、ORIG はスキップ。
  - XY を一旦そのまま受け、優先順位テーブル (関数内 dict や if 連鎖) で
    StatusCode を決定する。優先順位は実装テストで網羅する。
  - 非 git は `is_git_repo(cwd)` を呼んで `False` なら早期 return `{}`。
  - `git` バイナリ不在は `FileNotFoundError` を `try/except` で受けて `{}` を返す。
- 注意事項:
  - **既存挙動を壊さない**: 既存 API (`get_branch`, `get_status`, ...) には触らない。
  - パスは必ず `Path.resolve()` で絶対化する (NFR / `_dirty_dirs` 結合性のため)。
  - 関数は純粋関数として実装し、UI / Textual に依存しない。

## Files

- 新規: -
- 変更: `src/agent_tsumiki/services/git_info.py`
- テスト: `tests/test_git_info_status_map.py` (新規)
