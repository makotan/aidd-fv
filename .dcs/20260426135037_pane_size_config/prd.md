# PRD: agent-tsumiki TUI ペイン幅永続化機能

**バージョン**: 1.0
**作成日**: 2026-04-26
**対象機能**: TUI ペイン幅の初期比率設定とユーザーリサイズ結果の永続化
**ステータス**: ドラフト (実装可能)

---

## 1. エグゼクティブサマリー

### 1.1 概要
agent-tsumiki TUI の 3 ペイン構造 (左: DirectoryTree / 中: FileViewPane / 右: GitInfoPanel + AIChatPanel) について、起動時の初期幅を `2 : 4 : 1` の比率で配分し、ユーザーがマウスドラッグで調整した左右ペイン幅を XDG Base Directory 準拠の YAML 設定ファイルへ永続化、次回起動時に再現する機能を実装する。

### 1.2 背景
- 現状、`tree=30 (列固定)` / `view=1fr` / `right=40 (列固定)` の固定値構成だが、CSS のセレクタ不一致 (`#tree-placeholder` / `#git-placeholder` が実 ID `#tree` / `#git` と不整合) により tree ペインの幅指定が効いていない。
- ユーザーが好みのレイアウトに調整しても、再起動するたびに固定値に戻ってしまうため、業務効率を阻害している。
- リサイズ手段そのものが提供されていない。

### 1.3 期待成果
- 初期表示が比率ベースで端末幅に追従し、視覚的に調和のとれたレイアウトとなる。
- ユーザーが一度好みの幅に調整すれば、次回以降も同じレイアウトで起動できる。
- 既存 CSS バグの解消により、tree ペインの幅指定が正しく適用される。

---

## 2. ユーザーストーリー

### US-001: 初回起動ユーザー
- **As a** 初めて TUI を起動するユーザー
- **I want to** 端末サイズに調和した妥当な初期レイアウトを得る
- **So that** 設定ファイルなしでも違和感なく作業を開始できる

### US-002: レイアウト調整ユーザー
- **As a** TUI を日常使いするユーザー
- **I want to** ペイン境界をマウスドラッグして好みの幅に調整したい
- **So that** ファイル一覧やコード閲覧に最適な可視領域を確保できる

### US-003: 再起動ユーザー
- **As a** 過去にレイアウトを調整したユーザー
- **I want to** TUI を再起動した際、前回調整した幅が再現される
- **So that** 毎回ドラッグし直す手間を省ける

### US-004: 異常時の安定運用ユーザー
- **As a** TUI を異常終了した経験のあるユーザー
- **I want to** 設定ファイルが破損していても TUI が起動できる
- **So that** ファイル編集作業を継続できる

---

## 3. 機能要件 (MVP範囲)

### FR-001: 初期ペイン比率の自動配分
- [ ] 設定ファイルが存在しない場合、`tree : view : right = 2 : 4 : 1` の比率で初期幅を計算する
- [ ] 端末幅から実カラム数を算出 (`tree_w = floor(W * 2/7)`, `right_w = floor(W * 1/7)`, `view_w = W - tree_w - right_w`)
- [ ] 計算結果が下限値 (tree=15, view=20, right=10) を下回る場合は下限にクランプ

### FR-002: マウスドラッグによるリサイズ
- [ ] tree ペインと view ペインの境界に Splitter widget を配置
- [ ] view ペインと right ペインの境界に Splitter widget を配置
- [ ] Splitter にマウスダウン・移動・アップを実装し、ドラッグ中に隣接ペインの `styles.width` をリアルタイム更新
- [ ] 中央 view は残余 (`1fr` 相当) として、左右の幅変更に応じて自動伸縮
- [ ] ドラッグ中も下限値クランプ (tree=15, view=20, right=10) を遵守

### FR-003: 設定ファイルへの永続化
- [ ] 保存パス: `$XDG_CONFIG_HOME/agent-tsumiki/config.yaml` (未定義時は `~/.config/agent-tsumiki/config.yaml`)
- [ ] 形式: YAML、絶対カラム数で保存
- [ ] スキーマに `version: 1` を含める
- [ ] 親ディレクトリが無い場合は自動作成

### FR-004: 保存タイミング (debounce)
- [ ] Splitter からの Resized メッセージを受信のたびに保存タイマーを起動
- [ ] debounce 間隔は 500ms。連続ドラッグ中は最後のイベントから 500ms 経過後に 1 度だけ保存
- [ ] App の `on_unmount` で pending 中の保存を flush し、500ms 経過前の終了でも最後の値を保存

### FR-005: 設定ファイル読み込み
- [ ] 起動時に `on_mount` で設定ファイルを読み込む
- [ ] 値があれば `tree_width` / `right_width` を該当ペインの `styles.width` に適用
- [ ] 読み込み完了は 50ms 以内で完了する想定 (NFR-001)

### FR-006: 異常値・破損ファイルへのフォールバック
- [ ] YAML パース失敗時は既定比率 (2:4:1) で起動
- [ ] スキーマ違反 (version 不一致、必須キー欠落、型不一致) でも既定値で起動
- [ ] 値が下限を下回る場合は下限値にクランプ
- [ ] 値が端末幅を超過する場合は (端末幅 - 他ペイン下限の合計) にクランプ
- [ ] 異常検知時は AIChatPanel に "config.yaml 読み込み失敗、既定値で起動" 形式の警告を 1 行表示

### FR-007: 既存 CSS バグ修正
- [ ] `tui_app.tcss` の `#tree-placeholder` セレクタを `#tree` に修正
- [ ] `tui_app.tcss` の `#git-placeholder` セレクタを `#git` に修正
- [ ] 修正後、tree ペインの幅指定が正しく適用されることを確認

---

## 4. 非機能要件

### NFR-001: パフォーマンス
- [ ] 起動時の YAML 読み込みは **50ms 以内**で完了
- [ ] ドラッグ中の `on_mouse_move` 処理は 60fps 相当 (16ms 以内) で応答
- [ ] debounce 中の余計な YAML 書き込みが発生しないこと

### NFR-002: 堅牢性
- [ ] 設定ファイルが存在しなくても TUI 起動が成功する
- [ ] 設定ファイルが破損 (不正な YAML / 不正な値型) でも TUI 起動が成功する
- [ ] スキーマバージョンが将来変わったとき (`version != 1`) は既定値起動 + 警告

### NFR-003: 互換性
- [ ] Textual 8.2.x 系で動作 (`textual>=8.2,<9` を pyproject.toml に pin)
- [ ] PyYAML 6.x 系を直接依存に追加 (`pyyaml>=6`)
- [ ] Linux / macOS の両環境で XDG Base Directory 仕様に従ったパス解決

### NFR-004: 保守性
- [ ] 設定スキーマの変更に備えて `version` フィールドで将来のマイグレーションを許容
- [ ] config の I/O は `services/config.py` に集約し、TUI レイヤから分離

---

## 5. 技術仕様

### 5.1 アーキテクチャ概要

```
┌─────────────────────────────────────────────────────┐
│ TuiApp (App)                                        │
│  ├─ on_mount: load_config() → styles.width 適用     │
│  ├─ on_unmount: flush pending save                  │
│  └─ on_splitter_resized: debounce → save_config()   │
│                                                     │
│  compose:                                           │
│    Header                                           │
│    Horizontal                                       │
│      ├─ DirectoryTree (#tree)                       │
│      ├─ Splitter (#splitter-left)                   │
│      ├─ FileViewPane (#view)                        │
│      ├─ Splitter (#splitter-right)                  │
│      └─ Vertical (#right)                           │
│            ├─ GitInfoPanel (#git)                   │
│            └─ AIChatPanel (#ai)                     │
│    Footer                                           │
└─────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────┐
│ services/config.py                                  │
│  ├─ AppConfig (dataclass)                           │
│  ├─ get_config_path() -> Path                       │
│  ├─ load_config() -> tuple[AppConfig, list[str]]    │
│  ├─ save_config(cfg) -> None                        │
│  └─ compute_initial_widths(W) -> tuple[int,int,int] │
└─────────────────────────────────────────────────────┘
```

### 5.2 データモデル (YAML スキーマ)

```yaml
version: 1
panes:
  tree_width: 30   # 整数。最低 15
  right_width: 40  # 整数。最低 10
```

- `version`: スキーマバージョン。現状は `1` 固定。
- `panes.tree_width`: tree ペインの幅 (絶対カラム数)。
- `panes.right_width`: right ペインの幅 (絶対カラム数)。
- view ペインは保存しない (残余幅 = 端末幅 - tree - right - splitter 2 列)。

### 5.3 API 仕様 (services/config.py)

```python
from dataclasses import dataclass
from pathlib import Path

# 下限値定数
MIN_TREE_WIDTH: int = 15
MIN_VIEW_WIDTH: int = 20
MIN_RIGHT_WIDTH: int = 10

# 既定比率
DEFAULT_RATIO: tuple[int, int, int] = (2, 4, 1)

# 現行スキーマバージョン
CURRENT_VERSION: int = 1


@dataclass(frozen=True)
class AppConfig:
    """TUI レイアウト設定の不変データクラス."""
    version: int
    tree_width: int | None      # None = 未保存 = 比率から算出する
    right_width: int | None


def get_config_path() -> Path:
    """XDG Base Directory に従って config.yaml の絶対パスを返す."""


def load_config() -> tuple[AppConfig, list[str]]:
    """config.yaml を読み込み (AppConfig, warnings) を返す.

    - ファイル無し: (デフォルト AppConfig, [])
    - パース失敗 / スキーマ不一致: (デフォルト AppConfig, [警告文])
    - 値クランプ: クランプ済み AppConfig + 警告
    """


def save_config(cfg: AppConfig) -> None:
    """AppConfig を YAML として書き出す.

    親ディレクトリが無ければ作成する。書き込みは tempfile + os.replace で atomic に行う。
    """


def compute_initial_widths(
    terminal_width: int,
    ratio: tuple[int, int, int] = DEFAULT_RATIO,
) -> tuple[int, int, int]:
    """端末幅と比率から (tree, view, right) の初期幅を返す.

    各幅は下限値 (MIN_TREE_WIDTH / MIN_VIEW_WIDTH / MIN_RIGHT_WIDTH) にクランプされる。
    """


def clamp_widths(
    tree_w: int,
    right_w: int,
    terminal_width: int,
) -> tuple[int, int]:
    """端末幅と下限値に対して (tree, right) をクランプする.

    保証: tree_w >= MIN_TREE_WIDTH, right_w >= MIN_RIGHT_WIDTH,
           terminal_width - tree_w - right_w >= MIN_VIEW_WIDTH
    """
```

### 5.4 Splitter ウィジェット擬似コード

```python
# src/agent_tsumiki/commands/widgets/splitter.py
from __future__ import annotations

from textual import events
from textual.message import Message
from textual.widgets import Static


class Splitter(Static):
    """1 セル幅の縦線ウィジェット。マウスドラッグで隣接ペイン幅を変更する."""

    DEFAULT_CSS = """
    Splitter {
        width: 1;
        background: $primary 50%;
    }
    Splitter:hover {
        background: $primary;
    }
    """

    class Resized(Message):
        """Splitter からドラッグ完了を親に通知するメッセージ."""

        def __init__(self, target_id: str, new_width: int) -> None:
            super().__init__()
            self.target_id = target_id
            self.new_width = new_width

    def __init__(
        self,
        target_id: str,        # 幅を変更する隣接ペインの id
        min_width: int,        # 下限値
        max_width_fn,          # callable: () -> int (端末幅から動的算出)
        *,
        id: str | None = None,
    ) -> None:
        super().__init__("│", id=id)
        self._target_id = target_id
        self._min_width = min_width
        self._max_width_fn = max_width_fn
        self._drag_origin_x: int | None = None
        self._target_start_w: int = 0

    def on_mouse_down(self, event: events.MouseDown) -> None:
        target = self.app.query_one(f"#{self._target_id}")
        self._drag_origin_x = event.screen_x
        self._target_start_w = target.size.width
        self.capture_mouse()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._drag_origin_x is None:
            return
        delta = event.screen_x - self._drag_origin_x
        # target が左ペインなら +delta, 右ペインなら -delta になるよう
        # 呼び出し側で sign を渡す設計でもよい (本実装は左右 2 種で分岐)。
        new_w = max(self._min_width, min(self._max_width_fn(), self._target_start_w + delta))
        target = self.app.query_one(f"#{self._target_id}")
        target.styles.width = new_w
        self.post_message(self.Resized(self._target_id, new_w))

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if self._drag_origin_x is None:
            return
        self.release_mouse()
        self._drag_origin_x = None
```

> 注: 右側 Splitter (view↔right) は target=right だが、ドラッグ方向と幅の増減関係が逆 (右に動かすと right_w が減る) になるため、`sign` パラメータか専用クラス分岐で対応する。

### 5.5 TuiApp 変更点 (擬似コード)

```python
class TuiApp(App[None]):
    CSS_PATH = "tui_app.tcss"

    def __init__(self, ...):
        super().__init__()
        ...
        self._save_timer: Timer | None = None
        self._pending_config: AppConfig | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield _ExplorerTree(..., id="tree")
            yield Splitter(target_id="tree", min_width=MIN_TREE_WIDTH,
                           max_width_fn=self._max_tree_w, id="splitter-left")
            yield FileViewPane(..., id="view")
            yield Splitter(target_id="right", min_width=MIN_RIGHT_WIDTH,
                           max_width_fn=self._max_right_w, id="splitter-right")
            with Vertical(id="right"):
                yield GitInfoPanel(..., id="git")
                yield AIChatPanel(..., id="ai")
        yield Footer()

    def on_mount(self) -> None:
        cfg, warnings = load_config()
        terminal_w = self.size.width
        if cfg.tree_width is None or cfg.right_width is None:
            tree_w, _view_w, right_w = compute_initial_widths(terminal_w)
        else:
            tree_w, right_w = clamp_widths(
                cfg.tree_width, cfg.right_width, terminal_w
            )
        self.query_one("#tree").styles.width = tree_w
        self.query_one("#right").styles.width = right_w
        if warnings:
            self._notify_error("; ".join(warnings))

    def on_splitter_resized(self, event: Splitter.Resized) -> None:
        # 新幅を読み取り debounce
        tree_w = self.query_one("#tree").size.width
        right_w = self.query_one("#right").size.width
        self._pending_config = AppConfig(
            version=CURRENT_VERSION,
            tree_width=tree_w,
            right_width=right_w,
        )
        if self._save_timer is not None:
            self._save_timer.stop()
        self._save_timer = self.set_timer(0.5, self._flush_save)

    def _flush_save(self) -> None:
        if self._pending_config is None:
            return
        save_config(self._pending_config)
        self._pending_config = None
        self._save_timer = None

    def on_unmount(self) -> None:
        if self._save_timer is not None:
            self._save_timer.stop()
        self._flush_save()
```

### 5.6 CSS 変更点 (`tui_app.tcss`)

```css
/* 修正前: #tree-placeholder, #git-placeholder の不一致を修正 */
#tree {
    border: solid $primary;
    /* width は Python 側から動的に設定する */
}

#view {
    width: 1fr;
    border: solid $primary;
}

#right {
    /* width は Python 側から動的に設定する */
}

#git {
    height: 1fr;
    border: solid $primary;
}

#ai {
    height: 1fr;
    border: solid $primary;
}

/* Splitter 用スタイル */
Splitter {
    width: 1;
    background: $primary 30%;
}
Splitter:hover {
    background: $primary 80%;
}
```

### 5.7 UI/UX フロー

```
[起動]
  TuiApp.on_mount
    └─ load_config()
         ├─ ファイル存在 + 正常 → tree_width / right_width 適用
         ├─ ファイル存在 + 破損 → 既定比率適用 + AIChatPanel に警告
         └─ ファイル無し       → 既定比率適用

[リサイズ]
  ユーザーが Splitter にカーソルを合わせ、左右にドラッグ
    └─ on_mouse_down: capture_mouse + 開始位置記録
    └─ on_mouse_move: 隣接ペインの styles.width をリアルタイム更新 (クランプ付き)
    └─ on_mouse_up:   release_mouse
  各 Resized イベント
    └─ debounce 500ms 後に save_config() 呼び出し

[終了]
  TuiApp.on_unmount
    └─ pending 中の保存があれば flush
```

---

## 6. 実装計画

### 6.1 フェーズ分解

#### Phase 1: 依存追加と CSS バグ修正 (約 0.5 日)
- T-101: `uv add pyyaml` で直接依存に追加
- T-102: `pyproject.toml` の textual を `>=8.2,<9` に pin
- T-103: `tui_app.tcss` のセレクタ修正 (`#tree-placeholder` → `#tree`, `#git-placeholder` → `#git`)
- T-104: `uv sync` 後、既存テストが green であることを確認

#### Phase 2: services/config.py 実装 (約 1 日)
- T-201: `AppConfig` dataclass + 定数定義
- T-202: `get_config_path()` 実装 (XDG 準拠)
- T-203: `compute_initial_widths()` / `clamp_widths()` 実装
- T-204: `load_config()` 実装 (パース + スキーマ検証 + フォールバック)
- T-205: `save_config()` 実装 (atomic write)
- T-206: `tests/test_config_service.py` (単体テスト 10+ ケース)

#### Phase 3: Splitter widget 実装 (約 1 日)
- T-301: `commands/widgets/splitter.py` 作成 (Static 継承)
- T-302: マウスイベント (down/move/up) 実装
- T-303: `Resized` メッセージ定義 + post_message
- T-304: 左右両 Splitter のドラッグ方向対応 (sign パラメータ または 2 クラス分割)
- T-305: `tests/test_splitter_widget.py` (Pilot を使った統合テスト)

#### Phase 4: TuiApp 統合 (約 1 日)
- T-401: `compose` に Splitter 2 個を挿入
- T-402: `on_mount` で `load_config()` → 幅適用 → 警告表示
- T-403: `on_splitter_resized` で debounce 保存
- T-404: `on_unmount` で flush
- T-405: `tui_app.tcss` に Splitter スタイル追加
- T-406: `tests/test_tui_app.py` 拡張 (起動時幅反映 / 異常時フォールバック)

#### Phase 5: E2E 確認とドキュメント (約 0.5 日)
- T-501: 手動 E2E (起動 → ドラッグ → 終了 → 再起動 → 値再現)
- T-502: 端末縮小時のクランプ挙動確認
- T-503: docs/dev/context.md に新ファイル追記
- T-504: README へ設定ファイル仕様の追記 (任意)

### 6.2 依存関係グラフ

```
Phase 1 ─┬─> Phase 2 ─┐
         └─> Phase 3 ─┴─> Phase 4 ─> Phase 5
```

### 6.3 見積もりサマリー
- 合計: 約 4 人日 (テスト含む)
- リスクバッファ: 1 人日 (Textual のマウス API 挙動調整)

---

## 7. テスト戦略

### 7.1 単体テスト (`tests/test_config_service.py`)
- [ ] `get_config_path()` が `XDG_CONFIG_HOME` を尊重する (環境変数注入)
- [ ] `get_config_path()` が未定義時に `~/.config/agent-tsumiki/config.yaml` を返す
- [ ] `compute_initial_widths(70)` が `(20, 40, 10)` を返す (2:4:1 比率の検証)
- [ ] `compute_initial_widths(35)` で view が 20 を下回らないようクランプされる
- [ ] `clamp_widths(10, 5, 100)` が下限値 (15, 10) にクランプされる
- [ ] `clamp_widths(80, 80, 100)` が view 下限を保つようスケールダウンされる
- [ ] `load_config()` が無いファイルに対し既定値 + 警告 0 件を返す
- [ ] `load_config()` が破損 YAML に対し既定値 + 警告 1 件を返す
- [ ] `load_config()` が `version != 1` に対し既定値 + 警告を返す
- [ ] `save_config()` が親ディレクトリを自動作成する
- [ ] `save_config()` が atomic write (`tempfile` + `os.replace`) を行う
- [ ] roundtrip: `save_config(cfg)` → `load_config()` で同値が返る

### 7.2 統合テスト (`tests/test_splitter_widget.py`)
- [ ] Splitter が compose 時に表示される (`#splitter-left` / `#splitter-right`)
- [ ] `Pilot.click` + マウス座標移動でドラッグをシミュレートし、隣接ペインの `styles.width` が変わる
- [ ] ドラッグで下限値を下回らないこと (クランプ確認)
- [ ] `Resized` メッセージが post される

### 7.3 統合テスト (`tests/test_tui_app.py` 拡張)
- [ ] config 無しで起動した場合、`#tree.size.width` が比率計算結果に近いこと
- [ ] config 有りで起動した場合、保存値が `#tree.styles.width` に反映される
- [ ] 破損 config で起動した場合、AIChatPanel に警告メッセージが表示される
- [ ] `on_unmount` で pending 保存が flush される (`save_config` がモックで呼ばれる)

### 7.4 E2E スモーク (手動)
- [ ] TUI 起動 → tree:view:right ≒ 2:4:1 で表示
- [ ] tree-view 境界をドラッグして tree=50 → 終了 → 再起動 → tree が 50 で復元
- [ ] ターミナルを狭めても view が下限を下回らない
- [ ] config.yaml を手動で破損 → 起動成功 + 警告表示

### 7.5 パフォーマンステスト
- [ ] `pytest -m perf` で `load_config()` が 50ms 以内 (中央値) を測定

---

## 8. リスクと対策

| ID | リスク | 影響 | 確率 | 対策 |
|----|--------|------|------|------|
| R-001 | Textual 8.2.x のマウスイベント API が将来 v9 で変わる | 中 | 中 | `textual>=8.2,<9` で pin。v9 移行時は別 PR で対応 |
| R-002 | 端末リサイズ時に保存値が現在端末幅を超過 | 中 | 高 | `clamp_widths()` で `terminal_w - 他下限` にスケールダウン |
| R-003 | debounce 500ms 中の Ctrl+C で最後のドラッグが未保存 | 低 | 中 | `App.on_unmount` で pending を flush |
| R-004 | CSS バグ修正で tree 幅の挙動が変化 (auto → 列指定) | 低 | 高 | PR 説明にビジュアル差分を明記、手動 E2E 必須 |
| R-005 | YAML パースで意図しない型推論 (`version: "1"` を文字列) | 低 | 中 | `isinstance(int)` で厳格チェック、不一致は警告 + 既定値 |
| R-006 | XDG_CONFIG_HOME に書き込み権限がない | 低 | 低 | `save_config()` で OSError を catch し warning ログのみ (TUI は継続) |
| R-007 | Splitter ドラッグ中の頻繁な styles.width 更新で reflow 負荷 | 中 | 低 | ドラッグ中の update は隣接ペインのみ。view は `1fr` で自動追従 |
| R-008 | 複数プロセス同時起動時の config.yaml 競合書き込み | 低 | 低 | atomic write (tempfile + os.replace) で部分書き込みを防ぐ |

---

## 9. 依存関係と前提条件

### 9.1 前提条件
- Python >= 3.12
- Textual 8.2.x (現状 8.2.4 を確認済み)
- agent-tsumiki TUI の TASK-006 〜 TASK-014 が完了していること
- AIChatPanel に警告表示用 API (`_append_error` または `append_error`) が存在すること (既存実装に存在)

### 9.2 新規依存
- `pyyaml>=6` (直接依存化、既に transitive で 6.0.3 が解決されている)

### 9.3 バージョン固定
- `textual>=8.2,<9` に pin (現行 `>=0.80` から狭める)

### 9.4 影響を受けるファイル
- 新規: `src/agent_tsumiki/services/config.py`
- 新規: `src/agent_tsumiki/commands/widgets/splitter.py`
- 修正: `src/agent_tsumiki/commands/tui_app.py`
- 修正: `src/agent_tsumiki/commands/tui_app.tcss`
- 修正: `pyproject.toml`
- 新規: `tests/test_config_service.py`
- 新規: `tests/test_splitter_widget.py`
- 修正: `tests/test_tui_app.py` (存在すれば拡張、なければ新規)

---

## 10. 成功の指標 (KPI)

### 10.1 機能指標
- [ ] 受け入れ基準のすべてのチェックリスト項目が green
- [ ] 既存テストの regression 0 件
- [ ] 新規テストカバレッジ (services/config.py) 90% 以上

### 10.2 パフォーマンス指標
- [ ] `load_config()` の中央値 < 50ms (NFR-001)
- [ ] ドラッグ操作の応答 < 16ms (60fps 相当)

### 10.3 品質指標
- [ ] `uv run ruff check .` がエラー 0 件
- [ ] `uv run ruff format --check .` が差分 0 件
- [ ] `uv run pytest` が pass

### 10.4 ユーザー体験指標 (定性)
- [ ] 開発者が初回起動から 10 秒以内に好みの幅にリサイズし、再起動で再現できる
- [ ] config.yaml を手動編集しても TUI は壊れず警告表示で起動する

---

## 11. リリース計画

### 11.1 リリース範囲
- 単一 PR で Phase 1 〜 Phase 5 をすべて含める
- CSS バグ修正と新機能実装を同 PR に同梱 (ユーザー合意済み)

### 11.2 リリース手順
1. Feature ブランチ `feature/pane-size-config` を切る
2. Phase 1 〜 5 の commit を順次積む
3. PR 作成、CI green を確認
4. 手動 E2E テスト (E2E スモーク 4 ケース)
5. main に merge
6. CHANGELOG / README を更新 (任意)

### 11.3 ロールバック計画
- 不具合発覚時は revert commit で対応
- 設定ファイルの後方互換性: `version: 1` 固定のため将来 `version: 2` 導入時はマイグレーション関数を追加

### 11.4 段階的デプロイ (該当なし)
- CLI ツールのため A/B テストや段階リリースは不要

---

## 12. 関連ドキュメント

- [セッション インデックス](./index.md)
- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)
- 既存実装: `src/agent_tsumiki/commands/tui_app.py`
- 既存 CSS: `src/agent_tsumiki/commands/tui_app.tcss`
- 既存サービス: `src/agent_tsumiki/services/`
- プロジェクト規約: `CLAUDE.md`
- 開発コンテキスト: `docs/dev/context.md`

---

## 13. 変更履歴

| 日時 | バージョン | 変更内容 | 担当 |
|------|-----------|---------|------|
| 2026-04-26 | 1.0 | 初版作成。ラバーダックセッション (`.dcs/20260426135037_pane_size_config/`) の確定要件をもとに実装可能な PRD として整備 | Claude Code |
