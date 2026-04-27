# Plan: theme-persistence

## Requirements Summary

aidd-fv の TUI（Textual）で Ctrl+P から選んだ配色（`App.theme`）が再起動でデフォルトに戻る問題を解消する。`AppConfig` に `theme: str | None` フィールドを追加し、変更時は既存の 500ms debounce save パイプラインに統合、起動時は `on_mount` で復元する。

- スコープ: `services/config.py`（schema/load/save 拡張）+ `commands/tui_app.py`（`on_mount` 復元・`watch_theme` 追加・既存 pending 構築箇所への `theme` 含み忘れ防止）
- 非スコープ: CLI flag `--theme`、テーマプレビュー、独自テーマ JSON 登録
- 後方互換: スキーマ `version` は 1 のまま据え置き。`theme` キー欠落の旧 yaml は警告 0 件でロード可能。

ソースPRD: `.dcs/20260427081802_theme_persistence/prd.md`

## Design Overview

### データモデル拡張

```python
@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None    # 🔵 新規追加 (None = Textual 既定)
```

### YAML スキーマ

```yaml
version: 1
panes:
  tree_width: 30
  right_width: 20
  right_visible: true
theme: nord    # 🔵 トップレベル (panes と同階層)。None のときはキー省略。
```

### load_config 挙動

- `theme` キー欠落 → `theme=None`、警告なし（後方互換）
- `theme: <str>` → そのまま採用
- `theme: null` → `None`
- `theme: <その他: int/list/dict/bool>` → `None` フォールバック + `_WARN_THEME_INVALID`

### save_config 挙動

- `cfg.theme is None` → payload に `theme` キーを含めない（YAML を綺麗に保つ）
- `cfg.theme` が文字列 → トップレベル `theme: <value>` を出力
- atomic write（tempfile + os.replace）は既存仕様維持

### TUI 統合

- `on_mount`: 既存の幅復元処理の後段で `if cfg.theme is not None: try: self.theme = cfg.theme except Exception: notify_error(...)` を追加。失敗しても起動継続。
- `watch_theme(self, old: str, new: str)`: 既存 `_pending_config` 構築 + `_restart_save_timer()` のパターンを再利用して保存をスケジュール。
- `_pending_config` 構築箇所の整合: `on_splitter_resized` と `_schedule_save_pane_state` の両方で `theme=self.theme` を含める。ヘルパ `_make_pending_config(...)` に集約することで「片方で theme が消える」事故を防ぐ。

### 信号機サマリ

- `AppConfig.theme: str | None`: 🔵（PRD 5.2 で確定、既存 right_visible パターン準拠）
- YAML トップレベル `theme` キー: 🔵（PRD 5.2 で確定）
- `_WARN_THEME_INVALID` 警告: 🔵（既存 `_WARN_*` 定数群と同一パターン）
- `_make_pending_config` ヘルパ抽出: 🟡（PRD §6 で「するとよい」と推奨。既存 2 箇所の重複を解消する内部リファクタ）
- 不正テーマ名の try/except 防御: 🔵（PRD 8.1 リスク対策で確定）

🔴 なし（PRD で全意思決定が確定済み）。

## Task Dependency Graph

```
001 (AppConfig.theme) ──┬──▶ 002 (load_config + _WARN_THEME_INVALID)
                        ├──▶ 003 (save_config theme key)
                        │
002, 003 ───────────────┴──▶ 004 (on_mount 復元)
                              │
                        004 ──▶ 005 (watch_theme + _make_pending_config 統合)
                              │
                        005 ──▶ 006 (docs/dev/context.md 追記)
```

| ID | Title | Complexity | Depends |
|----|-------|------------|---------|
| 001 | AppConfig に `theme` フィールドを追加 | low | – |
| 002 | `load_config` の `theme` 読み出しと `_WARN_THEME_INVALID` 追加 | medium | 001 |
| 003 | `save_config` の `theme` 書き出し（None キー省略） | low | 001 |
| 004 | `on_mount` での theme 復元と不正値防御 | medium | 002 |
| 005 | `watch_theme` 追加と `_make_pending_config` ヘルパ抽出 | medium | 003, 004 |
| 006 | `docs/dev/context.md` に theme schema 追記 | low | 005 |

各タスクは TDD 単位（テスト + 実装）で完結。dev-impl 1 回で完了する粒度。

## Cross-Plan Dependencies

なし（既存 `pane-size-config` / `right-pane-toggle` で確立されたパターンの拡張）。
