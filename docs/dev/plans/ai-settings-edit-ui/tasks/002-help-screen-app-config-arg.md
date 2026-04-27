---
id: "002"
title: "HelpScreen に app_config 引数を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: HelpScreen に app_config 引数を追加

## Goal

`HelpScreen.__init__` に **キーワード専用 + デフォルト None** の `app_config: AppConfig | None = None` を追加する (PRD §5.3)。Save 時に AI 以外のフィールド (version / panes / theme) を破壊しないため、フォーム保存経路で `dataclasses.replace(app_config, ai=new_ai)` のベースとして使う。`app_config is None` のときは Save ハンドラ内で `load_config()` 経由で読み直すフォールバックを後続タスクで実装可能なように、本タスクではコンストラクタの受領と保持のみを行う。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py
from aidd_fv.services.config import AIConfig, AppConfig   # 🔵 AppConfig 追加 import

class HelpScreen(ModalScreen[None]):
    def __init__(
        self,
        current_pane: Widget | None = None,
        *,
        agent: AIAgent | None = None,
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
        app_config: AppConfig | None = None,     # 🔵 新設 (後方互換 None 許容)
    ) -> None: ...
```

- 内部状態 `self._app_config: AppConfig | None` を保持。後続タスク 007 で参照する。

## Test Strategy

- [ ] 引数を一切渡さない `HelpScreen()` が従来通り生成できる (既存テスト互換 / NFR-005)
- [ ] `HelpScreen(app_config=cfg)` で生成すると `helpscreen._app_config is cfg` になる
- [ ] `app_config` を渡さない場合 `helpscreen._app_config is None` になる
- [ ] `app_config` がキーワード専用引数として宣言されている (位置引数として渡すと TypeError)
- [ ] 既存の `_render_ai_tab` テスト (Static/Label 検証) は本タスクの変更で破綻しない (Phase 1 のみで UI 変更を含めない)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/help_screen.py` 113–144 行 (`HelpScreen.__init__`)
  - `src/aidd_fv/services/config.py` (`AppConfig` フィールド構成)
- 実装のヒント:
  - `*` 後ろに追加してキーワード専用化を維持
  - `super().__init__()` の前後関係は既存と同じ
  - 本タスクでは UI 変更 (フォーム化) は行わない。属性受領のみ
- 注意事項:
  - `app_config is None` のときの fallback 挙動（`load_config()` 再読込）は後続タスク 007 (Save ハンドラ) のスコープ。ここでは属性に None のまま保持する

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/help_screen.py`
- テスト: `tests/test_help_screen.py` (新規ケース追加 — `app_config` 引数の保持と後方互換)
