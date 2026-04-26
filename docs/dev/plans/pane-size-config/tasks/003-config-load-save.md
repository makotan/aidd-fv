---
id: "003"
title: "config の YAML 読み書きと XDG パス解決を実装"
status: done
priority: 1
dependencies: ["002"]
estimated_complexity: medium
---

# Task: config の YAML 読み書きと XDG パス解決を実装

## Goal

`services/config.py` に `get_config_path` / `load_config` / `save_config` を追加する。XDG Base Directory 仕様準拠のパス解決、スキーマ検証、フォールバック警告、atomic write を備え、TUI 層からの I/O 集約点とする。

## Interfaces

```python
# 信号機: 全 🔵（PRD §5.3, §3 FR-003〜006）
from pathlib import Path

def get_config_path() -> Path:
    """`$XDG_CONFIG_HOME/agent-tsumiki/config.yaml` を返す。
    XDG_CONFIG_HOME 未定義時は `~/.config/agent-tsumiki/config.yaml`。"""

def load_config() -> tuple[AppConfig, list[str]]:
    """設定ファイルを読み込み (cfg, warnings) を返す。

    挙動:
      ファイル無し         → (AppConfig(version=1, tree_width=None, right_width=None), [])
      パース失敗           → (デフォルト AppConfig, ["config.yaml 読み込み失敗、既定値で起動"])
      version != 1         → (デフォルト AppConfig, ["config.yaml version 不一致、既定値で起動"])
      必須キー欠落 / 型不一致 → (デフォルト AppConfig, [警告])
      値が下限を下回る     → クランプ済み AppConfig + 警告
    """

def save_config(cfg: AppConfig) -> None:
    """AppConfig を YAML として書き出す。

    - 親ディレクトリが無ければ `mkdir(parents=True, exist_ok=True)` で作成
    - 書き込みは tempfile + os.replace で atomic
    - OSError は呼び出し側に re-raise（TUI 側で catch して警告表示）
    """
```

YAML スキーマ:

```yaml
version: 1
panes:
  tree_width: 30
  right_width: 40
```

## Test Strategy

`tests/test_config_service.py` に追加。

- [ ] `get_config_path()` が `XDG_CONFIG_HOME=/tmp/xdg` 注入時 `/tmp/xdg/agent-tsumiki/config.yaml` を返す（`monkeypatch.setenv`）
- [ ] `get_config_path()` が `XDG_CONFIG_HOME` 未定義時 `~/.config/agent-tsumiki/config.yaml` を返す（`monkeypatch.delenv`, `Path.home()` モンキーパッチ）
- [ ] `load_config()` がファイル無しに対し `(AppConfig(1, None, None), [])` を返す（tmp_path に XDG_CONFIG_HOME を向ける）
- [ ] `load_config()` が壊れた YAML（`":\n  ::"` 等）に対し既定値 + 警告 1 件を返す
- [ ] `load_config()` が `version: 2` に対し既定値 + 警告を返す
- [ ] `load_config()` が `panes` キー欠落時に既定値 + 警告を返す
- [ ] `load_config()` が `tree_width: "abc"`（型違反）で既定値 + 警告を返す
- [ ] `load_config()` が `tree_width: 5`（下限割れ）でクランプ済み AppConfig + 警告を返す
- [ ] `save_config(AppConfig(1, 30, 40))` が親ディレクトリを自動作成する（XDG 配下が空でも成功）
- [ ] `save_config()` が atomic write を行う（書き込み中の中間 tempfile が同ディレクトリに存在 → `os.replace` で最終ファイル名へ rename）。実装内部で `tempfile.NamedTemporaryFile(dir=...)` + `os.replace` を使用していることを `unittest.mock.patch` で検証 or 同期完了後 tempfile が残らないことで検証
- [ ] roundtrip: `save_config(cfg)` → `load_config()` で `(cfg, [])` が返る（version=1, tree_width=30, right_width=40）

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/services/file_io.py`（atomic write の既存パターンがあれば踏襲、無ければ `tempfile.NamedTemporaryFile(dir=parent, delete=False)` → `os.replace` で実装）
  - PRD §5.3（API 詳細）
- 実装のヒント:
  - `get_config_path()`: `os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"` をベースに `agent-tsumiki/config.yaml` を append
  - `load_config()`: `try: text = path.read_text()` → `yaml.safe_load` → 構造検証 → `AppConfig` 構築。例外は `OSError` / `yaml.YAMLError` / `KeyError` / `TypeError` を catch し既定値 + warning 文字列で返す
  - スキーマ検証: `data.get("version")` を `int` で厳格チェック、`data.get("panes", {})` の `tree_width` / `right_width` を `int` 厳格チェック（`isinstance(int)` で `bool` 弾きが必要なら `not isinstance(v, bool) and isinstance(v, int)`）
  - `save_config()`: YAML 出力は `yaml.safe_dump({"version": cfg.version, "panes": {"tree_width": cfg.tree_width, "right_width": cfg.right_width}}, sort_keys=False)`
  - 警告メッセージは固定文字列 `"config.yaml 読み込み失敗、既定値で起動"` を含めて grep 可能にする（PRD FR-006）
- 注意事項:
  - perf テスト（NFR-001: 中央値 < 50ms）は 007 で `pytest -m perf` マーカー付きで追加してもよいが、このタスクでは単体テスト優先
  - YAML パースで `version: "1"`（文字列）は厳格に拒否し警告を出す（PRD R-005）
  - Windows 想定外（PRD §9）。XDG パス解決は POSIX 前提

## Files

- 変更: `src/agent_tsumiki/services/config.py`（002 で作成済みファイルに関数追加）
- テスト: `tests/test_config_service.py`（002 で作成済みファイルにテスト追加）
