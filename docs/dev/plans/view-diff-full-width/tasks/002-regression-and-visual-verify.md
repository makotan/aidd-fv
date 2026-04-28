---
id: 002
name: regression-and-visual-verify
title: 回帰テスト・幅アサーション追加・手動 TUI 確認
plan: view-diff-full-width
depends_on: [001]
complexity: low
status: done
files:
  - tests/test_file_view_pane_history_buttons.py
  - docs/dev/plans/view-diff-full-width/reports/
---

# TASK-002: 回帰テスト + 幅アサーション + 手動確認

## 目的 / Why

🔵 TASK-001 の overlay 化で TabbedContent が `#view` ペイン内の
全幅を使えていることをテストで保証する。レイヤー指定は CSS 解釈の
差で見た目だけ通っても幅が縮んだままになる可能性があるため、
**region.width の数値検証** を追加して回帰検出可能にする。

## 仕様 / What

### 既存テストへの追加 (`tests/test_file_view_pane_history_buttons.py`)

🔵 ファイル先頭の `pytestmark = pytest.mark.xdist_group(...)` は維持
(`.claude/rules/pytest.md` の Tier 1 構成に従う)。新規ファイルは
追加せず、既存ファイルに 1 ケース追加する方針 (group 重複回避)。

新規テストケース (例):

```python
async def test_tabbed_content_uses_full_view_pane_width(
    tmp_path: Path,
) -> None:
    """🔵 #tabs (TabbedContent) の幅が #view ペイン内幅と一致し、
    history-buttons 分だけ縮まないことを検証する。
    """
    app = TuiApp(...)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#view")
        tabs = pilot.app.query_one("#tabs", TabbedContent)
        # #view は border solid (1 セル × 左右) を持つので inner = size - 2
        assert tabs.region.width == view.size.width - 2
        # history-buttons は overlay として存在し、Region 自体は持つ
        nav = pilot.app.query_one("#history-buttons")
        assert nav.region.width >= 1
```

🟡 `view.size.width - 2` は border 1 セル × 2。border スタイルが将来
変わった場合は inner width 計算ヘルパに置換する。

### レポート作成 (`docs/dev/plans/view-diff-full-width/reports/verify-YYYY-MM-DD.md`)

実行内容と結果を 1 ファイルに記録する。テンプレ:

```markdown
# verify-YYYY-MM-DD

## 実行コマンド
- `uv run pytest -n auto --dist=loadgroup --reruns 1 --only-rerun "Signals.SIGSEGV" -p no:cacheprovider`
- `uv run ruff check .`
- `uv run ruff format --check .`

## 結果
- passed: NNN
- failed: 0
- SIGSEGV: 0
- crashed worker: 0

## 手動確認
- 長い行 (右端ぎりぎり) のファイルを開き、右端まで描画されることを確認
- 履歴 back/forward ボタンが overlay で重ねて表示されクリック可能
- View/Diff タブ切替で再描画が正しい

## 既知の差分
- (あれば記載)
```

## テスト方針 / How to verify

🔵 必須:

- `uv run pytest -n auto --dist=loadgroup --reruns 1 --only-rerun "Signals.SIGSEGV" -p no:cacheprovider`
  で SIGSEGV / SIGABRT / SIGBUS / SIGILL が 0 件、`passed` が
  baseline (現時点 806 ± 1〜2) を割らないこと。
- `grep -cE "crashed|node down|worker.*disappeared" "$LOG"` が 0。
- `uv run ruff check .` / `uv run ruff format --check .` がパス。

🟡 望ましい:

- 手動 TUI で 80 桁以上の長行を含むファイルを開き、
  右端の文字が `> ` 等で省略されていないこと。
- 履歴ボタンを連続クリックしてフォーカス移動・無効化遷移が壊れていない
  こと。

## 完了条件 / Done

- [ ] `test_file_view_pane_history_buttons.py` に幅アサーション追加
- [ ] 全テスト Tier 1 構成でグリーン
- [ ] Ruff lint / format パス
- [ ] `reports/verify-YYYY-MM-DD.md` を作成し結果を記録
- [ ] `docs/dev/context.md` の TUI レイアウトセクション (118-174 行付近)
      で「履歴ボタンは layer overlay でタブ行右上に配置 / TabbedContent
      は `#view` ペイン全幅を占有」の旨を追記 (1〜2 行)

## 信号機 / Confidence

- 🔵 既存テストファイルへの追記方針 (xdist_group 整合)
- 🔵 ruff / pytest コマンドの運用ルール準拠
- 🟡 `region.width == view.size.width - 2` の式 (border スタイル前提)
- 🟡 `#history-buttons` の region サイズ検証 (overlay 後も query_one
      可能 / 非ゼロ幅であること)
