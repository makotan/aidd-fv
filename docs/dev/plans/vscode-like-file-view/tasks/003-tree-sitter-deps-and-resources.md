---
id: "003"
title: "tree-sitter-typescript / ruby 依存追加と highlights.scm 同梱"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: tree-sitter-typescript / ruby 依存追加と highlights.scm 同梱

## Goal

`tree-sitter-typescript` と `tree-sitter-ruby` を依存に追加し、各言語の `highlights.scm`
ファイルを `src/aidd_fv/resources/tree_sitter/<lang>/` に同梱する。これによりタスク 004
で `register_language` を呼ぶ準備を整える。

## Interfaces

```toml
# pyproject.toml dependencies 追加分
"tree-sitter-typescript>=0.23"   # 🔵 PRD §9.1
"tree-sitter-ruby>=0.23"         # 🔵 PRD §9.1

# hatchling パッケージング (もし非 .py を含めるための設定が必要なら追記)
[tool.hatch.build.targets.wheel.force-include]
"src/aidd_fv/resources" = "aidd_fv/resources"   # 🟡 wheel に scm を含めるため
```

```
src/aidd_fv/resources/                                 # 🔵 PRD §3.1 FR-2
├── __init__.py                                        # (空、importable パッケージ化)
└── tree_sitter/
    ├── __init__.py
    ├── typescript/
    │   └── highlights.scm    # tree-sitter-typescript 公式から複製 (MIT)
    └── ruby/
        └── highlights.scm    # tree-sitter-ruby 公式から複製 (MIT)

THIRD_PARTY_NOTICES.md                                 # 🟡 PRD §8.1 ライセンス出典
```

> 信号機:
> - 🔵 deps / リソースパス: PRD §3.1 / §9.1 明示
> - 🟡 hatchling 同梱設定: パッケージング詳細は PRD §3.1 では未指定だが必要

## Test Strategy

- [ ] `uv sync` 後、`python -c "import tree_sitter_typescript; import tree_sitter_ruby; print('ok')"`
      が `ok` を出力する
- [ ] `python -c "from importlib.resources import files; print(files('aidd_fv.resources.tree_sitter.typescript').joinpath('highlights.scm').read_text()[:50])"`
      で先頭 50 文字が読める (パッケージ同梱確認)
- [ ] Ruby の highlights.scm についても同様にパッケージ経由で読める
- [ ] 既存テスト (`uv run pytest`) が pass する (回帰)
- [ ] (手動) `uv build` で wheel を作り、`unzip -l dist/*.whl | grep highlights.scm` に
      typescript/ruby 両方の scm が含まれる

## Implementation Notes

- 参照すべき既存コード: `pyproject.toml`
- 実装手順:
  1. `uv add tree-sitter-typescript tree-sitter-ruby`
  2. tree-sitter-typescript リポジトリ
     (https://github.com/tree-sitter/tree-sitter-typescript) の `queries/highlights.scm`
     を取得して `src/aidd_fv/resources/tree_sitter/typescript/highlights.scm` に保存
     - tsx 用は typescript 用と共通でよい (textual の register_language も同様の運用)
  3. tree-sitter-ruby リポジトリ
     (https://github.com/tree-sitter/tree-sitter-ruby) の `queries/highlights.scm` を
     `src/aidd_fv/resources/tree_sitter/ruby/highlights.scm` に保存
  4. `src/aidd_fv/resources/__init__.py` と `tree_sitter/__init__.py` (空) を作成し
     importable にする
  5. `pyproject.toml` の hatchling 設定を確認。デフォルトの `[tool.hatch.build]` で
     `src/aidd_fv/**/*.py` 以外も同梱されるか確認、含まれない場合は
     `[tool.hatch.build.targets.wheel.force-include]` で明示する
  6. `THIRD_PARTY_NOTICES.md` (新規) に
     `tree-sitter-typescript (MIT) / tree-sitter-ruby (MIT)` の出典 URL とライセンス全文を記載
- 注意事項:
  - tree-sitter リポジトリのライセンスは MIT。コピー時に LICENSE ファイルも参照する
  - highlights.scm は数十 KB 程度。100KB を超えるならリスク再評価 (PRD §8.1)
  - `register_language` 用の `language` オブジェクト取得は
    `tree_sitter_typescript.language_typescript()` / `language_tsx()` のような関数。
    タスク 004 で実際に使うため、本タスクでは依存追加と scm 同梱まで

## Files

- 新規:
  - `src/aidd_fv/resources/__init__.py`
  - `src/aidd_fv/resources/tree_sitter/__init__.py`
  - `src/aidd_fv/resources/tree_sitter/typescript/__init__.py`
  - `src/aidd_fv/resources/tree_sitter/typescript/highlights.scm`
  - `src/aidd_fv/resources/tree_sitter/ruby/__init__.py`
  - `src/aidd_fv/resources/tree_sitter/ruby/highlights.scm`
  - `THIRD_PARTY_NOTICES.md`
- 変更:
  - `pyproject.toml` (deps + 必要なら hatchling include 設定)
  - `uv.lock`
- テスト: なし (Resource 確認は手動 + タスク 004 の単体テストでカバー)
