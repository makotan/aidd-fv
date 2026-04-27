---
id: "016"
title: "pytest-xdist を dev 依存に追加"
status: done
priority: 2
dependencies: ["015"]
estimated_complexity: low
---

# Task: pytest-xdist を dev 依存に追加

## Goal

`pytest-xdist>=3.6` を dev 依存に追加し、ローカルで `uv run pytest -n auto --dist=loadfile` が起動できる状態を作る。**addopts には書かない** (017 で sanity 確認後に判断)。

## Interfaces

```toml
# pyproject.toml [dependency-groups.dev]
"pytest-xdist>=3.6",   # 🔵 plugin 追加のみ
```

```bash
# 動作確認 (sanity)
uv add --dev "pytest-xdist>=3.6"
uv sync
uv run pytest --collect-only -q     # plugin が正しく解決できるか
uv run pytest -n 0 -q tests/test_cli.py  # -n 0 (xdist 経由でも単一プロセス) で plugin 健全性確認
```

> 🔵 plugin 追加のみ・addopts 変更なし。最小差分

## Test Strategy

- [ ] `pyproject.toml` の `[dependency-groups.dev]` に `pytest-xdist>=3.6` が追加されている
- [ ] `uv sync` 後、`uv run pytest --collect-only` が成功する
- [ ] `uv run pytest -n 0 tests/test_cli.py` が pass する (単一プロセス sanity)
- [ ] 既存の `addopts` (`--tb=short` 等) が破壊されていない

## Implementation Notes

- 参照: `pyproject.toml` の既存 `[dependency-groups.dev]`, `[tool.pytest.ini_options]`
- ヒント: `uv add --dev` を使う (CLAUDE.md 準拠、pyproject.toml を直接手編集しない)
- 注意: addopts に `-n auto` を書き込むのは 017 sanity 通過後。本タスクではあくまで「依存追加 + 単一プロセス sanity」のみ

## Files

- 新規: なし
- 変更: `pyproject.toml`, `uv.lock`
- テスト: 既存テストの単一プロセス sanity のみ

## Abort criteria

- `uv sync` が失敗 → 即停止 (依存解決の問題、pytest-xdist のバージョン制約見直し)
- `pytest --collect-only` が baseline と異なる test 数を返す → 即停止 (collection 互換性問題)
