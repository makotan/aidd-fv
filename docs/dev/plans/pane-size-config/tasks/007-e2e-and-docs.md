---
id: "007"
title: "E2E スモーク・perf テスト・ドキュメント更新"
status: done
priority: 3
dependencies: ["006"]
estimated_complexity: low
---

# Task: E2E スモーク・perf テスト・ドキュメント更新

## Goal

PRD §7.4（E2E スモーク）と §7.5（パフォーマンステスト）に対応する手動チェックリストと自動 perf テストを追加し、`docs/dev/context.md` と README に新規ファイル・設定仕様を追記する。本タスク完了で PRD の受け入れ基準（§10）が全て検証可能となる。

## Interfaces

新規ファイルや関数追加なし。テストとドキュメントのみ。

`tests/test_config_service.py` に perf マーカー付きで追加:

```python
import pytest

@pytest.mark.perf                                             # 🔵 NFR-001
def test_load_config_under_50ms(tmp_path, monkeypatch):
    """中央値で 50ms 以内に load_config が完了することを確認。"""
    # 50 ファイルの roundtrip + statistics.median で計測
```

`docs/dev/plans/pane-size-config/reports/verify-YYYY-MM-DD.md` を新規作成し E2E スモークの手動実施結果を記録（`docs/dev/plans/ai-tui-explorer/reports/verify-2026-04-26.md` をテンプレートに使う）。

## Test Strategy

### 自動

- [ ] `pytest -m perf tests/test_config_service.py::test_load_config_under_50ms` が pass
- [ ] perf テストは中央値（`statistics.median`）で 50ms を下回ることを assert
- [ ] perf テストはデフォルトの `pytest` 実行から除外される（pyproject.toml 既存設定 `addopts = "-v --tb=short -m 'not perf'"` を尊重）

### 手動 E2E（reports/verify-YYYY-MM-DD.md に結果記録）

- [ ] TUI 起動 → tree:view:right の比率が ≒ 2:4:1（端末幅 70 以上で目視）
- [ ] tree↔view 境界をドラッグして tree=50 → 終了 → 再起動 → tree が 50 で復元
- [ ] view↔right 境界をドラッグして right=15 → 終了 → 再起動 → right が 15 で復元
- [ ] ターミナルを縦横に縮小しても view が下限（20 列）を下回らない
- [ ] `~/.config/agent-tsumiki/config.yaml` を `not: a yaml: !!!` で破損させて起動 → 起動成功 + AIChatPanel に警告 1 行表示
- [ ] config.yaml を削除して起動 → 起動成功 + 比率配分

### ドキュメント

- [ ] `docs/dev/context.md` に新規ファイル `services/config.py` と `commands/widgets/splitter.py` を追記（Project Structure / Key Entry Points セクション）
- [ ] `README.md` に「設定ファイル」セクションを追記し、保存パスとスキーマを記載（任意、PRD §6.1 Phase 5 T-504）
- [ ] `docs/dev/plans/pane-size-config/reports/verify-YYYY-MM-DD.md` を作成し、上記 6 件の E2E 結果（pass/fail + 補足）を記録

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_perf.py`（既存の perf テストパターン）
  - `docs/dev/plans/ai-tui-explorer/reports/verify-2026-04-26.md`（reports テンプレート）
  - PRD §7.4, §7.5, §10
- 実装のヒント:
  - perf テストは `time.perf_counter()` を使い 50 回の `load_config()` を計測 → `statistics.median(durations) < 0.05`
  - 1 度ファイルを書き出した後の load を測る（mkdir コストを排除）
  - reports/verify-YYYY-MM-DD.md は markdown テーブル形式で「項目 / 期待 / 実測 / 結果」を記録
- 注意事項:
  - 本タスクは新規実装ロジックを含まないため `low` 複雑度
  - 手動 E2E は実装者環境で 1 度通すこと（CI 自動化は不要）

## Files

- 変更: `tests/test_config_service.py`（perf テスト追加）
- 変更: `docs/dev/context.md`（新規ファイル追記）
- 変更: `README.md`（任意、設定ファイルセクション）
- 新規: `docs/dev/plans/pane-size-config/reports/verify-YYYY-MM-DD.md`（実施日で命名）
