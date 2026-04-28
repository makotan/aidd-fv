---
id: "008"
title: "SearchResultPanel widget"
status: done
priority: 2
dependencies: ["002"]
estimated_complexity: medium
---

# Task: SearchResultPanel widget

## Goal

`SearchResultPanel(Vertical)` を実装し、`SearchResult` を受け取って `Files (n)` / `Matches (n)` の2セクションを表示する。Enterで `Jump(path, line)` メッセージを post する。エラー時はインストール手順を表示する。

## Interfaces

```python
# commands/widgets/search_result_panel.py（新規）
class SearchResultPanel(Vertical):                                      # 🔵
    DEFAULT_ID = "search-result"                                        # 🔵 PRD §5.1 #search-result

    class Jump(Message):                                                # 🔵 bubble
        def __init__(self, path: Path, line: int | None) -> None:
            self.path = path
            self.line = line                                            # 🔵 None=fileジャンプ、int=行ジャンプ
            super().__init__()

    def __init__(self, *, root: Path, id: str = DEFAULT_ID) -> None: ...

    def update(self, result: SearchResult) -> None:                     # 🔵
        """セクションを再構築。エラー時は install 手順表示に切替。"""

    def on_option_list_option_selected(self, event) -> None:            # 🔵
        """Files/Matches セクションのEnterで Jump を post。"""
```

レイアウト構造:

```
SearchResultPanel(Vertical #search-result)
├── Static "🔍 検索: <keyword>"               # ヘッダ
├── Static "Files (n)" / "Files (n+) — +K more"  # truncated時
├── OptionList #files                         # 各option=path文字列
├── Static "Matches (n)" / "Matches (n+) — +K more"
└── OptionList #matches                       # 各option=複数行表示
```

エラー時:

```
SearchResultPanel
└── Static "❌ ripgrep が見つかりません"
    "macOS:   brew install ripgrep"
    "Linux:   apt install ripgrep / dnf install ripgrep"
    "Windows: winget install BurntSushi.ripgrep.MSVC"
```

## Test Strategy

- [ ] 通常結果: Files / Matches セクションがそれぞれ件数表示で構築される
- [ ] truncated=True のとき `+N more` がセクションヘッダに付く
- [ ] 0件結果: 各セクションヘッダが `Files (0)` / `Matches (0)` で空 OptionList が表示される
- [ ] エラー結果（`error="..."`）: install手順表示に切替、Files/Matches セクションは描画されない
- [ ] FileNameHit エントリ Enter → `Jump(path=..., line=None)` が post される
- [ ] GrepHit エントリ Enter → `Jump(path=..., line=<int>)` が post される（lineは1-based）
- [ ] `update()` を続けて呼び出すと前回のオプションがクリアされ、新しい結果が表示される（古い項目が残らない）
- [ ] Match項目の表示: `path:line` ヘッダ + before2行 + matched行 + after2行 が複数行で見える

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py`（同等の `OptionList` 構成パターン）
  - `src/aidd_fv/commands/widgets/help_screen.py`（複数 Static + OptionList のレイアウト例）
- 実装のヒント:
  - OptionList の `option.id` に `f"file:{idx}"` / `f"match:{idx}"` を入れ、`update()` でindex→hit のマップを保持
  - Match表示は `Text` を使った複数行テキスト（rich.text.Text）で line番号highlight等を付けると見やすい（必須ではない）
- 注意事項:
  - レイアウトCSSは `tui_app.tcss` に追記（最低限: `#search-result { height: 1fr; }`）
  - `id="search-result"` 固定で task 009 が `query_one("#search-result")` できる前提

## Files

- 新規: `src/aidd_fv/commands/widgets/search_result_panel.py`
- 変更: `src/aidd_fv/commands/tui_app.tcss`（CSS追記）
- テスト: `tests/test_search_result_panel.py`
