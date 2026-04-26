---
id: 003
name: update-string-literals
status: done
complexity: low
depends_on: [002]
affects:
  - src/aidd_fv/cli.py
  - src/aidd_fv/__init__.py
  - src/aidd_fv/services/config.py
  - tests/test_cli.py
  - tests/test_config_service.py
  - tests/test_tui_app_pane_size.py
---

# 003: ハイフン形式文字列リテラル（CLI名・設定ディレクトリ）の置換

## ゴール

`agent-tsumiki`（ハイフン形式）の文字列リテラル・docstring を `aidd-fv` に置換する。CLI 表示名と XDG 設定ディレクトリ名の両方をカバーする。

## 前提

- 002 完了後（ディレクトリリネーム済み）の `src/aidd_fv/` 配下を編集する
- 識別子（`agent_tsumiki`）は 002 で置換済み。本タスクはハイフン形式 `agent-tsumiki` のみを扱う

## 変更内容

### A. CLI アプリ定義（src/aidd_fv/cli.py）

| 行 | 旧 | 新 |
|----|----|----|
| L1 docstring | `"""agent-tsumiki CLI entry point."""` | `"""aidd-fv CLI entry point."""` |
| L8 `name=` | `name="agent-tsumiki"` | `name="aidd-fv"` |
| L9 `help=` | `help="agent-tsumiki CLI"` | `help="aidd-fv CLI"` |
| L16 docstring | `"""agent-tsumiki CLI."""` | `"""aidd-fv CLI."""` |

### B. パッケージ docstring（src/aidd_fv/__init__.py）

| 行 | 旧 | 新 |
|----|----|----|
| L1 | `"""agent-tsumiki package."""` | `"""aidd-fv package."""` |

### C. 設定ディレクトリパス（src/aidd_fv/services/config.py）

| 行 | 旧 | 新 |
|----|----|----|
| L140 docstring | `末尾に agent-tsumiki/config.yaml を append。` | `末尾に aidd-fv/config.yaml を append。` |
| L144 path リテラル | `base / "agent-tsumiki" / "config.yaml"` | `base / "aidd-fv" / "config.yaml"` |

### D. テスト内のディレクトリ・docstring文字列

| ファイル | 旧 | 新 |
|---------|----|----|
| tests/test_cli.py L1 docstring | `"""Smoke tests for agent-tsumiki CLI."""` | `"""Smoke tests for aidd-fv CLI."""` |
| tests/test_config_service.py L193 | `tmp_path / "agent-tsumiki" / "config.yaml"` | `tmp_path / "aidd-fv" / "config.yaml"` |
| tests/test_tui_app_pane_size.py L32, L41 | `xdg_root / "agent-tsumiki"` | `xdg_root / "aidd-fv"` |
| tests/test_tui_app_pane_size.py L278 | `isolated_xdg / "agent-tsumiki" / "config.yaml"` | `isolated_xdg / "aidd-fv" / "config.yaml"` |

### E. その他の docstring / コメント内 `agent-tsumiki`

`grep -rn "agent-tsumiki" src/aidd_fv tests` を再実行し、残存するハイフン表記を全て `aidd-fv` に置換する。

## テスト方針

- 既存の `tests/test_cli.py` のスモークテスト（CLI 起動と `--help` 出力）が `aidd-fv` 名で通ることを 005 で確認
- `tests/test_config_service.py` の XDG パス系テストが新しいディレクトリ名で通ることを 005 で確認

## 信号機

- 🔵 CLI 名と docstring: ユーザー指示の直接結果
- 🟡 設定ディレクトリ名: プロジェクト名と整合させる判断（既存ユーザー設定の移行はスコープ外）
