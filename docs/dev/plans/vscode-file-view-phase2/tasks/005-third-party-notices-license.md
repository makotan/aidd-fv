---
id: "005"
title: "THIRD_PARTY_NOTICES.md にライセンス全文と取得情報を追加"
status: done
priority: 4
dependencies: []
estimated_complexity: low
---

# Task: `THIRD_PARTY_NOTICES.md` にライセンス全文と取得情報を追加

## Goal

同梱している `tree-sitter-typescript` / `tree-sitter-ruby` の
`highlights.scm` について、`THIRD_PARTY_NOTICES.md` に以下を確実に記載する。

1. 各リポジトリの **MIT LICENSE 全文** が upstream の現行ファイルと一致.
2. 同梱した `highlights.scm` の **commit ハッシュ** と **取得日付**
   (raw URL を `.../<commit>/queries/highlights.scm` 形式で記載).

## Interfaces

```markdown
<!-- THIRD_PARTY_NOTICES.md (差分) -->
## tree-sitter-typescript

- Source: https://github.com/tree-sitter/tree-sitter-typescript
- License: MIT
- Bundled file(s):
  - `src/aidd_fv/resources/tree_sitter/typescript/highlights.scm`
    - Commit: `<sha>`                                            <!-- 🔵 追加 -->
    - Retrieved: `2026-04-26`                                    <!-- 🔵 追加 -->
    - Raw URL: https://raw.githubusercontent.com/tree-sitter/tree-sitter-typescript/<sha>/queries/highlights.scm
- LICENSE 本文 (upstream の LICENSE と一致):
  ```
  <MIT 全文; WebFetch で取得した最新文面で更新>
  ```

## tree-sitter-ruby
(同様の構成で commit / retrieved / raw URL を追加)
```

> 信号機:
> - 🔵 commit hash と raw URL の追加方針 (再現性確保のため必須)
> - 🟡 LICENSE 全文の差分確認 (現行ファイルが upstream と一致するか
>   WebFetch で照合する)

## Test Strategy

- [ ] WebFetch で以下を取得:
      - `https://raw.githubusercontent.com/tree-sitter/tree-sitter-typescript/master/LICENSE`
      - `https://raw.githubusercontent.com/tree-sitter/tree-sitter-ruby/master/LICENSE`
      - 各 `queries/highlights.scm` の最新 commit (GitHub API
        `https://api.github.com/repos/tree-sitter/tree-sitter-typescript/commits?path=queries/highlights.scm&per_page=1`)
- [ ] 取得した LICENSE 全文と現行 `THIRD_PARTY_NOTICES.md` の LICENSE
      ブロックを diff し、差異があれば更新.
- [ ] commit ハッシュと取得日付 (2026-04-26) を各セクションに追記.
- [ ] 同梱済み `highlights.scm` の内容と raw URL の内容を比較し、
      内容が一致しない場合 (upstream 更新後) は更新方針を Notes に記載
      (本タスクでの再ダウンロードは任意; 一致情報の記載が必須).
- [ ] エッジケース: GitHub の rate limit / ネットワーク不通時は WebFetch
      失敗を許容し、commit ハッシュは「unknown (取得失敗 / 後続フォローアップ)」
      と一時記載してもよい. ただし完了条件は最低 1 回の WebFetch 成功.

## Implementation Notes

### 参照すべき既存コード

- `THIRD_PARTY_NOTICES.md` (現状: ライセンス全文は記載済 / commit hash
  と取得日付が未記載)
- `src/aidd_fv/resources/tree_sitter/typescript/highlights.scm`
- `src/aidd_fv/resources/tree_sitter/ruby/highlights.scm`

### 実装のヒント

- WebFetch の引数:
  - URL: `https://api.github.com/repos/tree-sitter/tree-sitter-typescript/commits?path=queries/highlights.scm&per_page=1`
  - prompt: 「最新コミットの sha と committer.date を抽出して返してください」
- commit ハッシュは短縮形ではなく full SHA (40 文字) で記載すると再現性が
  高い.
- 取得日付は ISO 8601 (`2026-04-26`).
- LICENSE 文面の Copyright 行 (年・著者名) が upstream で更新されている
  可能性があるため要確認.

### 注意事項

- `THIRD_PARTY_NOTICES.md` は配布物 (sdist/wheel) に含まれる. 著作権表記は
  正確である必要がある.
- 本タスクではコード変更ゼロ. ドキュメント更新のみ.
- 500 行ルール / ruff は対象外 (Markdown).

## Files

- 変更:
  - `THIRD_PARTY_NOTICES.md`
- テスト:
  - (該当なし; ドキュメント更新のため)
