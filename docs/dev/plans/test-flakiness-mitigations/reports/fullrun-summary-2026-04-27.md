# フルラン × 3 連続検証サマリ (Task 004)

- 実施日: 2026-04-27
- ブランチ: main
- 担当: 検証 (測定のみ、コード変更なし)

## 実行コマンド

```bash
for i in 1 2 3; do
  echo "=== run $i ==="
  uv run pytest -n auto --dist=loadgroup \
    --reruns 1 --only-rerun "Signals.SIGSEGV" \
    -p no:cacheprovider \
    2>&1 | tee docs/dev/plans/test-flakiness-mitigations/reports/fullrun-${i}-2026-04-27.log
done
```

- pytest 9.0.3 / xdist 3.8.0 / asyncio 1.3.0 / forked 1.6.0 / rerunfailures 16.1
- 12 workers / 806 items / `LoadGroupScheduling`

## 集計表

| Run | Duration | passed | failed | errors | skipped | SIGSEGV (初回) | SIGSEGV (retry後) | RERUN件数 | worker crash |
|-----|----------|--------|--------|--------|---------|----------------|--------------------|-----------|---------------|
| 1   | 29.54s   | 806    | 0      | 0      | 0       | 0              | 0                  | 0         | 0             |
| 2   | 29.75s   | 806    | 0      | 0      | 0       | 0              | 0                  | 0         | 0             |
| 3   | 30.36s   | 806    | 0      | 0      | 0       | 0              | 0                  | 0         | 0             |

- ログ: `fullrun-1-2026-04-27.log` / `fullrun-2-2026-04-27.log` / `fullrun-3-2026-04-27.log`
- 末尾サマリ行: いずれも `806 passed, 4 warnings in Xs`
- 警告 4 件はいずれも `coroutine 'DirectoryTree.watch_path' was never awaited` (Textual の既知 RuntimeWarning) で本検証スコープ外

### worker 別 SIGSEGV 分布

3 ラン全てで `Signals.SIGSEGV` の出現件数 0、`replacing crashed worker` の出現件数 0。
worker 別分布は集計対象なし (gw0〜gw11 全てクリーン)。

## Baseline 比較

| 指標            | 旧 Plan baseline | Task 004 結果      | 改善        |
|-----------------|------------------|--------------------|-------------|
| 平均 SIGSEGV    | 2.7 件 / ラン    | 0 件 / ラン        | -2.7 (100%) |
| 最悪 SIGSEGV    | 8 件 / ラン      | 0 件 / ラン        | -8  (100%)  |
| 所要時間        | 約 27s           | 29.54〜30.36s      | +2〜3s (+10%) |

- 所要時間は xdist_group + loadgroup + rerunfailures 導入で +10% 以下に収まり、abort 基準 (54s) に対して十分な余裕あり
- SIGSEGV は 3 ラン連続で 0 件、リトライ発火もなしで 100% グリーン

## 判定結果

**Tier 1 達成** (SIGSEGV 0 / 0 / 0)

- 判定根拠:
  - 3 ラン連続で SIGSEGV 0 件
  - リトライ発火なし (RERUN 件数 0)
  - 失敗・エラー 0 件、806 passed を毎回達成
  - 所要時間も abort 基準の半分以下で安定

## 次アクション

- **Tier 1 達成のため、005 (asyncio session scope PoC) / 006 (forked PoC) はスキップ可能**
- Phase A の gate を通過したと判定 → **007 (Plan クローズ・最終レポート) へ直行可能**
- Plan の `status` 更新は 007 で実施

## 補足

- 001 (`subprocess` 直呼び排除) → 002 (`xdist_group` + `--dist=loadgroup`) → 003 (`pytest-rerunfailures` 導入) の順で段階的に効いている
- 003 はリトライ発火がなかったため「保険」として機能 (今回はネットを使わずに着地)
- 004 自体は測定タスクのため、コードは一切変更していない
