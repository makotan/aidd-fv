---
id: "002"
title: "load_config の theme 読み出しと _WARN_THEME_INVALID 追加"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: load_config の theme 読み出しと _WARN_THEME_INVALID 追加

## Goal

`load_config` がトップレベル `theme` キーを読み、`str` のみ採用、それ以外（int/list/dict/bool）は `_WARN_THEME_INVALID` 警告 + `None` フォールバック、`null` と欠落は警告なしで `None` とする。後方互換（旧 yaml）を完全維持する。

## Interfaces

```python
# src/aidd_fv/services/config.py

# 🔵 新規警告定数 (PRD §3.1.3)
_WARN_THEME_INVALID: str = "config.yaml の theme は文字列である必要があります"


def load_config() -> tuple[AppConfig, list[str]]:
    """既存の戻り値型を維持。トップレベル theme キーを追加で読む。

    新規ロジック (panes 検証の後段に挿入):
      - data.get("theme") を取得
      - キー欠落 / None      → theme=None, 警告なし          🔵
      - isinstance(v, str)   → theme=v, 警告なし             🔵
      - その他 (bool, int, list, dict 等) → theme=None,
                              warnings.append(_WARN_THEME_INVALID)  🔵
    """
```

> 信号機: 全 🔵（PRD §3.1.3 の受入基準で完全に仕様化済み）

## Test Strategy

- [ ] `theme` キー無しの旧 yaml が `_WARN_*` を 1 件も追加せずロードでき `cfg.theme is None`（後方互換）
- [ ] `theme: nord` が `cfg.theme == "nord"`、警告 0 件
- [ ] `theme: null` で `cfg.theme is None`、警告 0 件
- [ ] `theme: 123` で `_WARN_THEME_INVALID` が warnings に含まれ `cfg.theme is None`
- [ ] `theme: [a, b]` で `_WARN_THEME_INVALID` + `cfg.theme is None`
- [ ] `theme: {a: 1}` で `_WARN_THEME_INVALID` + `cfg.theme is None`
- [ ] `theme: true` で `_WARN_THEME_INVALID` + `cfg.theme is None`（bool は文字列でないため拒否）
- [ ] `theme: ""` で `cfg.theme == ""`（空文字も str 扱い、Textual 側で例外を出させ on_mount で防御する設計）
- [ ] 既存 panes ロジックの `_WARN_SCHEMA_INVALID` / `_WARN_VALUE_CLAMPED` テストが theme 追加後も pass

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:175-239`（`load_config` 本体）
  - `src/aidd_fv/services/config.py:124-129`（既存 `_WARN_*` 定数）
  - `src/aidd_fv/services/config.py:153-155`（`_is_strict_int` の bool 弾きパターン参考）
- 実装のヒント:
  - panes 検証 → `right_visible` 読み込みの後、`AppConfig` 構築前に theme 読み出しを挿入する
  - `isinstance(v, str)` のみ採用（bool は str ではないので自然に弾かれる）
  - 警告メッセージはモジュール定数として定義（既存 `_WARN_*` の grep 可能パターンに従う）
  - `theme` セクションのスキーマ違反は警告のみ。`_DEFAULT_CONFIG` 全体には fallback しない（panes 部分は有効なまま読み続ける）
- 注意事項:
  - `data.get("theme")` で `None` を返した時点で「キー欠落」と「明示 null」が区別不可能になるが、PRD §3.1.3 の受入基準ではどちらも「警告なしで None」なので問題ない
  - 旧 yaml に theme キーが無い既存テストが警告 0 件で pass することを必ず確認

## Files

- 変更: `src/aidd_fv/services/config.py`（`_WARN_THEME_INVALID` 定数追加 / `load_config` ロジック拡張）
- テスト: `tests/test_config_service.py`（theme 読み出しケース 7 件追加）
