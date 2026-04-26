# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 19:55:00

[← インデックスに戻る](./index.md)

---

## アイデアの概要

`aidd-fv` の TUI には現在 3 ペイン (`tree | view | right`) が常時表示されている。
右ペインは `GitInfoPanel` と `AIChatPanel` を縦積みしたものだが、ファイル閲覧/編集に集中したいときには邪魔になることがある。
ユーザーは Header 右端のトグルボタン 1 クリックで右ペインを開閉できる体験を求めている。
キーボードショートカットでも操作でき、開閉状態は次回起動時にも復元される。

---

## ユーザーストーリー

### As a aidd-fv ユーザー
I want to TUI Header 右端のボタン 1 クリック（または Ctrl+B）で右ペインを開閉したい
So that ファイル閲覧/編集に集中したい時に画面を広く使え、AI/Git 情報を見たい時はすぐ呼び戻せる

---

## 要件定義

### 機能要件

1. **右ペイン開閉トグル UI（FR-001）**
   - 説明: Header の右端にトグルボタン（例: `[▶]` 開いている時 / `[◀]` 閉じている時）を配置し、クリックで右ペインの表示/非表示を切り替える。
   - 優先度: 高
   - 実現方法: `Header` サブクラスを `aidd_fv/commands/widgets/app_header.py` に新設し、`compose()` で `Button` を右側にドックする。

2. **キーボードショートカット（FR-002）**
   - 説明: `Ctrl+B` で右ペイン開閉をトグルする。Footer の Bindings 表示にも反映。
   - 優先度: 高
   - 実現方法: `TuiApp.BINDINGS` に `Binding("ctrl+b", "toggle_right_pane", "Right pane")` を追加。`action_toggle_right_pane()` を実装。

3. **閉じる前の幅の復元（FR-003）**
   - 説明: 閉じる直前の `right_w` を保存し、再表示時にその幅で復元する。`clamp_widths` を通して下限・端末幅制約を満たす。
   - 優先度: 高
   - 実現方法: `TuiApp` に `_last_right_width: int | None` を追加。`action_toggle_right_pane()` で閉じる時に `self.query_one("#right").size.width` を退避、開く時にその値で再設定。

4. **Splitter の連動非表示（FR-004）**
   - 説明: 右ペイン非表示時は隣接する `#splitter-right` も非表示にする。表示時は元に戻す。
   - 優先度: 高
   - 実現方法: `widget.display = False/True` で切り替え（Textual のレイアウトから外れる）。

5. **状態の永続化（FR-005）**
   - 説明: 開閉状態を `config.yaml` の `panes.right_visible: bool` として保存。次回起動時に状態復元。
   - 優先度: 中
   - 実現方法:
     - `AppConfig` に `right_visible: bool | None` を追加（None は「未保存=表示」既定）。
     - `load_config` / `save_config` を更新（version は据え置き、欠落時は `True` 扱い = 後方互換）。
     - `on_mount` で `cfg.right_visible == False` なら起動時に右ペインを非表示で初期化。

6. **トグル時の即時保存（FR-006）**
   - 説明: 既存の splitter ドラッグ保存と同じく、トグル操作後 500ms debounce で `config.yaml` に保存。
   - 優先度: 中
   - 実現方法: `_pending_config` に `right_visible` を含めて構築、既存の `_save_timer` を再利用。

7. **トグルボタンの状態表示（FR-007）**
   - 説明: ボタンのラベル/アイコンが現在の開閉状態に応じて変わる（開: `▶` クリックで閉じる / 閉: `◀` クリックで開く）。Tooltip でも明示。
   - 優先度: 低
   - 実現方法: `action_toggle_right_pane()` 内で Button の `label` を更新。

### 非機能要件

- **パフォーマンス**: トグル操作は 100ms 以内に視覚反映。設定保存は既存と同じく 500ms debounce で I/O を抑制。
- **後方互換**: 既存の `config.yaml` (`right_visible` キー無し) を読み込んでも問題なく起動できること。
- **可用性**: 端末幅が下限合計未満で右ペイン非表示時 → 表示に戻す際は `clamp_widths` でフォールバック。
- **保守性**: `Header` サブクラスは widgets ディレクトリに分離し、テスト可能な単位にする。
- **テスタビリティ**: `pytest` + Textual の `Pilot` で E2E 的にトグル動作を検証可能にする。

---

## 技術的考慮事項

### 既存システムとの統合

- **`tui_layout.py`**: `Header` を新しい `AppHeader` に置換。`#splitter-right`/`#right` の id は維持。
- **`tui_app.py`**:
  - `BINDINGS` に `ctrl+b` を追加
  - `action_toggle_right_pane()` を実装
  - `on_mount()` で `cfg.right_visible` を反映
  - `_max_tree_w` / `_max_right_w` で右ペイン非表示時に正しい上限値を返すよう修正
  - `on_splitter_resized` で `right_visible: True` を含めて保存
- **`services/config.py`**:
  - `AppConfig` に `right_visible: bool | None` を追加
  - `load_config` / `save_config` を拡張
  - 後方互換テストを追加

### 技術スタック

- **Frontend (TUI)**: Textual (既存)
- **Backend**: なし (CLI のみ)
- **Database**: なし
- **設定永続化**: YAML (既存 `pyyaml`)

### 制約条件

- Textual の `Header` は組み込みウィジェットで、ボタン挿入の公式 API は無い。サブクラス化または独自 Horizontal で代替する必要がある。
- 既存の `clamp_widths` は「右ペイン表示前提」のロジックのため、非表示時は呼び出さない or 専用パスが必要。
- `display=False` にしたウィジェットは layout から完全に除外されるため、`size.width` が 0 になる点に注意。

---

## ユーザーインターフェース

### 画面・機能一覧

1. **Header（変更）** - 右端にトグルボタンを追加。
2. **右ペイン（変更）** - `display` プロパティで表示/非表示を制御。
3. **Footer（変更なしだが間接的）** - `Ctrl+B` バインディングが追加表示される。

### データフロー

```
[ユーザー操作]
   ├─ Header の Button をクリック ─┐
   └─ Ctrl+B を押下 ───────────────┤
                                    ▼
                       TuiApp.action_toggle_right_pane()
                                    │
                       ┌────────────┴────────────┐
                       ▼                         ▼
                   閉じる動作                 開く動作
                   ─────────                 ─────────
                   _last_right_width ←       width = _last_right_width
                       size.width            または cfg/初期比率
                   #right.display = False    #right.display = True
                   #splitter-right.display   #splitter-right.display
                       = False                   = True
                                    │
                                    ▼
                   Header Button のラベル更新
                                    │
                                    ▼
                   _pending_config に
                   right_visible を含めて保存予約
                                    │
                                    ▼
                   500ms 後 → save_config()
                              → config.yaml 更新
```

---

## 疑問点・未解決事項

- [x] ボタン配置 → Header 右端に決定
- [x] 再オープン時の幅 → 閉じる前の幅を復元
- [x] キーボードショートカット → `Ctrl+B` で追加
- [x] 状態永続化 → `config.yaml` の `panes.right_visible` で保存
- [ ] `Header` サブクラスでのボタン dock 実装方法（PoC で検証する）
- [ ] 端末幅が極端に狭い（下限合計未満）時に強制的に右ペインを閉じておくか？（PRD では「現状維持: ユーザー操作に従う」とする）

---

*このコンテキストは対話を通じて継続的に更新されています。*
