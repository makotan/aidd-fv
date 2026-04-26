---
id: "004"
title: "AnnotatedTextArea 骨組み + register_language"
status: done
priority: 2
dependencies: ["001", "003"]
estimated_complexity: medium
---

# Task: AnnotatedTextArea 骨組み + register_language

## Goal

`commands/widgets/annotated_text_area.py` を新設し、`TextArea` を継承した `AnnotatedTextArea`
の骨組みを作る。__init__ で TypeScript / Ruby の tree-sitter Language を `register_language`
し、`COMPONENT_CLASSES` と `changed_lines` reactive を宣言する。本タスクではまだ
`render_line` は override しない (タスク 007 で実装)。

## Interfaces

```python
# src/aidd_fv/commands/widgets/annotated_text_area.py (新規)
from __future__ import annotations
from importlib.resources import files
from typing import Literal

from textual.reactive import reactive
from textual.widgets import TextArea

ChangeKind = Literal["added", "modified", "deleted"]    # 🔵 PRD §5.2 (再 export)


class AnnotatedTextArea(TextArea):                       # 🔵 PRD §5.3
    """変更行マーカー付き TextArea。本タスクでは骨組みのみ。"""

    COMPONENT_CLASSES = TextArea.COMPONENT_CLASSES | {   # 🔵 PRD §5.3
        "text-area--added-line",
        "text-area--modified-line",
        "text-area--deleted-line",
    }

    changed_lines: reactive[dict[int, ChangeKind]] = reactive(  # 🔵 PRD §5.3
        dict, init=False
    )

    def __init__(self, *args, **kwargs) -> None:                # 🔵 PRD FR-2
        super().__init__(*args, **kwargs)
        self._register_extra_languages()

    def _register_extra_languages(self) -> None:                # 🔵 PRD FR-2
        """tree-sitter-typescript / ruby を register_language する。

        - tree-sitter ロード失敗 / モジュール不在 → 例外を握り潰し plain text fallback
        - 同じ言語を複数回 register しても textual 側で idempotent
        """
        try:
            import tree_sitter_typescript as tst
            import tree_sitter_ruby as tsr

            ts_lang = tst.language_typescript()      # 🟡 tree-sitter-typescript の API
            tsx_lang = tst.language_tsx()            # 🟡 同上
            rb_lang = tsr.language()                 # 🟡 tree-sitter-ruby の API

            ts_q = files("aidd_fv.resources.tree_sitter.typescript").joinpath(
                "highlights.scm"
            ).read_text(encoding="utf-8")
            rb_q = files("aidd_fv.resources.tree_sitter.ruby").joinpath(
                "highlights.scm"
            ).read_text(encoding="utf-8")

            self.register_language("typescript", ts_lang, ts_q)   # 🔵 textual API
            self.register_language("tsx", tsx_lang, ts_q)         # 🔵 PRD FR-2
            self.register_language("ruby", rb_lang, rb_q)         # 🔵 PRD FR-2
        except Exception:                                          # 🟡 NFR-005 fallback
            # tree-sitter wheel が無い / .scm 読込失敗 → plain text 動作維持
            return

    def watch_changed_lines(                                       # 🟡 textual reactive pattern
        self,
        old: dict[int, ChangeKind],
        new: dict[int, ChangeKind],
    ) -> None:
        """changed_lines が更新されたら refresh() を呼んで再描画。
        タスク 007 で render_line と組み合わせ意味を持つ。"""
        self.refresh()
```

> 信号機:
> - 🔵 PRD §5.3 で明示された API
> - 🟡 tree-sitter-typescript の関数名 (`language_typescript()` / `language_tsx()`)
>   と tree-sitter-ruby の `language()` は実環境で要確認。違う場合は試行錯誤
> - 🟡 watch_changed_lines は textual の reactive watcher 命名規約 (PRD では暗黙)

## Test Strategy

- [ ] `from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea`
      が成功する (import エラー無し)
- [ ] `AnnotatedTextArea("")` インスタンス化が成功する (tree-sitter 環境あり時)
- [ ] tree-sitter モジュール不在をシミュレート (monkeypatch で ImportError) しても
      インスタンス化は成功し、`available_languages` には typescript / ruby を含まない
- [ ] tree-sitter 環境ありなら、インスタンス化後に
      `text_area.available_languages` が `typescript` / `tsx` / `ruby` を含む
- [ ] `text_area.changed_lines = {1: "added"}` を代入後、`watch_changed_lines` が呼ばれ
      `refresh` がスケジュールされる (Pilot 経由でも可)
- [ ] 編集機能 (text 代入、cursor 移動) が `TextArea` と同じく動作する (継承維持確認)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:97-103` (TextArea 利用箇所)
  - textual の `TextArea.register_language` 公式ドキュメント
  - タスク 003 で同梱した `src/aidd_fv/resources/tree_sitter/...`
- 実装のヒント:
  - register_language は **インスタンスメソッド** (クラスメソッドではない)。
    `__init__` で呼ぶことで本インスタンスにのみ言語追加される
  - `_register_extra_languages` は分離してテスト時に monkeypatch しやすくする
  - tree-sitter のグローバル wheel が古いと `language_typescript()` が無いことがある。
    例外で握り潰し fallback (NFR-005)
- 注意事項:
  - `render_line` の override は **タスク 007 で実装**。本タスクでは触らない
  - `COMPONENT_CLASSES` の集合演算 `|` は textual 標準パターン

## Files

- 新規: `src/aidd_fv/commands/widgets/annotated_text_area.py`
- 変更: なし
- テスト: `tests/test_annotated_text_area.py` (新規、Pilot ベース or 直接インスタンス化)
