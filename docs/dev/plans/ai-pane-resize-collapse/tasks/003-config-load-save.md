---
id: "003"
title: "load_config / save_config に新キーの読み書きと型不正警告を実装"
status: done
priority: 1
dependencies: ["002"]
estimated_complexity: medium
---

# Task: load_config / save_config に新キーの読み書きと型不正警告を実装

## Goal

`config.yaml` の `panes` セクション直下に `git_height` / `git_collapsed` / `ai_collapsed` を読み書きする。欠落キーはデフォルト値 (None / False / False) を採用し警告を出さない (後方互換)。型不正は警告 + デフォルト値で矯正する。

## Interfaces

```python
# 新規警告定数 (services/config.py)
_WARN_GIT_HEIGHT_INVALID: str = "panes.git_height: 整数以外が指定されました。デフォルトを使用します。"
_WARN_GIT_COLLAPSED_INVALID: str = "panes.git_collapsed: 真偽値以外が指定されました。False を使用します。"
_WARN_AI_COLLAPSED_INVALID: str = "panes.ai_collapsed: 真偽値以外が指定されました。False を使用します。"


def _read_git_height(panes: dict, warnings: list[str]) -> int | None:
    """🔵 panes から git_height を厳格 int として読む (bool は弾く)。
    - キー欠落 / None        → None (後方互換)
    - _is_strict_int(v)       → 採用
    - それ以外 (bool/str 等)  → None + _WARN_GIT_HEIGHT_INVALID
    """


def _read_collapsed_flag(
    panes: dict, key: str, warn_msg: str, warnings: list[str]
) -> bool:
    """🔵 panes から git_collapsed / ai_collapsed を厳格 bool として読む。
    - キー欠落                 → False (後方互換)
    - isinstance(v, bool)      → 採用
    - それ以外                 → False + warn_msg
    """


def load_config() -> tuple[AppConfig, list[str]]:
    """🔵 既存に NEW フィールドの読み込みを追加。"""


def save_config(cfg: AppConfig) -> None:
    """🔵 panes セクションに git_height / git_collapsed / ai_collapsed を常に書く。
    - git_height: None も None として書く (yaml では `git_height: null`)
    - git_collapsed / ai_collapsed: bool そのまま書く
    """
```

> 信号機: 全 🔵（既存 `_read_right_visible` / `_is_strict_int` のパターン踏襲）

## Test Strategy

- [ ] 旧 `config.yaml` (新キー無し) を `load_config` するとデフォルト値 (None / False / False) で警告無しに読める
- [ ] `panes.git_height: 12` を読み込むと `cfg.git_height == 12`
- [ ] `panes.git_height: "12"` (str) を読み込むと `cfg.git_height is None` で `_WARN_GIT_HEIGHT_INVALID` が warnings に入る
- [ ] `panes.git_height: true` (bool) を読み込むと `cfg.git_height is None` + 警告 (bool は int サブクラスでも弾く)
- [ ] `panes.git_collapsed: true` で `cfg.git_collapsed == True`
- [ ] `panes.git_collapsed: 1` (int) は `cfg.git_collapsed == False` + `_WARN_GIT_COLLAPSED_INVALID`
- [ ] `panes.ai_collapsed: "yes"` は `cfg.ai_collapsed == False` + `_WARN_AI_COLLAPSED_INVALID`
- [ ] `save_config` 後に YAML を再読込すると新キー 3 つが panes 直下に存在する
- [ ] save → load round-trip で `git_height=None` / `git_collapsed=True` / `ai_collapsed=False` が維持される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:204-217` (`_read_right_visible` の厳格 bool 判定)
  - `src/aidd_fv/services/config.py:198-200` (`_is_strict_int` の bool 弾き)
  - `src/aidd_fv/services/config.py:309-393` (`load_config` 全体)
  - `src/aidd_fv/services/config.py:396-463` (`save_config` 全体)
- 実装のヒント:
  - `_read_collapsed_flag` を共通化することで git/ai 両方を同じ判定ロジックで処理
  - save_config の payload 構築部 (`payload["panes"] = {...}`) に新 3 キーを追加
- 注意事項: `git_height: None` を YAML に書くと `git_height: null` 表記になる。読み戻し時 None として復元されるため後方互換性を維持

## Files

- 変更: `src/aidd_fv/services/config.py`
- テスト: `tests/test_config_service.py` (新キー読込・型不正・round-trip 各シナリオ追加)
