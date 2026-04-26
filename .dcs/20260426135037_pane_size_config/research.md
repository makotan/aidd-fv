# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 13:50:37

[← インデックスに戻る](./index.md)

---

## 調査1: 既存 TUI レイアウト実装の確認

**実施日時**: 2026-04-26 13:50:37
**目的**: 現状のペイン幅指定方式とリサイズ機構の有無を確認

### 調査方法
- `Read` で `src/agent_tsumiki/commands/tui.py`, `tui_app.py`, `tui_app.tcss` を確認
- `grep` で widget id とCSS セレクタ対応を検証

### 調査結果
- TuiApp.compose 内で 3 ペインを生成 (`id="tree"`, `id="view"`, `id="right"` + `id="git"`, `id="ai"`)
- CSS では `#tree-placeholder`, `#git-placeholder`, `#right`, `#view`, `#ai` を指定
- **セレクタ不一致**: `#tree-placeholder` → 実際の id は `#tree`、同様に `#git-placeholder` → `#git`
  - 結果として tree ペインの `width: 30;` が現在効いていない (Textual default の auto 動作)
  - 本作業で同時修正することにユーザー合意済み
- 永続化機構なし。リサイズ機構もなし

### 関連ファイル
- [src/agent_tsumiki/commands/tui_app.py](../../src/agent_tsumiki/commands/tui_app.py)
- [src/agent_tsumiki/commands/tui_app.tcss](../../src/agent_tsumiki/commands/tui_app.tcss)

### 結論
3 ペイン構造はそのまま流用し、CSS の比率指定への置換 + Python 側で `styles.width` を動的に書き換える方針が妥当。

---

## 調査2: Textual のマウスドラッグ・リサイズサポート

**実施日時**: 2026-04-26 13:50:37
**目的**: マウスドラッグでペイン幅を変更する実装パターンの確認

### 調査方法
- WebSearch / WebFetch (GitHub Discussions #2752)
- `uv run python -c "import textual; print(textual.__version__)"` → **8.2.4**

### 調査結果
- Textual 公式の Splitter / PanedWindow 系コンポーネントは 8.2.4 時点で **未提供**
- 実装は以下のイベントとメソッドの組み合わせで可能:
  - `on_mouse_down(MouseDown)` で `capture_mouse()` 呼出 + 開始位置記録
  - `on_mouse_move(MouseMove)` で `event.screen_offset` から差分を計算
  - `on_mouse_up(MouseUp)` で `release_mouse()`
  - `event.screen_offset` を使えば widget をまたいだドラッグも追跡可能
- 一般的な実装は「1 セル幅の Splitter widget を挟み、ドラッグ中は隣接ペインの `styles.width` を更新する」方式

### サンプルコード (Discussion #2752 から引用・改変)
```python
from textual import events
from textual.widgets import Static
from textual.geometry import Offset

class Splitter(Static):
    DEFAULT_CSS = "Splitter { width: 1; background: $primary 50%; }"

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._drag_origin = event.screen_x
        self._left_start_w = self._left.size.width
        self.capture_mouse()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if not self.has_capture:
            return
        delta = event.screen_x - self._drag_origin
        new_w = max(MIN_TREE_W, self._left_start_w + delta)
        self._left.styles.width = new_w
        self.post_message(self.Resized(new_w))

    def on_mouse_up(self, event: events.MouseUp) -> None:
        self.release_mouse()
```

### 結論
Splitter ウィジェットを内製可能。実装規模は 1 ファイル ~80 LOC 程度の見込み。

---

## 調査3: PyYAML 依存と XDG Base Directory

**実施日時**: 2026-04-26 13:50:37
**目的**: YAML パーサの可用性と設定パス解決規則を確認

### 調査方法
- `uv run python -c "import yaml; print(yaml.__version__)"` → **6.0.3 入っている**
- pyproject.toml を確認 → 直接依存ではなく `hermes-agent` 経由の transitive

### 調査結果
- PyYAML 6.0.3 は transitive で利用可能だが、**直接依存に明記すべき** (transitive 解消で消える可能性回避)
- XDG Base Directory 仕様:
  - `$XDG_CONFIG_HOME` が設定されていればそれを使用
  - 未設定時は `$HOME/.config` がデフォルト
  - 結果のパス: `$XDG_CONFIG_HOME/agent-tsumiki/config.yaml` または `~/.config/agent-tsumiki/config.yaml`

### 推奨実装
```python
import os
from pathlib import Path

def get_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        return Path(base).expanduser() / "agent-tsumiki" / "config.yaml"
    return Path.home() / ".config" / "agent-tsumiki" / "config.yaml"
```

### 結論
- `uv add pyyaml` で直接依存に追加
- パス解決は XDG 準拠で実装

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - Textual のマウスイベントで Splitter を内製可能
  - PyYAML は既にインストール済み (要明示化)
  - 既存 TuiApp 構造は最小限の改修で対応可能 (compose の widget 追加 + on_mount で読み込み + Splitter 経由で保存)

### リスク
1. **Textual バージョン依存**: マウスイベントの API が将来変わる可能性
   - 対策: 8.2.4 系で動作確認、`textual>=8.2,<9` に pin
2. **端末リサイズ時の幅崩壊**: 保存値が現在の端末幅より大きいケース
   - 対策: 読み込み時に `min(saved_w, terminal_w - sum_of_other_min_widths)` でクランプ
3. **debounce 中の異常終了**: 500ms 以内の Ctrl+C で最後のドラッグが保存されない
   - 対策: App.on_unmount で pending 保存を flush
4. **CSS バグ修正による既存挙動変化**: tree が auto から width 指定になる
   - 対策: 手動テストで挙動差を確認、PR 説明に明記

### 推奨アプローチ
1. `services/config.py` で YAML 読み書き + スキーマ検証
2. `commands/widgets/splitter.py` で Splitter widget 実装
3. `tui_app.py` の compose を `tree | splitter | view | splitter | right` に変更
4. `tui_app.tcss` を比率ベース + セレクタ修正
5. `pyproject.toml` に `pyyaml>=6` を直接依存に追加
6. テスト: services/config の単体、splitter のドラッグ統合、起動時の幅復元統合

---

*調査結果は時系列順に記録されています。*
