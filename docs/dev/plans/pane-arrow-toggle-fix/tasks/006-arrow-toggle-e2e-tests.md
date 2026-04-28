---
id: "006"
title: "矢印ボタン操作の E2E テスト（▼▲ 対称性）"
status: pending
priority: 3
dependencies: ["002", "003", "004"]
estimated_complexity: medium
---

# Task: 矢印ボタン操作の E2E テスト（▼▲ 対称性）

## Goal

Textual Pilot を使い、ユーザー視点での「▼ で AI が縮み、▲ で元に戻る」シナリオを
E2E テストとして書く。クリック / F9 / F10 / 永続化のすべての経路を検証する。

## Test Strategy

- [ ] **メインシナリオ（ユーザー要望）**: default 状態から `#pane-arrow-down` クリックで
      `#ai` に `.collapsed` が付き、続けて `#pane-arrow-up` クリックで `.collapsed` が
      除去され元の高さに戻る
- [ ] **逆方向**: default → `▲` クリックで `#git.collapsed`、続けて `▼` で復帰
- [ ] **二段移動**: default → ▲ → ▲ で git-collapsed まで進み、▲ をさらに押しても
      no-op（ボタン disabled で押下が無視される）
- [ ] **二段移動**: default → ▼ → ▼ で ai-collapsed、▼ さらに押しても no-op
- [ ] **F9/F10 経路**: F10 押下で ai-collapsed、F9 で default に戻る
- [ ] **永続化**: ai-collapsed で再起動後、`#ai.collapsed` が復元される（既存
      `restore_pane_collapse_state` 経由）
- [ ] **Splitter ドラッグの非干渉**: 矢印ボタン上での MouseDown は Splitter のドラッグを
      開始しない（既存 `tests/test_splitter_axis.py` 相当）

## Implementation Notes

- 参照すべき既存テスト: `tests/test_pane_collapse_e2e.py`
  （旧 collapse-* ボタンの E2E）
- 旧テストは新 ID / 新アクション名へ全面更新が必要。テストケース名・assertion メッセージも
  3 ステート機械の語彙へ書き換える
- Pilot の `pilot.click("#pane-arrow-down")` / `pilot.press("f10")` を中心に書く
- 「対称性」シナリオは本 Plan の存在意義そのものなので、コメントで「ユーザー要望:
  ▼→▲ で元に戻る」と明記し、回帰防止の意図を残す

## Files

- 変更: `tests/test_pane_collapse_e2e.py` （新 ID / 新アクション名へ更新、対称性ケース追加）
- 変更（必要なら）: `tests/test_pane_collapse_persistence.py` /
  `tests/test_pane_collapse_restore.py` の ID 参照
