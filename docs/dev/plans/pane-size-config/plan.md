# Plan: pane-size-config

> Source PRD: `.dcs/20260426135037_pane_size_config/prd.md` (v1.0, 2026-04-26)
> Mode: Lightweight（PRD が要件・設計・テスト戦略まで網羅済みのため Full-spec の重複生成を避けた）

## Requirements Summary

agent-tsumiki TUI の 3 ペイン (`#tree` / `#view` / `#right`) について以下を実装する。

1. **初期幅の比率配分**: 設定なし時は端末幅から `2:4:1` で `tree:view:right` を計算。下限 `tree=15 / view=20 / right=10` でクランプ。
2. **マウスドラッグリサイズ**: `tree↔view` と `view↔right` の境界に `Splitter` ウィジェットを配置。ドラッグ中に隣接ペインの `styles.width` をリアルタイム更新。
3. **永続化**: `$XDG_CONFIG_HOME/agent-tsumiki/config.yaml` (未定義時は `~/.config/agent-tsumiki/config.yaml`) に YAML で保存。スキーマ `version: 1` 固定。
4. **debounce 保存**: Splitter からの `Resized` を受信のたび 500ms タイマーをリセットし、最後のイベントから 500ms 経過後に 1 度だけ書き込み。`on_unmount` で pending を flush。
5. **異常時フォールバック**: パース失敗・スキーマ不一致・下限割れ・端末幅超過のいずれでも既定値で起動。AIChatPanel に警告 1 行表示。
6. **既存 CSS バグ修正**: `tui_app.tcss` の `#tree-placeholder` / `#git-placeholder` セレクタを実 ID `#tree` / `#git` に修正。
7. **依存固定**: `textual>=8.2,<9` に pin、`pyyaml>=6` を直接依存に追加。

非機能要件のキー値:

- `load_config()` 中央値 < 50ms（NFR-001、`pytest -m perf` 計測）
- ドラッグ応答 < 16ms 相当（NFR-001）
- Linux/macOS で XDG 準拠（NFR-003）
- 設定 I/O は `services/config.py` に集約し TUI から分離（NFR-004）

## Design Overview

### モジュール構成

```
src/agent_tsumiki/
├── services/
│   └── config.py                    [NEW] AppConfig + load/save/compute/clamp
├── commands/
│   ├── tui_app.py                   [MOD] on_mount/on_unmount/on_splitter_resized
│   ├── tui_app.tcss                 [MOD] selector 修正 + Splitter スタイル
│   └── widgets/
│       └── splitter.py              [NEW] Splitter (Static) + Resized message
└── ...
```

### インターフェース契約 (services/config.py)

```python
# 信号機: 全要素 🔵（PRD §5.3 で具体仕様確定済）

MIN_TREE_WIDTH: int = 15           # 🔵
MIN_VIEW_WIDTH: int = 20           # 🔵
MIN_RIGHT_WIDTH: int = 10          # 🔵
DEFAULT_RATIO: tuple[int, int, int] = (2, 4, 1)  # 🔵
CURRENT_VERSION: int = 1           # 🔵

@dataclass(frozen=True)
class AppConfig:                   # 🔵
    version: int
    tree_width: int | None         # None = 未保存 = 比率算出
    right_width: int | None

def get_config_path() -> Path: ...                                   # 🔵 XDG 準拠
def load_config() -> tuple[AppConfig, list[str]]: ...                # 🔵 (cfg, warnings)
def save_config(cfg: AppConfig) -> None: ...                         # 🔵 atomic write
def compute_initial_widths(
    terminal_width: int,
    ratio: tuple[int, int, int] = DEFAULT_RATIO,
) -> tuple[int, int, int]: ...                                       # 🔵 (tree, view, right)
def clamp_widths(
    tree_w: int, right_w: int, terminal_width: int,
) -> tuple[int, int]: ...                                            # 🔵 (tree, right)
```

### インターフェース契約 (widgets/splitter.py)

```python
class Splitter(Static):                                              # 🔵
    class Resized(Message):                                          # 🔵
        target_id: str
        new_width: int

    def __init__(
        self, target_id: str, min_width: int,
        max_width_fn: Callable[[], int],
        *, sign: int = +1,                                           # 🟡 左 Splitter は +1, 右は -1
        id: str | None = None,
    ) -> None: ...

    def on_mouse_down(self, event: events.MouseDown) -> None: ...    # 🔵 capture_mouse + 開始位置記録
    def on_mouse_move(self, event: events.MouseMove) -> None: ...    # 🔵 width 更新 + post_message
    def on_mouse_up(self, event: events.MouseUp) -> None: ...        # 🔵 release_mouse
```

> 🟡 `sign` パラメータ: 右 Splitter は「右ドラッグで right ペインが縮小」となるため
> `delta` 適用時に符号を反転する。PRD §5.4 の注釈で示唆された設計判断を採用。

### TuiApp 変更点 (擬似コード→実装)

PRD §5.5 の擬似コード通り。具体的には以下フィールド/メソッドを追加・変更する。

- フィールド: `_save_timer: Timer | None = None`, `_pending_config: AppConfig | None = None`
- `compose`: `Horizontal` 内に `Splitter` 2 個を tree/view 間と view/right 間に挿入
- `on_mount`: `load_config()` → `compute_initial_widths` or `clamp_widths` → `styles.width` 適用 → 警告があれば `_notify_error`
- `on_splitter_resized`: 現在の `#tree.size.width` / `#right.size.width` から `AppConfig` を組み立て、`set_timer(0.5, self._flush_save)` を rearm
- `on_unmount`: pending タイマーを停止し `_flush_save()` を直呼び

### YAML スキーマ

```yaml
version: 1
panes:
  tree_width: 30   # int >= 15
  right_width: 40  # int >= 10
```

## Task Dependency Graph

```
001-dependencies-and-css-fix
  ├──> 002-config-types-and-width-helpers
  │      └──> 003-config-load-save
  │             └──> 005-tui-app-mount-and-load
  │                    └──> 006-tui-app-debounce-save
  │                           └──> 007-e2e-and-docs
  └──> 004-splitter-widget
         └──> 005-tui-app-mount-and-load (再合流)
```

| ID | タスク | Phase | 複雑度 | 依存 |
|----|--------|-------|--------|------|
| 001 | dependencies-and-css-fix | 1 | low | — |
| 002 | config-types-and-width-helpers | 2 | low | 001 |
| 003 | config-load-save | 2 | medium | 002 |
| 004 | splitter-widget | 3 | medium | 001 |
| 005 | tui-app-mount-and-load | 4 | medium | 003, 004 |
| 006 | tui-app-debounce-save | 4 | medium | 005 |
| 007 | e2e-and-docs | 5 | low | 006 |

## Cross-Plan Dependencies

- `ai-tui-explorer` プラン（TASK-006〜014）が完了し `TuiApp` が compose する 3 ペインが存在することが前提（PRD §9.1）。
- AIChatPanel に警告表示 API (`_append_error` / `append_error`) が既に存在する想定。`TuiApp._notify_error` ヘルパを再利用する。

## 信号機サマリー

- 🔵 大半: PRD §5 で API 仕様・擬似コード・CSS 修正点が確定済
- 🟡 1 件: Splitter の `sign` パラメータ（右 Splitter のドラッグ方向反転設計）— PRD §5.4 注釈に "sign パラメータ または 専用クラス分岐" と選択肢が示されており、本プランでは `sign` 採用を選ぶ。実装簡素化のためで合理的だが組織的前例なし。
- 🔴 なし
