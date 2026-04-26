# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 13:50:37 (イテレーション3完了)

[← インデックスに戻る](./index.md)

---

## アイデアの概要

agent-tsumiki TUI の 3 ペイン (左:DirectoryTree / 中:FileViewPane / 右:GitInfoPanel+AIChatPanel) について:

1. 起動時の初期幅を比率 `2 : 4 : 1` で配分する (現状は不適切な固定値)
2. ユーザーがマウスドラッグでペインをリサイズした場合、左右ペインの幅 (絶対カラム数) を永続化
3. 次回起動時に保存値があればそれを反映、無ければ既定の比率 2:4:1 を使用
4. 設定ファイルは `~/.config/agent-tsumiki/config.yaml` (XDG Base Directory 準拠)

---

## ユーザーストーリー

### As a TUI ユーザー
I want to ペイン幅をマウスドラッグで自分の好みに合わせて調整し永続化したい
So that 起動のたびにリサイズし直さなくても、自分の使いやすいレイアウトで作業を再開できる

---

## 要件定義

### 機能要件 (確定)
1. **初期ペイン比率**: tree:view:right = 2:4:1 (config 無いとき)
2. **リサイズ操作 UX**: マウスドラッグ
   - tree と view の境界、view と right の境界に Splitter widget を配置
   - 左右ペインの幅のみ変更可 (中央 view は残余 = 1fr)
3. **保存形式**: 絶対カラム数 + 下限値クランプ
   - スキーマ: `version: 1` を含める
   - 例: `panes.tree_width: 30`, `panes.right_width: 40`
4. **保存タイミング**: リサイズの都度 + debounce 500ms
   - App.on_unmount で pending 保存を flush
5. **設定ファイル**: `$XDG_CONFIG_HOME/agent-tsumiki/config.yaml` (デフォルト `~/.config/agent-tsumiki/config.yaml`)
6. **下限値クランプ**: tree=15, view=20, right=10
7. **CSS バグ修正**: 同一 PR で `#tree-placeholder` → `#tree`, `#git-placeholder` → `#git` を修正

### 非機能要件
- **パフォーマンス**: 起動時の YAML 読み込み数十ミリ秒以内 (目標 50ms)
- **堅牢性**: 設定ファイルが破損 / 不正値の場合は既定値 (2:4:1) にフォールバックし、AI チャットパネルに警告表示
- **互換性**: Textual 8.2.x で動作。`>=8.2,<9` を pyproject に明記
- **依存**: `pyyaml>=6` を直接依存に追加

---

## 技術的考慮事項

### 既存システムとの統合
- `src/agent_tsumiki/commands/tui_app.py`:
  - compose に Splitter を 2 つ挿入 (tree↔view, view↔right)
  - `on_mount` で config を読み込み、各ペインの `styles.width` を設定
  - Splitter からの Resized メッセージを受けて debounce 後に保存
- `src/agent_tsumiki/commands/tui_app.tcss`:
  - セレクタ修正
  - 比率ベース (`tree { width: 2fr; }`, `right { width: 1fr; }` 相当) に変更
  - Splitter 用スタイル追加
- 新規 `src/agent_tsumiki/services/config.py`:
  - `AppConfig` dataclass (version, tree_width, right_width)
  - `load_config() -> AppConfig`
  - `save_config(cfg: AppConfig) -> None`
  - `compute_initial_widths(terminal_w, ratio=(2,4,1)) -> tuple[int,int,int]`
- 新規 `src/agent_tsumiki/commands/widgets/splitter.py`:
  - `Splitter(Static)` ウィジェット
  - on_mouse_down/move/up でドラッグ追跡
  - `Splitter.Resized(new_left_width: int)` メッセージで親へ通知

### 技術スタック
- **TUI**: Textual 8.2.4 (既存)
- **YAML**: PyYAML 6.0.3 (transitive → 直接依存化)
- **パス解決**: 標準ライブラリ (`os.environ`, `pathlib`)

### 制約条件
- Textual 8.2.x 系の API に依存 (将来 v9 で破壊的変更の可能性)
- 端末縮小時のクランプ計算が必要 (`view_width >= MIN_VIEW` を保つよう左右をスケールダウン)
- debounce 用に `asyncio` Timer を Textual のイベントループに乗せる

---

## ユーザーインターフェース

### 画面・機能一覧
1. **TUI 起動時**: 設定があれば反映、なければ 2:4:1 (端末幅から計算)
2. **マウスドラッグ**: 境界の Splitter にカーソルを合わせて左右にドラッグ
3. **保存**: ドラッグ完了後 500ms で自動保存 (ステータスバー等への通知は不要)
4. **異常時**: AI チャットパネルに「config.yaml 読み込み失敗、既定値で起動」と通知

### データフロー
```
[起動]
  config.yaml 存在?
   ├── YES → load → validate → 値で styles.width 設定
   │                      └── 失敗 → 既定値 + warn 表示
   └── NO  → 比率 2:4:1 + 端末幅から初期幅算出 → styles.width 設定

[リサイズ]
  Splitter ドラッグ
   → on_mouse_move で隣接ペインの styles.width をクランプ付きで更新
   → 500ms debounce 後 save_config 呼び出し
   → on_unmount で pending を flush
```

---

## 疑問点・未解決事項

- [x] **Q1: リサイズ操作の UX**: → マウスドラッグで確定
- [x] **Q2: 保存タイミング**: → リサイズの都度 + debounce 500ms で確定
- [x] **Q3: 端末縮小時の挙動**: → 下限値クランプ (tree=15, view=20, right=10)
- [x] **Q4: 比率 vs 絶対値**: → 絶対カラム数で保存
- [x] **Q5: 初回保存トリガー**: → ドラッグ操作のたびに保存。比率→絶対値の自動変換
- [x] **Q6: 既存 CSS のセレクタ不一致バグ**: → 同一 PR で修正
- [x] **Q7: スキーマバージョニング**: → `version: 1` を含める

---

*このコンテキストは対話を通じて継続的に更新されています。*
