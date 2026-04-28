# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-28 11:11

[← インデックスに戻る](./index.md)

---

## 調査1: 既存ペイン構造とリサイズ実装

**実施日時**: 2026-04-28 11:11
**目的**: 右ペイン内部の `#git` と `#ai` の現在の構成、既存 Splitter の動作を把握する

### 調査方法
- `Read` で関連ファイルを確認

### 調査結果

#### `src/aidd_fv/commands/tui_layout.py`
- `build_main_layout()` の右側構造:
  ```python
  with Vertical(id="right"):
      yield GitInfoPanel(git=git, cwd=root_path, id="git")
      yield AIChatPanel(agent=agent, id="ai")
  ```
- `Vertical(#right)` 直下に `#git` と `#ai` のみ。両者の境界に Splitter は無し。

#### `src/aidd_fv/commands/widgets/splitter.py`
- 既存 `Splitter(Static)` は **X 軸 (横方向) 専用**:
  - `DEFAULT_CSS`: `width: 1; height: 1fr; background: $primary 30%`
  - `on_mouse_move` で `event.screen_x - drag_origin_x` を delta とし `target.styles.width` を更新
  - `sign` パラメータで左右 (target が広がる方向) を切替
- Y 軸対応版が必要 (新規派生 or 抽象化)

#### `src/aidd_fv/commands/tui_app.tcss`
- `#git { height: 1fr; border: solid $primary; }`
- `#ai { height: 1fr; border: solid $primary; }`
- `#git-header { height: 2; }`, `#git-list { height: 1fr; overflow-x: auto; }`
- `#ai-input { dock: bottom; height: 3; }`, `#ai-log { height: 1fr; }`

→ 折りたたみ時に高さ 1 (= タイトル枠 1 行 + border 2) = **3** と仮定するのが妥当。`#git-list` / `#ai-log` / `#ai-input` を `display: none` または `height: 0` で隠せば視覚的にタイトルだけ残る。

### 関連ファイル
- [src/aidd_fv/commands/tui_layout.py](../../src/aidd_fv/commands/tui_layout.py)
- [src/aidd_fv/commands/widgets/splitter.py](../../src/aidd_fv/commands/widgets/splitter.py)
- [src/aidd_fv/commands/tui_app.tcss](../../src/aidd_fv/commands/tui_app.tcss)

### 結論
- 新規に **水平 Splitter** (`HorizontalSplitter` または `Splitter(axis=...)`) を追加し、`#git` と `#ai` の間に挿入する。
- `Splitter` の現実装は `screen_x` ベース。Y 軸対応のため `axis: "x" | "y"` 引数を追加し、`screen_y` / `styles.height` も扱えるよう拡張するのが最小変更。

---

## 調査2: 設定スキーマと永続化フロー

**実施日時**: 2026-04-28 11:11
**目的**: `AppConfig` への追加フィールドと既存 save/load の互換維持戦略を特定する

### 調査方法
- `services/config.py` を全文確認
- `commands/tui_pane_state.py` の `make_pending_config` / `flush_save` を確認

### 調査結果

#### `services/config.py`
- `AppConfig` (frozen dataclass) は `version`, `tree_width`, `right_width`, `right_visible: bool=True`, `theme: str|None=None`, `ai: AIConfig|None=None` を持つ
- YAML schema:
  ```yaml
  version: 1
  panes:
    tree_width: 30
    right_width: 40
    right_visible: true
  theme: gruvbox
  ai: { ... }
  ```
- 後方互換: `panes.right_visible` も追加時にデフォルト True としてキー欠落を許容している → 同パターンで新キーも追加可能
- `_is_strict_int` で bool 弾きの厳格 int 判定が既に存在

#### `commands/tui_pane_state.py`
- `make_pending_config(app, *, tree_width, right_width, right_visible) -> AppConfig`
- 全 save トリガーがこのヘルパを通る統一パターン
- `restart_save_timer` / `flush_save` で 500ms debounce

### 結論
- `AppConfig` に新フィールドを追加するのが妥当 (追加候補):
  - `git_height: int | None = None` (折りたたみ前の絶対高さ。タイトル/border 込)
  - `git_collapsed: bool = False`
  - `ai_collapsed: bool = False`
- ※ `ai_height` は不要 (`ai` は `1fr` で残余を吸収するため)
- `make_pending_config` の引数も増やし、すべての save トリガで共通化
- YAML 出力箇所 (`save_config`) では「キー欠落」も後方互換として許容するか、常に書くかを決定 → 既存の `right_visible` パターンに倣い**常に書く** (デフォルト値が明示されるほうが安全)

---

## 調査3: 折りたたみ時の見た目と実装案

**実施日時**: 2026-04-28 11:11
**目的**: 「タイトル 1 行に折りたたみ」の具体的な実装手段を整理

### 調査方法
- `widgets/git_info_panel.py` / `widgets/ai_chat_panel.py` を確認

### 調査結果

#### GitInfoPanel
- `Vertical` 構造: `Static(#git-header)` + `OptionList(#git-list)`
- ヘッダ部分は既に存在 → 折りたたみ時は `#git-list` を `display: none` にすれば良い
- ペイン全体高さは `border: solid $primary` (上下 2) + `#git-header` (2) = **4** 行になる
- 視覚的にタイトルのみ残す目的なら高さ 3 (border 込み) で `#git-header` を 1 行に圧縮するか、**ペイン全体の `height: 3`** にして overflow:hidden で吸収する案も

#### AIChatPanel
- ヘッダなし。`RichLog(#ai-log)` + `Input(#ai-input, dock:bottom, height:3)`
- 折りたたみ時に「タイトル」を出すなら、新たにヘッダ Static を compose に追加する必要あり
  - 例: `Static("AI", id="ai-header", classes="pane-title")` を先頭に追加
- 折りたたみ時は `#ai-log` と `#ai-input` を `display: none`

### 結論
- 両ペインに**統一されたタイトルバー**を追加する (例: `#git-title` / `#ai-title` 各 1 行)
- タイトルバー右端に▼/▲ ボタンを置けば、ボタン配置も自然 (Splitter オーバーレイは Textual で正攻法の手段が無い)
- ただし、ユーザー要望は「Splitter 上のオーバーレイ」。対応案は 2 通り:
  - **(A) Splitter 自体を Horizontal コンテナにし、その内部に▼/▲ Button を配置** — 高さ 1 行の Splitter 上にボタンを横並びで dock 配置 (right/left)
  - **(B) タイトルバー方式に倒す** — Splitter は純粋なドラッグハンドル、▼/▲ は各ペインのタイトル右端
- 推奨: **(A)** をユーザー要望通り実装。Splitter 横ライン (1 行) の中に `Button("▼", id="collapse-git")` (左寄せ) と `Button("▲", id="collapse-ai")` (右寄せ) を入れる。Splitter のドラッグ可能領域はボタン以外の部分。

---

## 調査4: 既存トグル (Ctrl+B) との相互作用

**実施日時**: 2026-04-28 11:11
**目的**: 右ペイン全体非表示時に内部 Splitter をどう扱うか

### 調査方法
- `commands/tui_pane_state.py:toggle_right_pane()` を確認

### 調査結果
- `#right` と `#splitter-right` を `display=False` にしている
- `#right` 配下 (`#git` / `#ai` / 新規水平 Splitter) は親の display:False で自動的に非表示
- 新規水平 Splitter は `#right` 配下に置けば自動で連動

### 結論
- 右ペイン全体トグル時に新規水平 Splitter の制御は不要 (親 display で連動)
- 再表示時に内部の高さ・折りたたみ状態は CSS インラインスタイル / クラスで保持されているのでそのまま復元される

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - 既存 `Splitter` を Y 軸対応に拡張するだけ。Textual のマウスイベント API は X/Y どちらも揃っている
  - `AppConfig` への追加フィールドはタイプ厳格チェックパターンが既に確立
  - `tui_pane_state` の集約パターンに乗せれば save トリガーの統一は容易

### リスク
1. **R-001: Textual の Button をドラッグハンドルと同居させた際のイベント競合**
   - 対策: ボタンクリックは `on_button_pressed` で個別ハンドル、Splitter のドラッグ判定はマウスダウン位置がボタン以外であることを確認 (Button が `on_mouse_down` を消費する想定だが念のためテストで検証)
2. **R-002: `#ai` を 1 行に折りたたむ時に `#ai-input` の dock:bottom が悪さをする**
   - 対策: 折りたたみ時は `#ai-input` を `display: none` 明示 (`.collapsed` クラス CSS で制御)
3. **R-003: 端末高さが小さい場合に下限割れ**
   - 対策: `clamp_heights(git_h, terminal_h, ai_collapsed=False)` ヘルパで `MIN_GIT_HEIGHT + MIN_AI_HEIGHT` を保証
4. **R-004: 既存 `#git` / `#ai` テストの破壊**
   - 対策: タイトル要素を新規追加する場合は backward-compatible なデフォルト挙動 (タイトル文字列は固定 `"Git"` / `"AI"` 等) として既存 widget API 互換を保つ

### 推奨アプローチ
- **Phase A**: `Splitter` を `axis: Literal["x", "y"]` 対応に拡張 (既存 X 軸動作は維持)
- **Phase B**: `AppConfig` に `git_height: int | None`, `git_collapsed: bool=False`, `ai_collapsed: bool=False` を追加 + load/save テスト
- **Phase C**: 水平 Splitter を `tui_layout` に挿入し、折りたたみ用 ▼/▲ Button を内部に dock 配置
- **Phase D**: `tui_pane_state` に `toggle_pane_collapse(app, target)` を追加 + save 連携
- **Phase E**: Pilot による E2E (ドラッグ / 折りたたみ / 復元 / 再起動)

---

*調査結果は時系列順に記録されています。*
