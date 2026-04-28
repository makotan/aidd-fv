---
id: "006"
title: "tui_app.tcss に .collapsed / #ai-header / Splitter axis Y スタイル追加"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: low
---

# Task: tui_app.tcss に .collapsed / #ai-header / Splitter axis Y スタイル追加

## Goal

`tui_app.tcss` に以下の CSS を追加する:

1. `.pane-title` クラス (`#ai-header` および既存 `#git-header` 用統一スタイル)
2. `#git.collapsed` / `#ai.collapsed` セレクタで内部子要素を `display: none` し、ペイン高さを 3 行 (border 2 + コンテンツ 1) に固定
3. `#splitter-vertical-right` の Y 軸用スタイル (`width: 1fr; height: 1`)

## Interfaces

```css
/* 🔵 ペインタイトル統一スタイル */
.pane-title {
    height: 1;
    background: $primary 20%;
    color: $text;
    padding: 0 1;
}

/* 🔵 折りたたみ: ペイン高さ 3 行固定、子要素を非表示 */
#git.collapsed {
    height: 3;
}
#git.collapsed > * {
    display: none;
}
#git.collapsed > #git-header {
    display: block;  /* タイトルだけ残す */
}

#ai.collapsed {
    height: 3;
}
#ai.collapsed > * {
    display: none;
}
#ai.collapsed > #ai-header {
    display: block;
}

/* 🔵 Y 軸 Splitter (PRD §5.4) */
#splitter-vertical-right {
    width: 1fr;
    height: 1;
}
#splitter-vertical-right Button {
    width: 3;
    min-width: 3;
    height: 1;
    border: none;
    padding: 0;
}
#splitter-vertical-right Button#collapse-git {
    dock: left;
}
#splitter-vertical-right Button#collapse-ai {
    dock: right;
}
```

> 信号機: 🔵 (PRD §5.4 とリスク表 §8.1 の `#ai-input { display: none }` 対策込)

## Test Strategy

- [ ] CSS 構文が valid (Textual が起動時にエラーログを出さない)
- [ ] `#git.collapsed` クラス付与で `#git` の高さが 3 行になる (Pilot の `app.size` で検証)
- [ ] `#git.collapsed` 内の `#git-list` 等が非表示になり `#git-header` のみ表示される
- [ ] `#ai.collapsed` クラス付与で `#ai-input` / `#ai-log` が `display: none` になり `#ai-header` のみ表示
- [ ] `#splitter-vertical-right` が水平方向に伸び、高さ 1 行で表示される
- [ ] `▼` `▲` ボタンが Splitter の左右に dock される

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui_app.tcss` (現スタイル)
- 実装のヒント:
  - `#git-header` の既存スタイルがあれば `.pane-title` に統合する
  - Textual CSS では `> *` で直接の子だけセレクトできる (子孫全部にしない)
  - Button のデフォルトボーダーを `border: none` で消すと Splitter 内の見た目が整う
- 注意事項: PRD §8.1 リスク「`#ai-input` の dock: bottom が .collapsed 中に表示位置を崩す」→ 確実に `display: none` を当てる

## Files

- 変更: `src/aidd_fv/commands/tui_app.tcss`
- テスト: 010 / 012 の Pilot E2E テストで間接検証
