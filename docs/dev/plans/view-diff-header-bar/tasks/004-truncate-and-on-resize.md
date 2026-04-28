---
id: "004"
title: "左省略 truncate_path_left と on_resize 配線を実装する"
status: done
priority: 3
dependencies: ["002", "003"]
estimated_complexity: medium
---

# Task: 左省略 truncate_path_left と on_resize 配線を実装する

## Goal

長いファイルパスを `#file-view-path` の利用可能幅に合わせて **左側を省略** (`...path/to/file.py` 形式) する pure function を実装し、`_update_titlebar_path` 内で適用する。`on_resize` で利用可能幅変化時に再計算する。

## Interfaces

```python
# src/aidd_fv/commands/widgets/file_view_pane.py

# 🔵 module-level pure function (Task 001 でテスト先行)
def truncate_path_left(text: str, max_width: int, ellipsis: str = "...") -> str:
    """左側を ellipsis で省略して max_width に収める。

    実装ルール:
    - max_width <= 0 → ""
    - len(text) <= max_width → text (そのまま)
    - max_width <= len(ellipsis) → text[-max_width:] (ellipsis を入れず末尾切詰)
    - else → ellipsis + text[-(max_width - len(ellipsis)):]
    """

class FileViewPane(Widget):
    def _update_titlebar_path(self) -> None:
        """current_path / cwd / 利用可能幅から省略済み相対パスを計算し
        Static#file-view-path を update する。

        利用可能幅の計算:
        - 🟡 path_widget.region.width - 2 (padding 0 1 の左右 1 セル分)
        - 未マウント時 (region.width == 0) は省略せず生のまま set
        """

    # 🔵 新規: titlebar の利用可能幅変化時に再計算
    def on_resize(self, event: Resize) -> None:
        self._update_titlebar_path()
```

> 信号機: pure function は 🔵、利用可能幅計算は 🟡、`on_resize` 配線は 🟡。

## Test Strategy

`tests/test_truncate_path_left.py` (Task 001 で書いた純粋関数テスト) が Green になる:

- [ ] 短いパスはそのまま (`"a/b/c.py"`, max_width=20 → `"a/b/c.py"`)
- [ ] 長いパスは ellipsis + 末尾 (`"src/aidd_fv/commands/widgets/file_view_pane.py"`, max_width=25 → `"..."` で始まり末尾が `"file_view_pane.py"` を含む、長さ ≤ 25)
- [ ] ellipsis と同幅は末尾切詰 (`"abcdef"`, max_width=3 → `"def"`)
- [ ] ellipsis より狭くても末尾切詰 (`"abcdef"`, max_width=2 → `"ef"`)
- [ ] 空文字 → `""`
- [ ] max_width=0 → `""`
- [ ] max_width=-1 → `""`
- [ ] カスタム ellipsis (`"…"` 1 文字)

`tests/test_file_view_pane_titlebar.py` (Pilot) に追加:

- [ ] 長いパスを load_file → `#file-view-path` のテキストが `"..."` で始まる
- [ ] 短いパスを load_file → `#file-view-path` のテキストはそのまま (省略なし)
- [ ] `text-area` 等他 widget のリサイズで `_update_titlebar_path` が呼ばれても副作用なし (Static のテキストが安定)

実機リサイズの自動テストは Textual で書きにくいため、必要なら manual confirmation (uv run aidd-fv tui で長いパスを開いてターミナル幅を変える) で代替する 🟡。

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py` — Task 002 で追加済みの `_update_titlebar_path` を拡張
  - `textual.events.Resize` — `from textual.events import Resize` でインポート
- 実装のヒント:
  - `_update_titlebar_path` の利用可能幅計算: `path_widget = self.query_one("#file-view-path", Static)` → `available = path_widget.region.width - 2` (padding 控除)。
  - `path_widget.region.width == 0` (未マウント) のときは省略をスキップして生のテキストを set する。`on_resize` で再度呼ばれたときに正しく省略される。
  - `truncate_path_left` は **str.len ベース**で実装。Textual のテキストレンダリングは大半が cell-wide なので、char width=1 仮定で十分 (CJK 全角は表示崩れの可能性があるが、現状の他 widget も同仮定なので許容) 🟡。
  - `_update_titlebar_path` は idempotent。Static.update は内部で同一テキストなら no-op に近いので、`on_resize` で頻繁に呼ばれてもパフォーマンス問題は出ない 🔵。
- 注意事項:
  - cwd 外パスのフォールバック (`_format_relative_path` 内 try/except) は Task 002 で実装済み。`truncate_path_left` は受け取った文字列を機械的に省略するだけで cwd の有無を意識しない 🔵。
  - 実機確認のチェックリストを task report に残す (リサイズ→ティーカップ動作・dirty 表示の影響なし等)。

## Files

- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: `tests/test_truncate_path_left.py` (新規、Task 001 で作成済み) / `tests/test_file_view_pane_titlebar.py` (Task 001 で作成済み、Pilot ケース追加)
