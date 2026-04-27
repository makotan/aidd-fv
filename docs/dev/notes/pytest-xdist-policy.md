# pytest-xdist 運用ポリシー (Tier 1 達成 / 2026-04-27)

> 旧 Plan: [pytest-subprocess-flakiness](../plans/pytest-subprocess-flakiness/plan.md) (Tier 3 でクローズ)
> 本 Plan: [test-flakiness-mitigations](../plans/test-flakiness-mitigations/plan.md) (Tier 1 でクローズ)
> 詳細 RCA: [rca-final-2026-04-27.md](../plans/test-flakiness-mitigations/reports/rca-final-2026-04-27.md)
> 旧 RCA: [findings-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/findings-2026-04-27.md)

## 位置付け

test-flakiness-mitigations Plan (2026-04-27 クローズ) の Phase A 完了で **Tier 1 達成** (SIGSEGV 0 件 × 3 連続ラン / 806 passed)。
旧 Plan (pytest-subprocess-flakiness) の Phase E では Tier 3 (known limitation) としてクローズしていたが、`xdist_group` + `--dist=loadgroup` + `pytest-rerunfailures` の組み合わせで「3 ラン全グリーン」を達成し、本ドキュメントの位置付けを **Tier 1 運用ガイド** に格上げする。
旧 Tier 3 時代の制約・回避策は履歴として残す。

## Tier 1/2/3 判定履歴

| 日付 | Plan | Tier | SIGSEGV 平均 / 最悪 (3 ラン) | 備考 |
|------|------|------|------------------------------|------|
| 2026-04-27 | [pytest-subprocess-flakiness](../plans/pytest-subprocess-flakiness/plan.md) Phase E (旧) | **Tier 3** | 2.7 / 8 | xdist 採用で baseline 比 約 6 倍高速化 + SIGSEGV 88% 削減も、確率的に gw11 に Textual Pilot が累積 |
| 2026-04-27 | [test-flakiness-mitigations](../plans/test-flakiness-mitigations/plan.md) Phase A (本) | **Tier 1** | 0 / 0 | `xdist_group` + `--dist=loadgroup` + `--reruns 1 --only-rerun "Signals.SIGSEGV"` で 806 passed × 3 / RERUN 0 / worker crash 0 |

詳細根拠: [rca-final-2026-04-27.md](../plans/test-flakiness-mitigations/reports/rca-final-2026-04-27.md)

## 推奨実行コマンド (運用デフォルト / Tier 1 構成)

test-flakiness-mitigations Plan Phase A 002 (2026-04-27) で **`--dist=loadgroup`
+ `xdist_group` マーカー** に切り替えた上で、003 で `pytest-rerunfailures>=14`
を導入した。Textual 系テストを手動 group 分散にすることで gw11 に Pilot 系
テストが累積する確率分布を断ち切り、残存ノイズは rerun で吸収する。

```bash
uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider
```

(rerun を外した最小構成も互換維持されている):

```bash
uv run pytest -n auto --dist=loadgroup -p no:cacheprovider
```

| オプション | 役割 |
|-----------|------|
| `-n auto` | macOS 12 cores → gw0..gw11 の 12 worker で並列実行 |
| `--dist=loadgroup` | `xdist_group` マーカーが付いた item を group 単位で同一 worker に固定。未指定の item は通常分散 |
| `-p no:cacheprovider` | `.pytest_cache/` の競合書き込みを回避 (xdist 並列下で安全) |

> 旧コマンド `--dist=loadfile` も互換性は保たれるが、Phase E 018 Run 2 で確認
> された「gw11 worker への Textual テスト累積 → SIGSEGV 8 件」を再発しうる。
> 通常運用では `loadgroup` を使うこと。

### Textual 系テストの xdist_group マッピング

| group | ファイル |
|-------|----------|
| `textual_tui_app_a` | `tests/test_tui_app_e2e.py` |
| `textual_tui_app_b` | `tests/test_tui_app_perf.py` |
| `textual_tui_app_c` | `tests/test_tui_app_git_panel.py` |
| `textual_tui_app_d` | `tests/test_tui_app_tree*.py`, `tests/test_tui_tree_git_color.py` |
| `textual_tui_app_e` | `tests/test_tui_app_layout.py`, `pane_persistence`, `pane_size`, `toggle`, `toggle_e2e` |
| `textual_pilot_f` | `tests/test_diff_view_e2e.py`, `test_help_screen_e2e.py`, `test_vscode_like_file_view_e2e.py` |
| `textual_tui_app_g` | `tests/test_tui_app_editor.py`, `test_tui_app_help.py`, `test_tui_app_replace_ai_agent.py`, `test_tui_app_worktree_switch.py` |
| `textual_tui_app_h` | `tests/test_tui_app_worktree_switch_e2e.py` |

新規 Textual 系テストファイルを追加する場合は、上記いずれかの group に
`pytestmark = pytest.mark.xdist_group("...")` を宣言すること。一般のテスト
(Pilot を使わない単体テスト) は xdist_group なしで OK (loadgroup でも通常
分散される)。

> `addopts` には **書かない**。Phase E 020 がスキップ判定 (Tier 3) のため、デフォルト挙動は変えず毎回コマンドラインで明示する方針。
> `pyproject.toml` の `addopts` は `-v --tb=short -m 'not perf'` のまま。

## 期待値 (Tier 1 構成 / 2026-04-27 実測)

| 指標 | 目安 |
|------|-----|
| 所要時間 (real) | 約 29〜31s (baseline 165s から大幅短縮、loadfile 構成 +約 10%) |
| passed | 806 (full collect、coverage モード除く) |
| グリーン率 | 100% (3 ラン中 0 件 SIGSEGV、RERUN 0、worker crash 0) |
| SIGSEGV (推奨フルラン) | 0 件 |
| RERUN (003 由来) | 0〜3 件で正常、4〜9 件で要注意、10 件以上で異常 |

旧 Tier 3 構成 (`--dist=loadfile` のみ) と比べ、Tier 1 構成では「全くないか、worker 1 つが死んで複数巻き添え」のバイモーダル分布が解消されている。

## 失敗時の運用

1. **同コマンドで再実行**: 1 ラン約 27 秒なので retry コストは低い。2 回連続でグリーンなら一旦良しとする
2. **特定ファイルでローカル再現**: 失敗が `test_tui_app_*.py` / `test_diff_view_e2e.py` 等に集中する場合は単独実行で確認
   ```bash
   uv run pytest tests/test_tui_app_git_panel.py -p no:cacheprovider
   ```
   単独 / 6 ファイル合算では SIGSEGV 0 件 (旧版 isolation matrix 確認済) なので、**再実行で再現しなければ累積由来** と判断
3. **`pytest-rerunfailures` で SIGSEGV を 1 回リトライ吸収** (test-flakiness-mitigations 003 で導入): 下記 [SIGSEGV リトライ運用](#sigsegv-リトライ運用-rerunfailures) を参照

## SIGSEGV リトライ運用 (rerunfailures)

test-flakiness-mitigations Plan Phase A 003 (2026-04-27) で
`pytest-rerunfailures>=14` (実測 16.1) を dev 依存に追加した。
確率的 SIGSEGV (Tier 3 known limitation の残存ノイズ) を **テスト関数単位で
1 回 retry** することで吸収する運用に切り替える。

### 推奨実行コマンド (運用デフォルト)

```bash
uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider
```

| オプション | 役割 |
|-----------|------|
| `--reruns 1` | 失敗テストを 1 回だけ retry |
| `--only-rerun "Signals.SIGSEGV"` | エラー文字列が SIGSEGV の場合のみ retry。本物の logic bug は隠さない |

> `addopts` には書かない。Phase E 020 (skip 判定) と同じ運用方針を維持し、
> rerun が必要な実行は **コマンドラインで明示する**。
> `pyproject.toml` の `addopts` は `-v --tb=short -m 'not perf'` のまま。

### CI 拡張 (将来案)

CI で更に安定性を上げたい場合のオプション:

```bash
uv run pytest -n auto --dist=loadgroup \
  --reruns 2 --only-rerun "Signals.SIGSEGV|Signals.SIGABRT" \
  -p no:cacheprovider
```

### 観測ルール (rerun が雑音化していないか)

検証ログ: [`rerun-verify-2026-04-27.log`](../plans/test-flakiness-mitigations/reports/rerun-verify-2026-04-27.log)
(Phase A 003 完了時 / 806 passed / 29.83s / RERUN 0 件)

- **正常**: RERUN 行が 0〜3 件 (旧 baseline SIGSEGV 平均 2.7 件相当)
- **要注意**: RERUN 行が 4〜9 件 → 当該テストの flakiness を個別調査
- **異常**: RERUN 行が 10 件以上 → rerun が flakiness を隠す雑音化と判断し、
  `--only-rerun` の正規表現を狭める or 該当テストを quarantine マーカーで隔離
- **所要時間ガード**: baseline (約 27s) + 100% (≈ 54s) を超える場合は
  retry が爆発している可能性。`--reruns` を 1 に絞る/対象を絞る

### xdist worker クラッシュ時の挙動

`os.abort()` 等で worker プロセスごと死んだ場合 (`worker 'gwN' crashed`)
は rerunfailures の `--only-rerun "Signals.SIGSEGV"` 正規表現にはマッチ
しない (エラー文字列が異なる)。worker 全滅は xdist の
`--max-worker-restart` 側で扱う領域であり、本運用は **subprocess 子プロセス
由来の SIGSEGV** (`Failed: ... Signals.SIGSEGV` 形式で報告される) を
ターゲットにしている。

## SIGSEGV 検知抜け漏れチェックリスト

Tier 1 達成後の運用でも、検知体系が `Signals.SIGSEGV` 文字列だけに依存
していると **静かに失敗が増えても気づけない** 経路が複数残る。CI / ローカル
検証スクリプトでは以下を必ず満たすこと。

### 必須項目 (3 点)

#### 1. xdist worker プロセスごとクラッシュ

- 症状: `Signals.SIGSEGV` の文字列がログに出ず、rerunfailures も発火しない
  まま `replacing crashed worker gwN` として処理され、テスト数が静かに減る
- 検知: `crashed`, `node down`, `worker.*disappeared` を併用集計
  ```bash
  grep -cE "crashed|node down|worker.*disappeared" "$LOG"
  ```
- 対処: 件数が 1 以上なら所要時間 / passed 件数を baseline (806) と
  突き合わせ、collection 漏れがないかも併せて確認

#### 2. exit code の取りこぼし (`tee` パイプ問題)

- 症状: `pytest ... | tee log` のように `tee` 経由でログを取ると、シェルの
  `$?` は **`tee` の exit code** (ほぼ常に 0) になり、pytest の失敗が CI で
  green と判定される
- 検知: `set -o pipefail` を必ずスクリプト先頭に置く、もしくは
  `${PIPESTATUS[0]}` を明示的に検査
  ```bash
  set -o pipefail
  uv run pytest ... | tee "$LOG"
  EXIT_CODE=${PIPESTATUS[0]}
  test "$EXIT_CODE" -eq 0 || { echo "pytest failed: $EXIT_CODE"; exit "$EXIT_CODE"; }
  ```
- 対処: pipefail 未対応シェル (POSIX sh 等) では `tee` を使わず
  `pytest ... > log 2>&1; EXIT_CODE=$?; cat log` のように分離する

#### 3. SIGABRT / SIGBUS / SIGILL の混入

- 症状: `--only-rerun "Signals.SIGSEGV"` のみだと SIGABRT (assertion
  failure / `os.abort()`) や SIGBUS (mmap 不整合) / SIGILL (不正命令) が
  retry 対象から漏れる。Apple Silicon では SIGSEGV と SIGBUS の境界が
  曖昧なケースもある
- 検知: rerun・集計の双方で同じ正規表現を使う
  ```bash
  # rerun コマンド (CI 拡張案)
  uv run pytest -n auto --dist=loadgroup \
    --reruns 1 \
    --only-rerun "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" \
    -p no:cacheprovider

  # 集計
  grep -cE "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" "$LOG"
  ```
- 対処: `--only-rerun` を SIGSEGV のみに絞る場合でも、集計側は 4 シグナル
  全てを並列に数える。乖離が出たら rerun 対象の見直しを検討

### 参考項目 (推奨)

- **macOS の数値 signal 表記揺れ**: 環境によっては `signal -10` (SIGBUS)
  / `signal -11` (SIGSEGV) のように数値で出ることがある。`grep -E
  "Signals\.|signal -[0-9]+"` で広めに拾う検証を一度走らせて表記揺れを
  確認しておく
- **Python `faulthandler` の有効化**: `tests/conftest.py` で
  `faulthandler.enable()` を呼ぶと crash 時に C スタックが stderr に
  出る。RCA に必須なため CI ログでは `PYTHONFAULTHANDLER=1` 同等を維持
- **標準出力バッファ非フラッシュ問題**: crash 直前の出力が消えると
  根因が見えない。CI では `PYTHONUNBUFFERED=1` を環境変数に設定し、
  ローカル単発実行では `-s` を併用する
- **collection エラーで passed が baseline を下回るケース**: 集計で
  「SIGSEGV 0」だけを見ると collection 段階のエラーで 100 件丸ごと
  落ちていても気づかない。**passed の絶対値を baseline (本 Plan 時点
  806) と必ず突き合わせる**
- **rerun で隠蔽された flaky の `RERUN` 行カウント**: rerun が走った
  事実は `RERUN` 行で残る。集計時に
  `grep -c "^RERUN" "$LOG"` を取り、目安 0〜3 を超えるなら個別調査

### 推奨集計コマンド (テンプレ)

運用者がコピペで使える形:

```bash
#!/usr/bin/env bash
set -euo pipefail
LOG="${1:-fullrun.log}"

echo "=== passed/failed/errors ==="
grep -E "passed|failed|error" "$LOG" | tail -n 5

echo "=== signal-class crash (SIGSEGV/SIGABRT/SIGBUS/SIGILL) ==="
grep -cE "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" "$LOG" || true

echo "=== worker crash / disappear ==="
grep -cE "crashed|node down|worker.*disappeared" "$LOG" || true

echo "=== RERUN lines ==="
grep -c "^RERUN" "$LOG" || true

echo "=== numeric-signal style (macOS) ==="
grep -cE "signal -[0-9]+" "$LOG" || true

echo "=== passed count vs baseline (806) ==="
grep -oE "[0-9]+ passed" "$LOG" | tail -n 1
```

### 検証スクリプトのテンプレ (3 ラン pipefail 対応)

```bash
#!/usr/bin/env bash
set -o pipefail
set -eu

OUT_DIR="${1:-fullrun-logs}"
mkdir -p "$OUT_DIR"

for i in 1 2 3; do
  LOG="$OUT_DIR/run-$i.log"
  echo "=== run $i -> $LOG ==="
  uv run pytest -n auto --dist=loadgroup \
    --reruns 1 --only-rerun "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" \
    -p no:cacheprovider \
    2>&1 | tee "$LOG"
  EXIT_CODE=${PIPESTATUS[0]}
  if [ "$EXIT_CODE" -ne 0 ]; then
    echo "run $i failed with exit code $EXIT_CODE"
    exit "$EXIT_CODE"
  fi
done

echo "=== summary ==="
for i in 1 2 3; do
  LOG="$OUT_DIR/run-$i.log"
  echo "-- run $i --"
  grep -cE "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" "$LOG" || true
  grep -cE "crashed|node down|worker.*disappeared" "$LOG" || true
  grep -c "^RERUN" "$LOG" || true
  grep -oE "[0-9]+ passed" "$LOG" | tail -n 1
done
```

> **重要**: 検証スクリプトを `tee` 抜きでパイプチェーンに組み込む場合も
> 必ず `set -o pipefail` を冒頭に置くか、`${PIPESTATUS[0]}` を明示確認
> すること。これを忘れると本チェックリスト 1 と 2 の検知体系が同時に
> 機能しなくなり、「Tier 1 を維持しているように見える Tier 2/3」を見逃す。

## 既知の制約

### 1. macOS Apple Silicon では `pytest-forked` を使わない

旧版 010 で確認済: `os.fork()` 自体が SIGSEGV を起こすため逆効果 (5 倍悪化)。
代替として本ドキュメントの xdist `--dist=loadfile` を採用している。
詳細は [`ci-pytest-considerations.md`](ci-pytest-considerations.md) と [`pytest-forked-policy.md`](pytest-forked-policy.md) を参照。

### 2. `--dist=loadgroup` を使う (test-flakiness-mitigations 002 で改訂)

旧版 (Phase E まで) は `--dist=loadfile` を採用していたが、test-flakiness-mitigations
Plan Phase A 002 (2026-04-27) で `--dist=loadgroup` に切り替えた。
Textual Pilot 系テスト (~8 ファイル) のみに `pytestmark = pytest.mark.xdist_group(...)`
を宣言する運用負荷で、worker 別 SIGSEGV 累積を防ぐ効果が得られる。
非 Textual テストは `xdist_group` 無しでも loadgroup 下で通常分散される。

### 3. 同一 worker 内に Textual app 系テストが多数集約されると累積 SIGSEGV (旧 Tier 3 時点の制約)

旧 Plan Phase E 018 Run 2 で確認: gw11 worker に Textual Pilot を使うテストが集約された結果、subprocess fork 時に SIGSEGV が 8 件累積した。
これは `--dist=loadfile` を使う限り確率的に残存していた。

**本 Plan (test-flakiness-mitigations) で適用した緩和策** (2026-04-27 / Tier 1 達成):
- ✅ TUI 統合テストで `subprocess.run` を直接呼ばず `conftest.make_git_repo` / `commit_files` / `add_worktree` fixture を使う方針へ移行 (8 ファイル / Task 001)
- ✅ `xdist_group` マーカー + `--dist=loadgroup` 切替 (Task 002)
- ✅ `pytest-rerunfailures` で残存ノイズを retry 吸収 (Task 003 / 保険として機能)

未実施 (Tier 1 達成のため不要):
- ファイル分割 (大きい `test_tui_app_*.py` を複数ファイルに分けて worker 分散効果を高める)
- Textual / pytest-asyncio の major/minor upgrade (Tier 1 達成により不要)

## CI 整備時の参照

- [`ci-pytest-considerations.md`](ci-pytest-considerations.md) (旧版 014 で作成) を更新せず、本ドキュメントを併読する形で運用
- **6 ファイル分離マトリクスは保留**: xdist で十分高速化されたため CI 別ジョブ化のコスパが悪い。Tier 3 撤退時の保険として plan.md に記載されていたが、Phase E 結果を踏まえ実装優先度は低い
- Linux runner の挙動は未検証 (fork のデフォルト挙動が macOS と異なるため別途 PoC が必要)

## 関連ドキュメント

- [findings-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/findings-2026-04-27.md): Plan 全体の RCA
- [verify-xdist-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/verify-xdist-2026-04-27.md): 018 タスクの 3 ラン結果 (Tier 1/2 未達の根拠)
- [upgrade-poc-2026-04-27.md](../plans/pytest-subprocess-flakiness/reports/upgrade-poc-2026-04-27.md): 019 タスクの upgrade POC (Tier 3 撤退判定の根拠)
- [ci-pytest-considerations.md](ci-pytest-considerations.md): CI 整備時の旧版メモ (014 で作成)
- [pytest-forked-policy.md](pytest-forked-policy.md): 旧版 forked 化方針 (現状は不採用)
