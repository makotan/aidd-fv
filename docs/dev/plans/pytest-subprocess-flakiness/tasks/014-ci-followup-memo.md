---
id: "014"
title: "CI 化フォローアップメモ（任意）"
status: done
priority: 5
dependencies: ["012"]
estimated_complexity: low
---

# Task: CI 化フォローアップメモ（任意）

## Goal

CI が現状未整備のため、本 Plan で得た「macOS で `pytest-forked` + OBJC env が必要」という運用知見を **CI 整備時に参照されるメモ** として残す。整備の実装は本 Plan のスコープ外。

## Interfaces

```markdown
# docs/dev/notes/ci-pytest-considerations.md
- macOS runner では OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES を環境変数で設定
- pytest-forked が必要なのは subprocess + Textual Pilot を使うテスト
- Linux runner の挙動は未検証（fork デフォルトのため macOS と異なる可能性）
- 推奨実行: `uv run pytest --tb=short`（addopts に既設定）
```

> 🟡 メモのみ。GitHub Actions YAML 等の追加は行わない。

## Test Strategy

- [ ] `docs/dev/notes/ci-pytest-considerations.md` が存在する
- [ ] 本 Plan の verify レポート (013) からリンクされている
- [ ] CI 整備が後続 Plan で計画される際の参照情報として十分（pytest-forked / OBJC env / addopts の根拠）

## Implementation Notes

- 参照すべき既存コード: `docs/dev/context.md`（CI/CD 未導入の記述）, 本 Plan の verify レポート
- 実装のヒント: 30 行以内のシンプルな箇条書きで OK
- 注意事項: GitHub Actions ワークフローを勝手に追加しない。あくまで知見のメモ

## Files

- 新規: `docs/dev/notes/ci-pytest-considerations.md`
- 変更: なし
- テスト: なし（記録タスク）
