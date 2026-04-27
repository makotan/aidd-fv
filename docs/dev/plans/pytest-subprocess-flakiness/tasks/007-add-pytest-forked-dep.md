---
id: "007"
title: "dev 依存 pytest-forked 追加と marker 登録"
status: done
priority: 1
dependencies: ["004", "005", "006"]
estimated_complexity: low
---

# Task: dev 依存 pytest-forked 追加と marker 登録

## Goal

`pytest-forked` を dev 依存に追加し、`@pytest.mark.forked` マーカーを `pyproject.toml` に登録する。Phase C 適用の前提整備。

## Interfaces

```bash
# 依存追加
uv add --dev "pytest-forked>=1.6"
```

```toml
# pyproject.toml [tool.pytest.ini_options].markers (追記)
markers = [
    "perf: performance smoke tests (NFR-001 proxy). Run explicitly via -m perf",
    "forked: run in subprocess via pytest-forked",  # 🔵 新規
]
```

> 🔵 既存 markers 配列への追記のみ。`addopts` は変更しない。

## Test Strategy

- [ ] `uv sync` 後に `uv run pytest --markers` で `forked` が登録済みと表示される
- [ ] `uv run pytest tests/test_cli.py --forked` がオプション認識エラーを起こさず pass する
- [ ] `uv lock` ファイルが更新されており、`pytest-forked` がツリー内に存在
- [ ] `uv run pytest -W error::pytest.PytestUnknownMarkWarning -m forked` で marker 登録が認識される

## Implementation Notes

- 参照すべき既存コード: `pyproject.toml` (`[tool.pytest.ini_options]`)
- 実装のヒント: Plan ルール上「依存は `uv add` 経由で追加」。pyproject.toml の手編集は markers 追記のみで OK
- 注意事項: pytest-forked は内部で `os.fork()` を使う。Windows では動作不可だが、本プロジェクトは macOS/Linux 想定なので問題なし

## Files

- 新規: なし
- 変更: `pyproject.toml`, `uv.lock`
- テスト: なし（依存追加タスク）
