---
id: "003"
title: "save_config で theme を YAML に書き出す（None キー省略）"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: low
---

# Task: save_config で theme を YAML に書き出す（None キー省略）

## Goal

`save_config(cfg)` が `cfg.theme` を YAML payload に反映する。`cfg.theme is None` のときは `theme` キーをまるごと省略してユーザの YAML を綺麗に保つ。`cfg.theme` が文字列のときはトップレベルに `theme: <value>` を追加する。atomic write（tempfile + os.replace）の既存仕様は変更しない。

## Interfaces

```python
# src/aidd_fv/services/config.py

def save_config(cfg: AppConfig) -> None:
    """既存シグネチャを維持。payload 構築時に theme を条件付き挿入する。

    擬似コード:
      payload = {
          "version": cfg.version,
          "panes": {...既存通り...},
      }
      if cfg.theme is not None:           # 🔵 None のときはキー省略
          payload["theme"] = cfg.theme
      # 以降の serialize / atomic write は既存ロジックそのまま
    """
```

> 信号機: 🔵（PRD §3.1.2 の受入基準で「None ならキー省略」を確定）

## Test Strategy

- [ ] `save_config(AppConfig(version=1, tree_width=30, right_width=20, theme=None))` 後、書かれた YAML に `theme:` キーが含まれない
- [ ] `save_config(AppConfig(version=1, tree_width=30, right_width=20, theme="nord"))` 後、YAML に `theme: nord` がトップレベルに含まれる（panes と同階層）
- [ ] `theme="dracula"` を save → `load_config` で `cfg.theme == "dracula"`（round-trip）
- [ ] `theme=None` を save → `load_config` で `cfg.theme is None`（round-trip）
- [ ] save 中に他プロセスが読んでも壊れない（tempfile + os.replace の atomic write 維持の確認: 既存テストが pass すること）
- [ ] 空文字 `theme=""` も save → load round-trip で `cfg.theme == ""` を維持（is not None なのでキーは出力される）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/services/config.py:242-288`（`save_config` 本体）
  - 特に payload 構築は L253-261、serialize は L262、atomic write は L264-287
- 実装のヒント:
  - `payload` を dict として組み立て、`cfg.theme is not None` のときだけ `payload["theme"] = cfg.theme` を後付けで追加する
  - `sort_keys=False` を維持しているので、theme は panes の後に出力される（trailing key）
  - `yaml.safe_dump` は str を quote 無しで出力するが、それで問題ない（読み戻しも str として解釈される）
- 注意事項:
  - `cfg.theme` の値検証はここでは行わない（dataclass の型ヒント信頼）。不正値は load 側で警告する設計
  - tempfile / os.replace の OSError ハンドリングは既存のまま

## Files

- 変更: `src/aidd_fv/services/config.py`（`save_config` payload 構築のみ）
- テスト: `tests/test_config_service.py`（save / round-trip ケース 4 件追加）
