---
id: "001"
title: "pathspec依存追加とripgrep可用性検出"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: pathspec依存追加とripgrep可用性検出

## Goal

`uv add pathspec` で `.gitignore` 解釈用ライブラリを追加し、`ripgrep` の有無を検出する純粋関数 `is_ripgrep_available()` を提供する。後続タスクの基盤として、依存とシステム前提チェックを揃える。

## Interfaces

```python
# src/aidd_fv/services/search_service.py（先行追加・未公開）
def is_ripgrep_available() -> bool:           # 🔵 PRD F4: rg未導入時はUI誘導
    """`rg` 実行ファイルが PATH 上で解決できるか。

    実装は `shutil.which("rg") is not None`。サブプロセス起動はしない。
    """
```

## Test Strategy

- [ ] `is_ripgrep_available()` が `shutil.which("rg")` 戻り値の真偽値を返す（monkeypatch でテスト）
- [ ] PATH に `rg` が無いケース: `monkeypatch.setattr(shutil, "which", lambda _: None)` で `False`
- [ ] PATH に `rg` がある擬似ケース: `lambda _: "/usr/local/bin/rg"` で `True`
- [ ] `pathspec` が `import` 可能であること（スモーク: `import pathspec; pathspec.PathSpec`）

## Implementation Notes

- 参照すべき既存コード: `pyproject.toml`（dependencies セクション）、`src/aidd_fv/services/git_info/runner.py`（subprocess パターン）
- 実装のヒント:
  - `uv add pathspec` を実行（pyproject.toml を直接編集しない）
  - `is_ripgrep_available` は `services/search_service.py` のモジュールトップに置き、後続002のdataclass群と同居させる
- 注意事項: `rg` のバージョン要件は明記せず存在チェックのみ（PRD §4「依存最小化」）

## Files

- 新規: `src/aidd_fv/services/search_service.py`（`is_ripgrep_available` のみ。dataclass は task 002 で追加）
- 変更: `pyproject.toml`, `uv.lock`（`uv add pathspec` で自動更新）
- テスト: `tests/test_search_service_deps.py`
