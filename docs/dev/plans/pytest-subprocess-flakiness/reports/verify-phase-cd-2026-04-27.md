# Verification Report (Phase C+D) - 2026-04-27

## Plan: pytest-subprocess-flakiness

> 検証範囲: タスク 007-014 (Phase C: 実装, Phase D: 検証 + 記録)
> Phase A+B 検証は `verify-2026-04-27.md` を参照
> RCA 最終まとめは `verify-final-2026-04-27.md` (013) を参照

## Summary

| Item | Result |
|------|--------|
| Tasks (007-014) | 8/8 完了 (010 = reverted, 他 7 件 done) |
| Smoke test | tests/test_cli.py + tests/test_conftest_helpers.py 9/9 pass |
| Lint (ruff check) | OK (All checks passed) |
| Lint (ruff format --check) | OK (119 files already formatted) |
| 500 行ルール | OK (最大 321 行: tests/test_tui_app_e2e.py) |
| 全件フルラン (post-revert) | 783 passed / 4 failed / 19 errors / SIGSEGV 27 |
| DoD (フルランで全 pass + SIGSEGV 0) | **未達** |

## Task Status

| ID | Title | Status |
|----|-------|--------|
| 007 | dev 依存 pytest-forked 追加と marker 登録 | done |
| 008 | conftest に make_git_repo helper と fixture 集約 | done |
| 009 | 影響 6 ファイルの local git helper を conftest API に置換 | done |
| 010 | 影響 6 ファイルに pytestmark = pytest.mark.forked を付与 | reverted |
| 011 | pytest 設定整理とテスト運用方針 doc | done |
| 012 | DoD 検証: フルラン 3 回連続 | done (DoD NOT ACHIEVED) |
| 013 | verify レポート作成と RCA まとめ | done |
| 014 | CI 化フォローアップメモ（任意） | done |

## 成果物確認

### 007: pytest-forked dev 依存と marker
- `pyproject.toml`: `"pytest-forked>=1.6"` を dev 依存として登録
- `pyproject.toml`: marker `"forked: run in subprocess via pytest-forked"` 登録

### 008: conftest helper
- `/Users/makotan/projects/ai/agent-tsumiki/tests/conftest.py`
  - `make_git_repo` 純関数 (L48〜)
  - `git_repo`, `tmp_git_repo`, `git_repo_full` fixture (L101〜)
- `/Users/makotan/projects/ai/agent-tsumiki/tests/test_conftest_helpers.py` 7 件 pass

### 009: 6 ファイル置換
- 6 ファイルから個別の `subprocess.run([..."git", "init"...])` ヘルパが除去済 (grep で 0 件)

### 010: pytestmark forked (reverted)
- 6 ファイルから `pytestmark = pytest.mark.forked` が完全除去 (grep で 0 件)
- pytest-forked dev 依存は残置 (将来再評価のため)

### 011: pytest 設定 + 運用方針 doc
- `pyproject.toml`: `asyncio_default_fixture_loop_scope = "function"` 設定済
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/notes/pytest-forked-policy.md` 存在

### 012: DoD 検証ログ
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/final-run-1.log`
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/final-run-2.log`
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/final-run-3.log`
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/final-2026-04-27.md`
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/post-revert-fullrun.log`
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/post-010-fullrun.log`

### 013: 最終 verify レポート
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/plans/pytest-subprocess-flakiness/reports/verify-final-2026-04-27.md`

### 014: CI フォローアップメモ
- `/Users/makotan/projects/ai/agent-tsumiki/docs/dev/notes/ci-pytest-considerations.md`

## DoD 判定

**未達**。

- 期待値: フルランで SIGSEGV 0 件 + 全 pass を 3 回連続
- 実測値 (post-revert): 783 passed / 4 failed / 19 errors / SIGSEGV 27
- 詳細な RCA と次手は `verify-final-2026-04-27.md` (013) を参照

## Issues Found

1. **DoD 未達**: フルラン 3 回連続全 pass + SIGSEGV 0 件は当環境 (macOS Apple Silicon + Python 3.12 + Textual) で達成できず。
2. **010 (pytest-forked 適用) は逆効果のため撤回**: 全テストで `pytestmark = pytest.mark.forked` を付与すると当環境では SIGSEGV と error がむしろ増加。pytest-forked 自体が macOS の fork-after-thread 問題と相性が悪い可能性。
3. **pytest-forked dev 依存は残置**: 現状未使用だが、Linux runner 移行時や Textual バージョンアップ時の再評価に備えて残す方針 (整合性は OK)。

## Recommendations

1. 当 Plan は DoD 未達のままクローズ。RCA は 013 に集約済。
2. 次 Plan で pytest-xdist (`--forked` 同等の別プロセス実行) または Textual バージョンアップ後の再検証を推奨。
3. 既存改善 (conftest 集約 + asyncio scope 明示 + faulthandler + OBJC env) は副作用なく有効なため残置継続。
4. CI 整備時は `docs/dev/notes/ci-pytest-considerations.md` を起点に Linux runner 上で本 Plan の DoD 再評価をすること。

VERIFY_ISSUES_FOUND
