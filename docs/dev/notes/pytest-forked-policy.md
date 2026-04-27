# pytest-forked 運用方針

> Plan: pytest-subprocess-flakiness にて導入

## 背景

macOS の Apple Silicon + Python 3.12 + Textual Pilot + asyncio + subprocess.run("git",...) の組み合わせで、フルラン時に決定論的に SIGSEGV が発生する。プロセス分離による回避策として `pytest-forked` を導入する。

ただし PoC の結果、当環境では `pytest-forked` 自体が `os.fork()` で SIGSEGV を起こすケースもあるため、運用は段階的に行う。

## 採用方針

### 原則

1. subprocess + Textual Pilot を使うテストは原則 **ファイル単位で** `pytestmark = pytest.mark.forked` を付与
2. 影響範囲が小さければファイル単位の `pytestmark`、速度低下が許容できない場合のみ関数単位 `@pytest.mark.forked`
3. `asyncio_default_fixture_loop_scope = "function"` を pyproject.toml で明示し、テストごとに event loop を独立化

### 新規テスト追加チェックリスト

- [ ] `subprocess.run([...])` を呼ぶテストか? → Yes なら conftest の `make_git_repo` / `git_repo` を使えないか検討
- [ ] Textual `Pilot` を使うテストか? → Yes なら影響 6 ファイル群と同居しないようファイル分離を検討
- [ ] 全件フルランで他のテストと干渉する可能性がある? → Yes なら `pytestmark = pytest.mark.forked` 付与候補

## 既知の制限

- macOS Apple Silicon では `pytest-forked` 自体が fork-after-thread で SIGSEGV を起こすケースあり (Phase B PoC 結果)
- Linux / Intel mac では未検証

## 参照

- Plan: `docs/dev/plans/pytest-subprocess-flakiness/plan.md`
- PoC レポート: `docs/dev/plans/pytest-subprocess-flakiness/reports/poc-*.md`
- Verify レポート: `docs/dev/plans/pytest-subprocess-flakiness/reports/verify-*.md`
