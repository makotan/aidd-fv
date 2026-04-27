---
id: "011"
title: "pytest 設定整理とテスト運用方針 doc"
status: done
priority: 3
dependencies: ["009", "010"]
estimated_complexity: low
---

# Task: pytest 設定整理とテスト運用方針 doc

## Goal

asyncio loop scope を明示し、`pytest-forked` の運用方針を `docs/dev/` 配下に短くまとめる。次の Plan で同種の flakiness が再発したときの指針を残す。

## Interfaces

```toml
# pyproject.toml [tool.pytest.ini_options]
addopts = "-v --tb=short -m 'not perf'"
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"  # 🟡 明示
```

```markdown
# docs/dev/notes/pytest-forked-policy.md
- subprocess + Textual Pilot を使うテストは原則 forked 化
- 影響範囲が小さければ pytestmark = pytest.mark.forked をファイル単位で付与
- 速度低下が許容できない場合のみ関数単位で付与
- 新規テスト追加時のチェックリストを明記
```

> 🟡 doc は短く（50 行未満）。本 Plan の verify レポート (013) からリンクできる程度で良い。

## Test Strategy

- [ ] `uv run pytest --markers` で `forked` が登録されたまま
- [ ] `asyncio_default_fixture_loop_scope` 追加で既存テストが fail しない
- [ ] doc が `docs/dev/notes/pytest-forked-policy.md` に存在しリンクが有効

## Implementation Notes

- 参照すべき既存コード: `pyproject.toml`, `docs/dev/context.md`
- 実装のヒント: `asyncio_default_fixture_loop_scope` は pytest-asyncio 1.x のオプション。設定追加で警告が消えることが多い
- 注意事項: 既存の `addopts` を破壊しないこと。markers 配列にも触れない

## Files

- 新規: `docs/dev/notes/pytest-forked-policy.md`
- 変更: `pyproject.toml`
- テスト: フルランでの非破壊確認
