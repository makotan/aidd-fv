---
id: "001"
title: "Red: 純粋関数と新レイアウト invariants をテストで pin する"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: Red: 純粋関数と新レイアウト invariants をテストで pin する

## Goal

- 左省略 helper (`truncate_path_left`) と相対パス計算 (`_format_relative_path`) を pure function として unit test できる契約を pin する。
- 新 widget ツリー (titlebar 行 + tabs 行) の可視性・配置 invariant を Pilot ベースの Red ガードとして固める。

実装前にすべて落ちる（Red）状態を作る。Task 002〜004 で順次 Green に転じる。

## Interfaces

```python
# 🔵 module-level pure function (実装は Task 002 / 004 で追加)
# 配置: src/aidd_fv/commands/widgets/file_view_pane.py のモジュールトップ
def truncate_path_left(text: str, max_width: int, ellipsis: str = "...") -> str:
    """左側を ellipsis で省略して max_width に収める。

    - len(text) <= max_width → そのまま返す
    - max_width <= len(ellipsis) → text[-max_width:] (ellipsis を入れず末尾切詰)
    - else → ellipsis + text[-(max_width - len(ellipsis)):]
    - max_width <= 0 → ""
    """

# 🔵 module-level pure function (実装は Task 002 で追加)
def _format_relative_path(current: Path | None, cwd: Path) -> str:
    """cwd 相対パスを返す。

    - current is None → ""
    - current が cwd 配下 → str(current.relative_to(cwd))
    - cwd 外 (ValueError) → str(current) (絶対パスフォールバック)  # 🔴
    """
```

```python
# 🔵 新レイアウトの widget ツリー invariant (Task 002+003 完了で Green)
# - FileViewPane 直下に Horizontal#file-view-titlebar と TabbedContent#tabs が "兄弟"
# - #file-view-titlebar.region.height == 1
# - #file-view-path (Static) は #file-view-titlebar の子
# - #history-buttons は #file-view-titlebar の子 (親が変わる)
# - #tabs.region.width == #view content area 全幅 (border のみ控除)
# - 履歴ボタンとタブヘッダ行は Y 座標が異なる (非重複)
```

> 信号機: pure fn は 🔵、レイアウト invariant も 🔵 (既存 `test_file_view_pane_tabs_visible.py` の Red ガードと同形式)。

## Test Strategy

`tests/test_truncate_path_left.py` (Pilot 不要):

- [ ] `truncate_path_left("a/b/c.py", 20) == "a/b/c.py"` — 短いのでそのまま
- [ ] `truncate_path_left("src/aidd_fv/commands/widgets/file_view_pane.py", 25)` の戻り値が
  - 長さ ≤ 25
  - `"..."` で始まる
  - 末尾が `"file_view_pane.py"` を含む
- [ ] `truncate_path_left("abcdef", 3) == "def"` — ellipsis と同幅なら ellipsis を入れず末尾切詰
- [ ] `truncate_path_left("abcdef", 2) == "ef"` — ellipsis より狭い場合も末尾切詰
- [ ] `truncate_path_left("", 10) == ""` — 空文字
- [ ] `truncate_path_left("abc", 0) == ""` — max_width 0
- [ ] `truncate_path_left("abc", -1) == ""` — 負の幅
- [ ] カスタム ellipsis: `truncate_path_left("abcdefg", 5, ellipsis="…") == "…defg"` (1 文字省略記号)

`tests/test_file_view_pane_titlebar.py` (Pilot, xdist_group: `textual_tui_app_e`):

- [ ] `query_one("#file-view-titlebar")` が存在し、`region.height == 1`
- [ ] `query_one("#file-view-path", Static)` が存在し、初期テキストは `""`
- [ ] `query_one("#history-buttons")` の親が `#file-view-titlebar` (`parent.id == "file-view-titlebar"`)
- [ ] `query_one("#tabs", TabbedContent)` の親が `FileViewPane` 直下 (titlebar の **兄弟**)
- [ ] `tabs.region.width >= view.content_region.width - 1` — 履歴ボタン分の控除なし、border のみ
- [ ] `load_file(tmp_path / "foo.txt")` (cwd=tmp_path) 後、`#file-view-path` のテキストが `"foo.txt"`
- [ ] サブディレクトリ: `load_file(tmp_path / "sub" / "bar.py")` 後、`"sub/bar.py"` (POSIX) または OS 区切りでの相対パス
- [ ] `clear()` 後、`#file-view-path` のテキストが `""`
- [ ] `set_cwd(tmp_path / "sub")` で `_current_path` を変えずに titlebar が再計算される (cwd 切替で相対パスが変わる)
- [ ] 履歴ボタンとタブヘッダの **Y 座標非重複**: `back.region.y < tabs_header.region.y` (titlebar が tabs の上)

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_file_view_pane_tabs_visible.py` — Red ガードのテンプレートとして同形式を踏襲
  - `tests/test_file_view_pane_layout.py` — Pilot で region 座標を取る既存パターン (`run_test()` + `wait_for_idle`)
  - `tests/conftest.py` — `make_tui_app` / `tmp_path` フィクスチャがあれば再利用
- 実装のヒント:
  - 純粋関数テストは Pilot 不要なので別ファイルに切る (実行が速い)。
  - Pilot テストの xdist_group は他の TUI テストと統一 (`textual_tui_app_e` 等、リポジトリ既定の値を確認)。
  - 初期テキスト `""` のアサートでは、空文字列と空白文字列を区別する (`text == ""` で strict)。
- 注意事項:
  - **このタスクで pin する invariant は今後の回帰防止の柱になる**。曖昧表現を避け、具体的な振る舞いで書く。
  - 純粋関数の import は Task 002 完了後に効くため、Task 001 単体ではテストが ImportError で落ちる。これは想定動作。

## Files

- 新規: `tests/test_truncate_path_left.py`
- 新規: `tests/test_file_view_pane_titlebar.py`
- 変更: なし (既存実装は Task 002〜004 で対応)
- テスト: 上記 2 つの新規ファイル
