# CI pytest 実行時の考慮事項

> Plan: [pytest-subprocess-flakiness](../plans/pytest-subprocess-flakiness/plan.md) で得た知見
> 詳細 RCA: [verify-final-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/verify-final-2026-04-27.md)

## 既知 flakiness

- macOS Apple Silicon + Python 3.12 + pytest-asyncio 1.x + Textual Pilot + subprocess.run("git",...) の組み合わせで、フルランで決定論的に SIGSEGV 23 件 (4 failed / 19 errors)
- 影響テスト: `test_tui_app_git_panel.py`, `test_tui_app_e2e.py`, `test_tui_app_perf.py`, `test_tui_app_tree_git_wiring.py`, `test_tui_tree_git_color.py`, `test_vscode_like_file_view_e2e.py`
- 単独実行と 6 ファイル合算では発火しない (累積要因)

## CI 整備時の方針

- **macOS runner では `pytest-forked` を使わない** (Phase B で `os.fork()` 自体が SIGSEGV と判明)
- 代替案候補: `pytest-xdist -n N --dist=loadfile` / 6 ファイル群を別ジョブで個別起動 / Textual バージョンアップ後に再評価
- 既設定 (採用済): `addopts = "-v --tb=short -m 'not perf'"`, `asyncio_default_fixture_loop_scope = "function"`, `faulthandler.enable()` (conftest)
- Linux runner の挙動は未検証 (fork のデフォルト挙動が macOS と異なるため別途 PoC 必要)

## 推奨実行コマンド

- `uv run pytest` (現状): フルランで 4 failed / 19 errors (既知 flakiness 由来)
- 安定実行が必要なら影響 6 ファイルを除外: `uv run pytest --ignore=tests/test_tui_app_git_panel.py --ignore=...` (運用判断)

## 参照

- [pytest-forked-policy.md](pytest-forked-policy.md): forked 化方針 (現状は機能していない旨に注意)
- [verify-final-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/verify-final-2026-04-27.md): RCA 最終まとめ
