---
id: "001"
title: "services/git_info.py に表示記号テーブルと ChangedFile dataclass を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: services/git_info.py に表示記号テーブルと ChangedFile dataclass を追加

## Goal

GitInfoPanel 強化の前提となる型・定数を `services/git_info.py` に追加する。後続タスクが純粋関数・Widget・テストから一貫して参照するための土台を整える。

## Interfaces

```python
# 🔵 PRD §5.2.2 / FR-03 — 既存 StatusCode をキーにした表示記号テーブル
STATUS_DISPLAY_SYMBOL: dict[StatusCode, str] = {
    "modified":  "M ",
    "staged":    "A ",
    "deleted":   "D ",
    "renamed":   "R ",
    "untracked": "??",
    "conflict":  "UU",
}

# 🔵 PRD §5.2.3 — UI 層が直接参照するアイコン定数
WORKTREE_ICON_MAIN: str = "🌿"
WORKTREE_ICON_LINKED: str = "🌴"

# 🔵 PRD §5.2.3 — get_worktree_kind の戻り値型
WorktreeKind = Literal["main", "linked"]

# 🔵 PRD §5.2.1 — list_changed_files の要素型
@dataclass(frozen=True)
class ChangedFile:
    abs_path: Path        # cwd 起点で resolve 済みの絶対パス
    rel_path: str         # root からの POSIX 形式相対パス（表示用）
    code: StatusCode      # 既存 StatusCode を再利用
    symbol: str           # STATUS_DISPLAY_SYMBOL[code] の値
```

> 信号機: すべて 🔵（PRD §5 で値まで明記済み・既存 `StatusCode` パターンに完全準拠）

## Test Strategy

- [ ] `STATUS_DISPLAY_SYMBOL` のキー集合が `StatusCode` の全 6 値と一致する（過不足なし）
- [ ] 全値が長さ 2 の文字列である（PRD §5.2.2: いずれも 2 文字幅）
- [ ] `ChangedFile` が `frozen=True` で `eq` 比較が成立する（同一 4 値で `==` が真）
- [ ] `WORKTREE_ICON_MAIN == "🌿"` および `WORKTREE_ICON_LINKED == "🌴"` を文字単位で確認

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/git_info.py:11-19`（`StatusCode` Literal 定義）
  - `src/aidd_fv/services/git_info.py:74-79`（既存 `GitStatus` dataclass — 命名・style の参考）
- 実装のヒント:
  - `from typing import Literal` および `from dataclasses import dataclass` は既に import 済。
  - 定数群は `_STATUS_PRIORITY` などの近くにブロックでまとめて配置するのが既存 style に合う。
  - `ChangedFile` は `GitStatus` の隣に置く（dataclass を集約）。
- 注意事項:
  - `STATUS_DISPLAY_SYMBOL` の `staged` は porcelain の `M`（X 列）と `A`（X 列）を統合して `"A "` に丸める（PRD §5.2.2 の議論決着）。実装時に表記ミスしないこと。
  - 既存定数 `_STATUS_PRIORITY` / `_CONFLICT_XY` 等の private 名前と衝突しないよう、新規はすべて public（接頭辞アンダースコアなし）。

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/git_info.py`
- テスト: `tests/test_git_info_extra.py`（新規。後続 002/003 でも追記される）
