---
id: "002"
title: "_LANGUAGE_HINT_MAP の整備"
status: done
priority: 2
dependencies: []
estimated_complexity: low
---

# Task: _LANGUAGE_HINT_MAP の整備

## Goal

`services/file_io.py` の `_LANGUAGE_HINT_MAP` を見直し、(1) `.sh / .bash → bash`
（既存 `"shell"` を tree-sitter 命名の `"bash"` に修正）、(2) `.cjs / .mjs → javascript`
を追加して、`detect_language_hint` の語彙を textual の言語ID と整合させる。

## Interfaces

```python
# services/file_io.py
_LANGUAGE_HINT_MAP: dict[str, str] = {
    ".py":  "python",       # 🔵 既存
    ".ts":  "typescript",   # 🔵 既存
    ".tsx": "typescript",   # 🔵 既存
    ".js":  "javascript",   # 🔵 既存
    ".jsx": "javascript",   # 🔵 既存
    ".cjs": "javascript",   # 🔵 PRD FR-3 新規
    ".mjs": "javascript",   # 🔵 PRD FR-3 新規
    ".md":  "markdown",     # 🔵 既存
    ".rs":  "rust",         # 🔵 既存
    ".go":  "go",           # 🔵 既存
    ".rb":  "ruby",         # 🔵 既存
    ".json": "json",        # 🔵 既存
    ".yaml": "yaml",        # 🔵 既存
    ".yml": "yaml",         # 🔵 既存
    ".toml": "toml",        # 🔵 既存
    ".sh":  "bash",         # 🔵 PRD FR-3 修正 ("shell" → "bash")
    ".bash": "bash",        # 🔵 PRD FR-3 新規
    ".sql": "sql",          # 🔵 既存
    ".html": "html",        # 🔵 既存
    ".css": "css",          # 🔵 既存
}

def detect_language_hint(path: Path) -> str | None: ...   # 🔵 既存シグネチャ維持
```

> 信号機: 🔵 全要素 PRD §3.1 / FR-3 明示

## Test Strategy

- [ ] `detect_language_hint(Path("a.sh"))` が `"bash"` を返す
- [ ] `detect_language_hint(Path("a.bash"))` が `"bash"` を返す
- [ ] `detect_language_hint(Path("a.cjs"))` が `"javascript"` を返す
- [ ] `detect_language_hint(Path("a.mjs"))` が `"javascript"` を返す
- [ ] 既存マッピング (`.py → python`, `.ts → typescript`, `.json → json`,
      `.toml → toml`, `.yaml → yaml`) が破壊されていない (回帰)
- [ ] 大文字拡張子 (`A.SH`) も `path.suffix.lower()` 経由で `"bash"` を返す (既存挙動)
- [ ] 未知の拡張子 (`.xyz`) は `None` を返す (既存挙動)

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/services/file_io.py:69-93`
- 実装のヒント:
  - dict リテラルの並び順は意味を持たないが、PRD §5.2 と同じグルーピングが読みやすい
  - 既存の `".sh": "shell"` を変更するだけで他の参照箇所への影響は無い
    (FileContent.language_hint は str 値をそのまま TextArea.language へ渡しているだけ)
- 注意事項: 既存のテスト (もし `.sh → "shell"` を assert しているものがあれば) を `bash` に
  更新する。`grep -r "shell" tests/` で検索のこと

## Files

- 新規: なし
- 変更: `src/aidd_fv/services/file_io.py`
- テスト: `tests/test_file_io_service.py` (新規ケース追加 + `.sh` 既存ケースを `bash` に更新)
