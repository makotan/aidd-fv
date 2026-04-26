---
id: "002"
title: "TS/Ruby ハイライト E2E skip 解除"
status: done
priority: 3
dependencies: ["001"]
estimated_complexity: low
---

# Task: TS/Ruby ハイライト E2E skip 解除

## Goal

001 の修正により TS/Ruby ハイライトが実動作するようになった環境で、
`tests/test_vscode_like_file_view_e2e.py` の TS/Ruby ハイライト 2 件が
通常開発環境で skip されず、実 wheel ABI 不一致が発生する環境のみ
skip されるよう、`_tree_sitter_language_usable` のガードを必要最小限化する。

## Interfaces

```python
# tests/test_vscode_like_file_view_e2e.py
def _tree_sitter_language_usable(lang_name: str) -> bool:           # 🔵 既存ヘルパ更新
    """tree-sitter wheel と textual の API 互換性をプローブする.

    現状: AnnotatedTextArea を生成し language を実際にセットして例外を
          捕捉する実効プローブ.
    更新後: 同じロジックを維持しつつ、001 で修正した Language ラップ経由で
            プローブが True になることを期待する. 真に互換性が無い環境
            (古い tree-sitter wheel など) のみ False を返す.
    """

async def test_typescript_file_gets_syntax_highlight(...): ...      # 🔵 skip 条件は維持
async def test_ruby_file_gets_syntax_highlight(...): ...            # 🔵 skip 条件は維持
```

> 信号機:
> - 🔵 `_tree_sitter_language_usable` の呼出契約は維持し、内部判定のみ
>   001 の修正に追従させる方針

## Test Strategy

- [ ] `uv run pytest tests/test_vscode_like_file_view_e2e.py -v` を実行し、
      TypeScript / Ruby のハイライトテスト 2 件が **passed** になること
      (現環境で互換性が確保されたため).
- [ ] `text_area.language == "typescript"` (または "ruby") が assert で
      確認できる (既存テスト本体を変えない).
- [ ] エッジケース: `_tree_sitter_language_usable` が False を返す
      シミュレーション (例: `monkeypatch.setattr` で `register_language` を
      失敗させる) でも、テスト全体が **エラーではなく skip** で終わる.
- [ ] 必要に応じて、追加の検証ケース (ハイライト Strip 中に
      キーワードトークンの style が反映されているか) を 1 ケース追加可能
      (任意).

## Implementation Notes

### 参照すべき既存コード

- `tests/test_vscode_like_file_view_e2e.py:_tree_sitter_language_usable`
  (line 26 付近)
- `tests/test_vscode_like_file_view_e2e.py:test_typescript_file_gets_syntax_highlight`
  (line 94 付近)
- `tests/test_vscode_like_file_view_e2e.py:test_ruby_file_gets_syntax_highlight`
  (line 116 付近)

### 実装のヒント

- 001 が完了していれば、本タスクの実装変更はゼロまたは最小で済む可能性が
  高い (ヘルパが自動的に True を返すようになるため).
- `pytest.importorskip("tree_sitter_typescript")` は維持する
  (CI で wheel が無い環境への保険).
- 既存 skip メッセージが「`Parser` 受理可否」を明記しているため、
  001 が解決した内容に合わせて文言を更新する余地がある.

### 注意事項

- 001 の実装が無いと本タスクは完了確認できない. 必ず 001 完了後に着手する.
- 本タスクで E2E の本体 (assertion 部分) を大きく変更しない. 既存テストの
  挙動が壊れていないことを保証することが主目的.

## Files

- 変更:
  - `tests/test_vscode_like_file_view_e2e.py`
    (`_tree_sitter_language_usable` のコメント / skip メッセージ更新、
    必要なら追加 assertion)
- テスト:
  - 上記ファイル自身
