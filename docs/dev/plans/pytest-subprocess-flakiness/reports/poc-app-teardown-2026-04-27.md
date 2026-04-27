# POC 006: Textual app teardown / GC で再現抑制検証

> 実行日: 2026-04-27
> 検証仮説: H3 (Textual teardown 不足), H4 (DirectoryTree.watch_path 未 await)

## パッチ内容

`tests/test_tui_app_git_panel.py` の各テスト末尾 (`async with ... as pilot:` ブロック末尾) に以下を挿入:

```python
            # === POC 006: Textual teardown 強化 ===
            pilot.app.exit()
            await pilot.pause()
            # === /POC 006 ===
        import gc as _gc_poc

        _gc_poc.collect()  # 🟡 強制 GC (POC 006)
```

5 関数すべてに同一パッチを適用。`pilot.app.exit()` で Textual app の正常 shutdown を明示的にトリガし、その後 `gc.collect()` で `DirectoryTree` 等の参照解放を強制した。

## 計測 A: 該当ファイル単独 × 5 (パッチ適用)

| Run | passed | failed | errors | duration |
|-----|--------|--------|--------|----------|
| 1   | 5      | 0      | 0      | 2.74s    |
| 2   | 5      | 0      | 0      | 2.50s    |
| 3   | 5      | 0      | 0      | 2.48s    |
| 4   | 5      | 0      | 0      | 2.63s    |
| 5   | 5      | 0      | 0      | 2.51s    |

→ 単独ファイルでは元から SIGSEGV は発生しない (003 で確認済み)。パッチ適用後も全 pass で副作用なし。

## 計測 B: パッチ適用フルラン × 3

| Run | passed | failed | errors | Fatal | SIGSEGV | watch_path warn | duration |
|-----|--------|--------|--------|-------|---------|-----------------|----------|
| baseline (002) | 776 | 4 | 19 | 335 | 23 | 3 | ~165s |
| 1   | 776 | 4 | 19 | 335 | 27 | 4 | 163.30s |
| 2   | 776 | 4 | 19 | 335 | 27 | 4 | 164.85s |
| 3   | 776 | 4 | 19 | 335 | 27 | 4 | 164.87s |

ベースラインも本 POC 結果も完全に決定論的 (3 回連続で同一値)。

## 判定

- [x] **変化なし → H3/H4 棄却** → 残りは H5 (asyncio loop 累積) のみ
- [ ] フルラン SIGSEGV 大幅減 → H3/H4 「真寄り」 → 案E (Phase C で全 6 ファイルに teardown 強化を組み込む)

### 詳細所見

1. **passed/failed/errors/Fatal カウント完全一致** (776/4/19/335)
   - テスト挙動・Fatal Python error 出力数はベースラインと同一。
2. **SIGSEGV 微増 (23 → 27)**
   - 抑制どころか若干増えている。決定論的な増加なので測定誤差ではなく、`pilot.app.exit()` + `gc.collect()` の実施順序が SIGSEGV 1〜2 発分だけ前倒しさせた可能性がある。いずれにせよ「抑制効果なし」。
3. **`watch_path` warn が 3 → 4 に増加**
   - `pilot.app.exit()` を明示しても `DirectoryTree.watch_path` の coroutine は未 await のまま。これは `pilot.app.exit()` が `DirectoryTree.watch_*` のスケジュール済み coroutine を解決しないことを示す。むしろ強制的な exit によって新たな未 await が発生している。
4. **H3/H4 仮説棄却**
   - Textual の正規 teardown API (`pilot.app.exit()` + `pause()` + `gc.collect()`) では SIGSEGV の根本原因に到達できない。`watch_path` 未 await 警告も解消されない。
   - 残る仮説は H5 (asyncio loop / pytest-asyncio loop 累積) のみ。

## 結論

**H3 (Textual teardown 不足) と H4 (DirectoryTree.watch_path 未 await) は棄却。**

`pilot.app.exit()` + `await pilot.pause()` + `gc.collect()` を該当テストファイルに挿入してフルランを 3 回実施したが、SIGSEGV (23→27)・Fatal Python error (335→335)・`watch_path` warn (3→4) のいずれも改善しなかった。Textual app の正規 shutdown 経路では再現中の SIGSEGV を抑制できないことが決定論的に確認された。

H4 仮説 (`DirectoryTree.watch_path` の未 await coroutine が GC に拾われた瞬間に SIGSEGV) も、強制 GC を挟んでも警告本数が減らないため、未 await 自体が SIGSEGV のトリガであるとする説明は成立しない。

→ 次は **H5 (asyncio loop / pytest-asyncio の loop 累積)** の検証に進むべき。Phase C の方針としては「**案E (teardown 強化) は採用しない**」「案A + 案C を主軸」「H5 検証用 POC (007) で `asyncio.new_event_loop` 強制再生成または `--forked` の loop scope 切替) を試す」を推奨。

## 副作用記録

- POC パッチは全て Edit でロールバック済み (`git diff tests/test_tui_app_git_panel.py` 空)。
- `uv run ruff check tests/test_tui_app_git_panel.py` → All checks passed
- `uv run pytest tests/test_tui_app_git_panel.py -v` → 5 passed
