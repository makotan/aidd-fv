---
id: "017"
title: "pytest-xdist 軽量 verify (1 run + sanity)"
status: done
priority: 2
dependencies: ["016"]
estimated_complexity: medium
---

# Task: pytest-xdist 軽量 verify (1 run + sanity)

## Goal

`pytest-xdist -n auto --dist=loadfile` を **1 回だけフルラン** し、abort criteria 内に収まることを確認してから 018 (フルラン × 3) に進む verify gate。

旧版で「適用 (010) が verify (012) より先に done 扱いされた」事故を防ぐため、016 (適用) と 018 (フルラン × 3) の間に必ず本タスクを挟む。

## Interfaces

```bash
# 計測コマンド
time uv run pytest -n auto --dist=loadfile -p no:cacheprovider 2>&1 | tee reports/xdist-poc-1.log

# 集計 (旧版と揃える)
grep -E "(passed|failed|error)" reports/xdist-poc-1.log | tail -5
grep -c "Fatal Python error: Segmentation fault" reports/xdist-poc-1.log
```

> 🟡 1 ラン分の単発検証。決定論性は 018 で確認

### Worker 数の選択

- 既定: `-n auto` (CPU 論理コア数 = M シリーズで 8〜10)
- 大量の SIGSEGV で worker 全滅する場合: `-n 4` または `-n 2` にダウングレードして再試行
- それでも改善しない場合は `--dist=loadgroup` への切り替えを検討 (018 に持ち越さず本タスクで判断)

## Test Strategy

- [ ] `xdist-poc-1.log` が生成され、所要時間と SIGSEGV 件数が抽出できる
- [ ] passed 数が baseline (776) ± 10 程度の範囲に収まる (collection 互換性)
- [ ] worker 全滅 (`worker 'gw0' crashed` 等で全テスト error) が起きていない
- [ ] sanity OK なら 018 に進む。NG なら 019 に分岐 or `--dist` パターン変更

## Decision Gate (017 → 018 / 019)

| 条件 | 次タスク |
|------|----------|
| SIGSEGV ≤ baseline (23) かつ 所要時間 ≤ 215s かつ worker 全滅なし | → **018** へ進む |
| SIGSEGV > baseline または 所要時間 > 215s | → 即停止。`-n` 値や `--dist` 切替で再試行 (本タスク内) |
| 再試行でも改善せず | → **019** (Textual upgrade POC) へ分岐 |
| pytest-xdist が collection 段階で fail | → 即停止。原因切り分け後 016 に戻る |

## Implementation Notes

- 参照: `reports/baseline-2026-04-27.md`, `reports/findings-2026-04-27.md`
- ヒント: addopts には書かず、コマンドラインで `-n auto --dist=loadfile` を毎回明示する (018 までは決め打ちしない)
- 注意: `--dist=loadfile` はファイル単位 worker 割当 = 同一ファイル内のテストは同一プロセスで動く。subprocess 累積を断ち切る前提
- pytest-xdist の `--tx` オプションは使わない (Apple Silicon の fork 問題の発火を避けるため、subprocess ベースの worker 起動を期待)

## Files

- 新規: `reports/xdist-poc-1.log`, `reports/xdist-poc-2026-04-27.md` (簡易まとめ)
- 変更: なし
- テスト: 全テスト 1 ラン (測定対象)

## Abort criteria

- フルラン所要時間が baseline (165s) + 30% (≈ 215s) を超えたら 018 に進まない
- SIGSEGV 件数が baseline (23) を超えたら即時撤退、`-n` 縮小や `--dist=loadgroup` への切替を本タスク内で試行
- worker 全滅 (全テスト error 化) が起きたら **即時** 016 に戻り、xdist 設定を見直す
