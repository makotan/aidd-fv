# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-28 11:11

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv TUI の右ペイン (`#right`) は、内部に `#git` (GitInfoPanel) と `#ai` (AIChatPanel) を縦に並べた `Vertical` 構造で、CSS で両方とも `height: 1fr` の等分割になっている。ユーザーは Git 情報と AI チャットの可視領域を、シーンに応じて自由に変えたい (例: Git 操作時は git を大きく、AI 対話時は AI を大きく)。

そのため:

1. `#git` と `#ai` の境界に**水平 Splitter** (Y 軸ドラッグ) を入れ、ドラッグでそれぞれの高さを変更可能にする。
2. 変更した高さは `config.yaml` に永続化し、再起動時に復元する。
3. 各ペインには ▼/▲ ボタンを配置し、ワンクリックで「タイトル 1 行に折りたたみ ↔ 元のサイズに復元」を切り替えられるようにする。

ボタンは Splitter 上のオーバーレイ位置に置きたい (タイトル領域を圧迫しない / 操作対象が直感的にわかる)。

---

## ユーザーストーリー

### As a aidd-fv ユーザー
**I want to** Git ペインと AI ペインの高さを個別にドラッグで調整したい
**So that** 利用シーン (Git 操作中心 / AI 対話中心) に応じてペイン配分を最適化できる

### As a 同ユーザー
**I want to** ▼ ボタン 1 押下で対象ペインをタイトル 1 行に畳み、▲ で元のサイズに戻したい
**So that** Splitter をドラッグせずワンクリックで一時的に隠せる / 戻せる

### As a 再起動ユーザー
**I want to** 前回のペイン高さと折りたたみ状態を再起動後にもそのまま再現してほしい
**So that** 毎回レイアウトを調整し直さずに作業を継続できる

---

## 要件定義

### 機能要件 (FR)
1. **FR-001: 縦方向 Splitter**
   - `#git` と `#ai` の間に水平 Splitter (`#splitter-vertical-right` 仮称) を 1 行高で配置
   - マウスドラッグ (Y 軸) で `#git.styles.height` を変更、`#ai` は `1fr` で残余を吸収
   - 下限は仮値 `MIN_GIT_HEIGHT=3`, `MIN_AI_HEIGHT=5` (タイトル + Input 3 行を考慮)
   - 優先度: 高

2. **FR-002: 折りたたみボタン (▼/▲)**
   - `#git` と `#ai` の右上 (Splitter 上のオーバーレイ位置) に ▼ ボタン
   - 折りたたみ中は ▲ に切り替え、押下で元のサイズに復元
   - 折りたたみ後は `height=1` (タイトル枠のみ)、border は表示維持
   - 優先度: 高

3. **FR-003: 高さ・折りたたみ状態の永続化**
   - `AppConfig` に `git_height: int | None`, `ai_height: int | None` (任意), `git_collapsed: bool`, `ai_collapsed: bool` を追加 (具体名は研究/PRD で確定)
   - 既存 `panes` セクション直下に追記し、欠落キーは後方互換 (None / False)
   - 500ms debounce で保存 (既存タイマ再利用)
   - 優先度: 高

4. **FR-004: 起動時の復元**
   - `on_mount` で `git_collapsed/ai_collapsed` および `git_height/ai_height` を読み、適用
   - 端末高さ制約に対してクランプ (両ペイン下限を保証)
   - 優先度: 高

5. **FR-005: 既存トグル (Ctrl+B / 右ペイン全体) との整合**
   - 右ペイン全体が非表示の間は内部 Splitter / ▼ ボタンは無効 (display 連動)
   - 右ペイン再表示時に内部の高さ・折りたたみ状態を復元
   - 優先度: 中

6. **FR-006: 両方折りたたみの扱い (要確認)**
   - 両ペイン同時に折りたたみ可能か / 片方のみ許可かは未確定
   - 優先度: 中

### 非機能要件 (NFR)
- **応答性**: ドラッグ中の再描画は 60fps 相当 (既存 Splitter 同等)
- **後方互換**: 既存 `config.yaml` (新キー欠落) はエラーなく読み込める
- **テスト**: 単体テスト (config の新キー読み書き) + Pilot による E2E (折りたたみ / ドラッグ / 復元)

---

## 技術的考慮事項

### 既存システムとの統合
- `tui_layout.build_main_layout()` で `Vertical(id="right") {GitInfoPanel(#git), AIChatPanel(#ai)}` を構築している箇所に水平 Splitter を 1 つ追加する
- 既存 `Splitter` クラスは X 軸専用設計 (`screen_x` 差分を `styles.width` に反映)。Y 軸対応のため `axis: "x" | "y"` パラメータ拡張、または `VerticalSplitter` サブクラスとして派生
- `tui_pane_state.py` の `make_pending_config` / `flush_save` 周辺を新フィールド対応に拡張
- `app_header.py` の Header ボタンと別系統で、各ペインのタイトル行 / Splitter 上のボタンとして配置

### 技術スタック
- Python 3.12 / Textual 8.2.x / PyYAML 6.x (既存)
- 新規依存なし

### 制約条件
- `#ai-input` は `dock: bottom; height: 3` のため、`#ai` を `height=1` に潰すと dock した Input が表示できなくなる。折りたたみ時は Input を `display: none` にする、または `#ai` 全体の compose 内ロジックを切り替える必要がある (要研究)
- `#git-header` は `height: 2` あり、border 込みで 4 行は最低必要。1 行折りたたみは「border + タイトル文字列」の合計を最小化する CSS 設計が必要

---

## ユーザーインターフェース

### 画面・機能一覧
1. **右ペイン (`#right`)** - 既存。Vertical で git/ai を縦並びにする
2. **`#splitter-vertical-right`** - 新規。Y 軸ドラッグで git/ai 高さを調整
3. **▼/▲ ボタン (各ペイン)** - 新規。Splitter 上にオーバーレイ
   - ▼: ペインを 1 行折りたたみ
   - ▲: 元のサイズに復元

### データフロー (折りたたみ時)
```
ユーザー ▼ クリック
  ↓
on_button_pressed (#collapse-git / #collapse-ai)
  ↓
toggle_pane_collapse(target)
  ├─ 表示中: _last_<target>_height = 現在の高さ
  │          target.styles.height = 1
  │          target.add_class("collapsed")
  └─ 折りたたみ中: target.remove_class("collapsed")
                  target.styles.height = _last_<target>_height (or default)
  ↓
update_collapse_button_label(target)
  ↓
schedule_save_pane_state() (500ms debounce)
```

---

## 確定事項 (イテレーション 2 で確定)

- [x] 折りたたみ後の高さ: **3 行** (border 上下 2 + コンテンツ 1)
- [x] 同時折りたたみ: **NG** (少なくとも一方は常に展開)。折りたたまれている側のボタンを再度押そうとした際の挙動は「他方を自動で展開してから折りたたむ」 = mutual exclusion
- [x] タイトル: GitInfoPanel は既存 `#git-header` を流用、AIChatPanel に `#ai-header` (Static, height: 1) を新規追加
- [x] ショートカット: MVP に含める。**F9 = git pane collapse / F10 = ai pane collapse** を推奨 (Ctrl+G 等は既存 BINDINGS と衝突)

## 残スコープ外

- 両ペイン同時折りたたみ動作 → 不要 (mutual exclusion)
- 別配置のオーバーレイ実装 → Splitter 内 dock 配置で確定

---

*このコンテキストは対話を通じて継続的に更新されています。*
