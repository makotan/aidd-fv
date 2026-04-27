---
id: "002"
title: "format_changed_file_label() 純粋関数を追加"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: format_changed_file_label() 純粋関数を追加

## Goal

`ChangedFile` から OptionList Option 用の Rich `Text` を構築する純粋関数
`format_changed_file_label(cf)` を `widgets/git_info_panel.py` に追加する。
ルート直下は 1 行 / それ以外は 2 行で組み立て、ステータス記号には `STATUS_CODE_COLOR` の
色 + bold を適用する。

## Interfaces

```python
from pathlib import PurePosixPath

from rich.text import Text
from textual.style import Style

from aidd_fv.services.git_info import STATUS_CODE_COLOR, ChangedFile


# 🔵 PRD §5.3 — OptionList Option 用の Rich Text を構築する純粋関数。
def format_changed_file_label(cf: ChangedFile) -> Text:
    basename = PurePosixPath(cf.rel_path).name
    parent = PurePosixPath(cf.rel_path).parent
    color, bold = STATUS_CODE_COLOR[cf.code]
    symbol_style = Style(color=color, bold=bold)
    if parent == PurePosixPath("."):
        text = Text.assemble((cf.symbol, symbol_style), " ", basename)
    else:
        text = Text.assemble(
            (cf.symbol, symbol_style),
            " ",
            basename,
            "\n   ",
            (parent.as_posix(), "dim"),
        )
    text.no_wrap = True
    text.overflow = "ellipsis"
    return text
```

> 信号機:
> - `format_changed_file_label` シグネチャ: 🔵 PRD §5.3 で具体仕様まで明示
> - `Text.assemble` 後に `no_wrap` / `overflow` を直接代入: 🟡 既存挙動（`Text(no_wrap=True, overflow="ellipsis")` での生成）と同等の効果。Rich `Text` の公開属性なので安全。
> - 2 行目インデント `"\n   "` (3 スペース): 🔵 PRD §5.4 の表示例に準拠

## Test Strategy

新規 `tests/test_git_info_panel_format.py` または既存
`tests/test_git_info_panel_options.py` の末尾に追加（前者を推奨：純粋関数の独立テスト）。

- [ ] **ルート直下 1 行**: `ChangedFile(rel_path="README.md", code="modified", symbol="M ")` →
      返り値 `Text` の `.plain` が `"M  README.md"`、改行 (`\n`) を含まない
- [ ] **ルート直下 untracked**: `rel_path=".gitignore", code="untracked", symbol="??"` →
      `.plain == "?? .gitignore"`、`"\n" not in plain`
- [ ] **深い階層 2 行**: `rel_path="src/aidd_fv/commands/widgets/git_info_panel.py", code="modified", symbol="M "` →
      `.plain == "M  git_info_panel.py\n   src/aidd_fv/commands/widgets"`
- [ ] **2 階層**: `rel_path="tests/x.py", code="staged", symbol="A "` →
      `.plain == "A  x.py\n   tests"`
- [ ] **symbol style — modified**: `Text` の最初の span が color `#F9E2AF`, bold False
- [ ] **symbol style — staged**: 最初の span が color `#89B4FA`, bold False
- [ ] **symbol style — deleted**: 最初の span が color `#F38BA8`, bold False
- [ ] **symbol style — renamed**: 最初の span が color `#CBA6F7`, bold False
- [ ] **symbol style — untracked**: 最初の span が color `#A6E3A1`, bold False
- [ ] **symbol style — conflict (bold)**: 最初の span が color `#EBA0AC`, bold True
- [ ] **parent style dim**: 深い階層ケースで、parent 部分の span style が `"dim"` を含む
- [ ] **no_wrap / overflow**: 返り値 `text.no_wrap is True` かつ `text.overflow == "ellipsis"`

スタイル span の取り出しは `text.spans` を辿り、`span.style` （`Style` インスタンスまたは `str`）の
`color` / `bold` を確認する。`Style` の場合は `style.color.name` 等で比較、`str` の場合は
含有チェックでフォールバック。テストヘルパ `_first_styled_span(text)` を用意すると簡潔。

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py:14-23`（既存 import 群 — `Text`, `Style` の入手元）
  - `src/aidd_fv/commands/widgets/git_info_panel.py:26-33`（既存 `from aidd_fv.services.git_info import ...` — ここに `STATUS_CODE_COLOR` を追加）
  - `src/aidd_fv/services/git_info.py:102-116`（`ChangedFile` dataclass 定義）
- 実装のヒント:
  - 関数は `_HScrollOptionList` クラス定義の **直前**（モジュールトップレベル）に配置する。
    そうすれば `_HScrollOptionList` から見えるが、純粋関数として import / 単体テストもしやすい。
  - `from pathlib import PurePosixPath` を import 群に追加。
  - `Style` は既に `from textual.style import Style` で import 済（35-36 行）。
- 注意事項:
  - `Text.assemble` はタプル `(text, style)` を受け取る。style 引数は `Style` インスタンス・
    `rich.style.Style` インスタンス・文字列のいずれも可だが、`textual.style.Style`（既存 import）
    と `rich.style.Style` を取り違えない。OptionList の prompt として食わせる際は `rich.text.Text`
    がそのまま処理されるので、symbol style に渡すのは Rich 由来 / Textual 由来どちらでも実用上動く。
    既存コード（`Text(label, no_wrap=True, ...)`）が Rich `Text` を直接 OptionList に渡しているため、
    Rich 流儀（`from rich.style import Style`）に揃えるのが安全。
  - 行頭インデント `"\n   "` は **3 スペース**（symbol 2 文字 + 区切りの 1 スペース）に揃える。
    PRD §3.1 の受け入れ基準と表示例 §5.4 で同じ幅になっている。
  - 純粋関数なので副作用なし。テストでは `tmp_path` 不要。

## Files

- 新規:
  - `tests/test_git_info_panel_format.py`（純粋関数の単体テスト集約。ファイル新設で他テストの実行
    時間に影響を与えない）
- 変更:
  - `src/aidd_fv/commands/widgets/git_info_panel.py`（import 追加 + 関数追加。`refresh_status()`
    本体の置換は **003** で行う — 本タスクでは関数追加のみで既存ループは温存）
- テスト: `tests/test_git_info_panel_format.py`
