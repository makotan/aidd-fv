---
id: "003"
title: "textual API 依存契約テスト追加"
status: done
priority: 2
dependencies: []
estimated_complexity: medium
---

# Task: textual API 依存契約テスト追加

## Goal

`AnnotatedTextArea.render_line` 等が依存している textual 公開 API
(`gutter_width`, `Strip.divide/crop/adjust_cell_length/join/apply_style`,
`TextArea.register_language`, `TextArea.available_languages`,
`get_component_rich_style`) の存在とシグネチャを **回帰検出** する単体テストを
追加する。textual の minor バージョンアップで API が消失/変更された場合、
runtime ではなくテストで即座に検知できる状態にする。

## Interfaces

```python
# tests/test_textual_api_contract.py (新規)
"""textual 公開 API の契約テスト.

AnnotatedTextArea が依存する API が存在し、想定シグネチャで
呼出可能であることを assert する. 失敗時は textual の minor 上げ
または互換性のある wrapper の検討を促す.
"""

def test_textarea_has_gutter_width() -> None: ...                   # 🔵
def test_textarea_register_language_callable() -> None: ...        # 🔵
def test_textarea_available_languages_iterable() -> None: ...      # 🔵
def test_strip_divide_returns_list_of_strips() -> None: ...        # 🔵
def test_strip_adjust_cell_length_returns_strip() -> None: ...     # 🔵
def test_strip_join_returns_strip() -> None: ...                   # 🔵
def test_strip_apply_style_returns_strip() -> None: ...            # 🔵
def test_get_component_rich_style_accepts_default_kwarg() -> None: ...  # 🔵
```

> 信号機:
> - 🔵 各 API は `AnnotatedTextArea.render_line` で実利用しており、
>   存在しないと runtime で AttributeError になる確実な依存

## Test Strategy

- [ ] `gutter_width`: `AnnotatedTextArea("")` を生成し `gutter_width` が
      `int` で返ること. `>= 0` であること. `hasattr` だけでなく実値を assert.
- [ ] `register_language`: `callable(ta.register_language)` を assert.
      `inspect.signature(ta.register_language).parameters` から
      想定 3 引数 (name, language, query) が取れることを確認.
- [ ] `available_languages`: iterable で "python" を含むことを assert
      (textual default で含まれる想定; もし含まれないバージョンが出たら
      検出される).
- [ ] `Strip.divide([cuts])`: 単純な Strip を作って divide し、
      戻り値が list[Strip] で各要素の `cell_length` 合計が元と一致することを
      assert.
- [ ] `Strip.adjust_cell_length(n)`: 戻り値が Strip で `cell_length == n`.
- [ ] `Strip.join([s1, s2])`: 戻り値が Strip で `cell_length` が和と一致.
- [ ] `Strip.apply_style(style)`: `rich.style.Style.null()` を渡して呼び、
      戻り値が Strip であること.
- [ ] `get_component_rich_style(name, default=...)`: `default=Style.null()`
      キーワードを受理することを assert. キーワードを受理しないバージョンが
      出たら検出される.
- [ ] エッジケース: 各 API が `None` を返したり例外を投げる挙動の変化が
      assertion で明示的に分かるよう、assertion message に
      「textual の minor 上げで破綻している可能性」を記載する.

## Implementation Notes

### 参照すべき既存コード

- `src/aidd_fv/commands/widgets/annotated_text_area.py:render_line`
  (依存 API の実利用箇所)
- `tests/test_annotated_text_area_render_line.py`
  (既存 render_line テスト; 補強または分離)

### 実装のヒント

- App 起動なしで Strip / Style 単体は import して assert 可能
  (Pilot 不要).
- `AnnotatedTextArea` の `gutter_width` は App 起動なしでは値が定まらない
  可能性がある. その場合は `async with App.run_test()` で Pilot を立てて
  `query_one(AnnotatedTextArea).gutter_width` を取得する.
- `inspect.signature` を使う場合、bound method のシグネチャは self が
  既に消えているので注意する.
- 失敗時の assertion message には textual の `__version__` を含めると
  バージョン特定が容易.
  ```python
  import textual
  assert hasattr(ta, "gutter_width"), (
      f"textual {textual.__version__} で gutter_width が消失しました. "
      "minor バージョン整合を確認してください."
  )
  ```

### 注意事項

- 既存 `tests/test_annotated_text_area_render_line.py` の責務を侵食しない
  (既存テストは render_line の振る舞いに焦点; 本タスクは API 契約に焦点).
- ファイル長 500 行以内.
- ruff lint / format pass を維持.

## Files

- 新規:
  - `tests/test_textual_api_contract.py`
- 変更:
  - (なし; 既存テストは触らない)
- テスト:
  - 上記新規ファイル自身
