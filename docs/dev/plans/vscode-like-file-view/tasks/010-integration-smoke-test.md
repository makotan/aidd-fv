---
id: "010"
title: "統合スモークテスト (色付け + マーカー + 保存後再計算)"
status: done
priority: 3
dependencies: ["009"]
estimated_complexity: medium
---

# Task: 統合スモークテスト (色付け + マーカー + 保存後再計算)

## Goal

textual の `Pilot` を使った End-to-End スモークテストを 1 本以上追加し、(1) シンタックス
ハイライトが拡張子に応じて適用される、(2) git 変更行が gutter マーカーで描画される、
(3) Ctrl+S 保存後に変更マーカーが再計算される、を回帰検出可能な形で確認する。

## Interfaces

```python
# tests/test_vscode_like_file_view_e2e.py (新規)
import pytest
from pathlib import Path
from textual.pilot import Pilot

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea


@pytest.mark.asyncio
async def test_typescript_file_gets_syntax_highlight(
    tmp_path: Path,
) -> None:
    """tree-sitter-typescript が register され .ts ファイルで language が
    自動セットされる回帰テスト。"""
    # 🔵 PRD FR-2 受入基準


@pytest.mark.asyncio
async def test_changed_lines_shown_after_load(
    git_repo_with_modified_file,  # fixture: tmp_path 内に git init + 1 行 modify
) -> None:
    """ファイル選択後に AnnotatedTextArea.changed_lines が
    get_changed_lines 結果で埋まる。"""
    # 🔵 PRD FR-6 受入基準


@pytest.mark.asyncio
async def test_changed_lines_recomputed_after_save(
    git_repo_with_modified_file,
) -> None:
    """編集して save → save 成功後 _recompute_changed_lines が走り、
    HEAD と一致した行はマーカーから消える。"""
    # 🔵 PRD FR-6 受入基準
```

> 信号機: 🔵 PRD §7.2 / §7.3 のシナリオを E2E で網羅

## Test Strategy

本タスク自体がテスト追加なので「実装内容＝テスト」。最低でも以下 4 シナリオ:

- [ ] **TypeScript ハイライト**: `.ts` ファイルを load_file → `text_area.language == "typescript"`
- [ ] **Ruby ハイライト**: `.rb` ファイルを load_file → `text_area.language == "ruby"`
- [ ] **変更行マーカー (added)**: git repo 内で新規ファイルを add → load_file →
      `text_area.changed_lines` の対応行が `"added"`
- [ ] **保存後の再計算**: 修正して save → save 後の `text_area.changed_lines` が
      新しい diff 結果と一致する
- [ ] (任意) **非 git fallback**: 非 git ディレクトリのファイルを開いても例外なく
      `changed_lines == {}` で表示される
- [ ] **既存スモークテスト群が pass** (`uv run pytest` 全体)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/conftest.py` (既存 fixtures: tmp_path / git 初期化のヘルパがあれば再利用)
  - `tests/test_tui_app.py` 等 (Pilot 利用パターン)
  - `tests/test_git_info_changed_lines.py` (タスク 006 で作る git tmp_path fixture)
- 実装のヒント:
  - tree-sitter wheel が CI で解決できない環境のために、TypeScript/Ruby ハイライトの
    テストは `pytest.importorskip("tree_sitter_typescript")` でスキップ可能にする
  - git 関連 fixture は `subprocess.run(["git", "init"], ...)` を直接呼ぶ shell 操作で OK
  - Pilot は `async with TuiApp(...).run_test() as pilot:` パターン
- 注意事項:
  - 統合テストは遅くなりがち。個別タスク 005 / 006 / 007 の単体テストを先に揃え、
    本タスクは 4-5 ケース程度に絞る
  - 「100ms 以内」の NFR-001 は本テストでは厳密計測しない (smoke 程度。time.perf_counter で
    >300ms 出たら別途調査) - PRD §7.4 のパフォーマンステストはフェーズ2扱いで OK

## Files

- 新規:
  - `tests/test_vscode_like_file_view_e2e.py`
  - `tests/conftest.py` (git 初期化ヘルパ fixture を追記する場合)
- 変更: なし
- テスト: 本タスク自体がテスト
