---
id: "001"
title: "tree-sitter API 互換調査と PyCapsule ラップ実装"
status: done
priority: 1
dependencies: []
estimated_complexity: high
---

# Task: tree-sitter API 互換調査と PyCapsule ラップ実装

## Goal

`tree-sitter-typescript` / `tree-sitter-ruby` が返す `PyCapsule` を
`tree_sitter.Language(capsule, name)` でラップして
`AnnotatedTextArea._register_extra_languages` から `register_language` に
渡し、textual の `Parser(self.language)` 経路で TypeError を発生させずに
TS/Ruby のシンタックスハイライトを実動作させる。

## Interfaces

```python
# src/aidd_fv/commands/widgets/annotated_text_area.py
class AnnotatedTextArea(TextArea):
    def _register_extra_languages(self) -> None:                    # 🔵 既存メソッドを更新
        """tree-sitter-typescript / ruby を register_language する.

        - tst.language_typescript() / tst.language_tsx() / tsr.language() は
          PyCapsule を返す → tree_sitter.Language(capsule, name) でラップ
          してから register_language に渡す.                          # 🔵 本タスクで追加
        - tree-sitter wrapper のバージョン差異 (Language の引数順序や
          required-keyword 化) に備え、最低 1 つの fallback パスを持つ. # 🟡 推測
        - 失敗時は plain text fallback (NFR-005 維持).                  # 🔵 既存契約
        """
```

```python
# tests/test_vscode_like_file_view_e2e.py (補助のみ)
def _tree_sitter_language_usable(lang_name: str) -> bool:           # 🔵 既存ヘルパ
    # 本タスク完了後はこのヘルパが True を返す環境が増える想定.
    # 本ヘルパ自体のシグネチャは変えない (002 で skip ガードを最小化).
```

> 信号機:
> - 🔵 `tree_sitter.Language(capsule, name)` でラップする方針 (verify レポートと
>   今回の調査タスクで決定したコア戦略)
> - 🟡 wrapper バージョン互換 fallback (実環境で API 形が違う場合への備え)
> - 🔴 (該当なし)

## Test Strategy

- [ ] `tree_sitter` Python wrapper がインストールされている環境で
      `AnnotatedTextArea("")` を生成 → `available_languages` に "typescript",
      "tsx", "ruby" が含まれることを assert する単体テスト
      (新規 `tests/test_annotated_text_area_register_language.py` か既存
      `tests/test_annotated_text_area.py` に追加).
- [ ] 同テストで `ta.language = "typescript"` を実際に設定し例外が出ない
      ことを assert (`_tree_sitter_language_usable` のロジックを単体で確認).
- [ ] 失敗系: `tree_sitter_typescript` が import 失敗するケースを
      monkeypatch でシミュレートし、例外を握り潰して plain text に fallback
      することを確認 (NFR-005 維持の回帰テスト).
- [ ] エッジケース: `tree_sitter.Language` が `TypeError` を上げるバージョンで
      実行された場合、握り潰されて他の言語登録には影響しないこと.

## Implementation Notes

### 参照すべき既存コード

- `src/aidd_fv/commands/widgets/annotated_text_area.py:_register_extra_languages`
  (現行は capsule を直接 register_language に渡している)
- `tests/test_vscode_like_file_view_e2e.py:_tree_sitter_language_usable`
  (実効性プローブのロジック)
- `pyproject.toml` の `textual[syntax]>=8.2,<9` /
  `tree-sitter-ruby>=0.23` / `tree-sitter-typescript>=0.23` 行
  (バージョン pin の現状)

### 実装のヒント (アプローチ候補)

調査と試行錯誤を以下の順で行うことを推奨:

1. **textual ソース読み**: `.venv/lib/python3.12/site-packages/textual/document/
   _syntax_aware_document.py` (または同等のパス) を Read し、
   `Parser(self.language)` 呼出時に何型を期待しているか確認する.
   - `tree_sitter.Language` インスタンスを期待しているなら方針 A で確定.
2. **方針 A: Language ラップ** (本命)
   ```python
   from tree_sitter import Language
   ts_lang = Language(tst.language_typescript(), "typescript")
   tsx_lang = Language(tst.language_tsx(), "tsx")
   rb_lang = Language(tsr.language(), "ruby")
   self.register_language("typescript", ts_lang, ts_q)
   ...
   ```
   - `tree-sitter` python wrapper のバージョンによって
     `Language(capsule, name)` か `Language(name, capsule)` か
     `Language(ptr=capsule, name=name)` (キーワード必須) かが変わる可能性が
     ある. try / except TypeError で順に試すか、`inspect.signature` で
     判定する.
3. **方針 B: バージョン pin 追加**
   - `uv add 'tree-sitter>=0.23,<0.24'` などで直接 pin する.
   - `pyproject.toml` の依存追加は **手編集禁止**, `uv add` 経由で行う
     (CLAUDE.md ルール).
4. **方針 C: textual バージョン整合**
   - 上記でも解決しない場合、`textual[syntax]` の minor を上げる/下げる.
   - 大量の互換問題を引き起こすため最終手段.

### 注意事項

- NFR-005 (plain text fallback) を壊さない. 例外は今まで通り握り潰す.
- ファイル長は 500 行以内を維持 (現状 162 行なので余裕あり).
- ruff の lint / format pass を維持.
- `register_language` を呼ぶ順序を変更しない (typescript → tsx → ruby).

## Files

- 新規:
  - (任意) `tests/test_annotated_text_area_register_language.py`
    (既存ファイル拡張で代用可)
- 変更:
  - `src/aidd_fv/commands/widgets/annotated_text_area.py`
    (`_register_extra_languages` を更新)
  - `pyproject.toml` (必要な場合のみ `uv add` でバージョン pin)
- テスト:
  - `tests/test_annotated_text_area.py` 追補 or 新規ファイル
