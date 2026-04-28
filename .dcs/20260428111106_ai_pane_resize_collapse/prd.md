# PRD: 右ペイン内部 (Git/AI) 個別リサイズ・折りたたみ機能

**作成日**: 2026-04-28
**最終更新**: 2026-04-28
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
`aidd-fv` の TUI 右ペイン (`#right`) 内部にある `#git` (GitInfoPanel) と `#ai` (AIChatPanel) の高さを、両者の境界に新設する**水平 Splitter** のドラッグで個別に調整できるようにする。さらに各ペインに **▼/▲ ボタン**を配置し、ワンクリックで「タイトル 1 行に折りたたみ ↔ 元のサイズに復元」を切り替える。`#git` の高さと両ペインの折りたたみ状態は `config.yaml` に永続化し、再起動時に復元する。

### 背景と目的
- 既存実装は右ペイン全体 (`#right`) の幅と表示/非表示は制御できるが、内部の `#git` / `#ai` は CSS の `height: 1fr` で等分割固定。
- Git 操作中は git を大きく、AI 対話中は AI を大きくしたいというシーン依存の要求がある。
- `Ctrl+B` で右ペイン全体を畳む既存トグルとは別軸の「内部レイアウト」制御を、Splitter ドラッグと折りたたみボタンの両方で提供する。

### 期待される成果
- ユーザーが利用シーンに応じて Git ペインと AI ペインの可視領域比率を直感的に変えられる。
- ▼/▲ ボタンによりワンクリックで一方のペインを最小化し、他方を実質最大化できる。
- レイアウト調整は `config.yaml` に永続化され、再起動後も同じ配分で作業を継続できる。

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv ユーザー
I want to Git ペインと AI ペインの間の境界をドラッグで動かして高さを個別調整したい
So that 利用シーンに応じてペイン配分を最適化でき、ファイル編集と AI 対話のバランスを取れる
```

### セカンダリーユーザーストーリー
```
As a aidd-fv ユーザー
I want to ▼ ボタン 1 押下で対象ペインをタイトル行のみに折りたたみ、▲ で元のサイズに戻したい
So that Splitter をドラッグせずワンクリックで一時的に隠せる / 戻せる
```

```
As a 再起動ユーザー
I want to 前回のペイン高さと折りたたみ状態を再起動後に再現してほしい
So that 毎回レイアウトを調整し直さずに作業を継続できる
```

---

## 3. 機能要件

### 3.1 MVP（Minimum Viable Product）範囲

#### 必須機能

1. **FR-001: 縦方向リサイズ用水平 Splitter**
   - **説明**: 既存 `Splitter(Static)` を `axis: Literal["x", "y"] = "x"` 引数で X/Y 軸両対応に拡張する。Y 軸時は `screen_y` 差分で `target.styles.height` を更新し、DEFAULT_CSS は `width: 1fr; height: 1` に切り替わる。`#git` と `#ai` の間に Y 軸 Splitter (`#splitter-vertical-right`) を 1 行高で配置し、`target = #git` (高さ可変)・`#ai` は `1fr` で残余を吸収する。
   - **受け入れ基準**:
     - [ ] `Splitter` クラスに `axis: Literal["x", "y"]` 引数が追加され、デフォルト `"x"` で既存 X 軸動作を維持する
     - [ ] Y 軸時は `on_mouse_move` で `event.screen_y - drag_origin_y` を delta として `target.styles.height` を更新する
     - [ ] DEFAULT_CSS が axis に応じて `width: 1; height: 1fr` ↔ `width: 1fr; height: 1` に切り替わる
     - [ ] `#splitter-vertical-right` がドラッグ可能で、`#git` の高さがマウス移動量に追従する
     - [ ] `#ai` は `1fr` のまま残余を吸収する (高さは Splitter と `#git` から自動算出)
     - [ ] 既存 X 軸 Splitter (`#splitter-left` / `#splitter-right`) の挙動に回帰がない
   - **優先度**: 高
   - **見積もり**: 0.5 日

2. **FR-002: 折りたたみボタン (▼/▲) を Splitter 内部に配置**
   - **説明**: 新規水平 Splitter の内部に `Button("▼", id="collapse-git")` を左寄せ dock、`Button("▲", id="collapse-ai")` を右寄せ dock で配置する。Splitter 自体はドラッグハンドルとして機能する 1 行領域で、ボタンクリック時はボタン側で `event.stop()` 等によりドラッグ判定を抑止する。
   - **受け入れ基準**:
     - [ ] Splitter 1 行内に ▼ (左) と ▲ (右) のボタンが視覚的に表示される
     - [ ] ボタン以外の領域でマウスドラッグが発生したときのみ Splitter のリサイズが動く
     - [ ] ボタン押下時は `on_button_pressed` だけが発火し、Splitter のドラッグハンドラは発火しない
     - [ ] ▼ Button (`#collapse-git`) 押下で Git ペインの折りたたみがトグルされる
     - [ ] ▲ Button (`#collapse-ai`) 押下で AI ペインの折りたたみがトグルされる
   - **優先度**: 高
   - **見積もり**: 0.4 日

3. **FR-003: ペイン折りたたみ動作**
   - **説明**: 折りたたみ時は対象ペイン全体の `height: 3` (border 上下 2 + コンテンツ 1) に固定し、`.collapsed` クラスを付与して内部子要素 (`#git-list` / `#ai-log` / `#ai-input`) を CSS で `display: none` にする。AIChatPanel には新規 `Static("AI", id="ai-header", classes="pane-title")` を compose 先頭に追加し、折りたたみ中もタイトルだけは表示する (GitInfoPanel は既存 `#git-header` 流用)。再押下で `.collapsed` を外し、記憶した高さに戻す。
   - **受け入れ基準**:
     - [ ] AIChatPanel の compose 先頭に `Static("AI", id="ai-header", classes="pane-title")` が追加される
     - [ ] `#git.collapsed` / `#ai.collapsed` の CSS 規則で内部子要素が `display: none` になる
     - [ ] 折りたたみ時、対象ペインの高さが 3 行 (border 込) に固定される
     - [ ] 折りたたみ中も `#git-header` / `#ai-header` のタイトルは表示される
     - [ ] 再押下で `.collapsed` が外れ、`_last_<target>_height` または `cfg.git_height` の値に戻る
     - [ ] ボタンラベルは折りたたみ前 ▼ / 折りたたみ中 ▲ で切り替わる
   - **優先度**: 高
   - **見積もり**: 0.4 日

4. **FR-004: 同時折りたたみの相互排他 (mutual exclusion)**
   - **説明**: 折りたたみ要求時、他方が既に折りたたみ中であれば他方を自動で展開してから自分を折りたたむ。状態遷移は `tui_pane_state` に追加するヘルパで集約する。
   - **受け入れ基準**:
     - [ ] `#ai` が折りたたみ中に `#git` の ▼ を押すと、まず `#ai` が展開され、続けて `#git` が折りたたまれる
     - [ ] `#git` が折りたたみ中に `#ai` の ▲ を押すと、まず `#git` が展開され、続けて `#ai` が折りたたまれる
     - [ ] 両方が同時に `.collapsed` になる状態が一時的にも発生しない (テストで検証)
     - [ ] ヘルパは `tui_pane_state.toggle_pane_collapse(app, target: Literal["git", "ai"])` として集約される
   - **優先度**: 高
   - **見積もり**: 0.3 日

5. **FR-005: 高さ・折りたたみ状態の永続化**
   - **説明**: `AppConfig` に `git_height: int | None = None` (折りたたみ前の絶対高さ。None = 未保存)、`git_collapsed: bool = False`、`ai_collapsed: bool = False` を追加する。`config.yaml` の `panes` セクション直下に常に出力する (既存 `right_visible` パターン踏襲)。500ms debounce で `make_pending_config` 経由で保存する。
   - **受け入れ基準**:
     - [ ] `AppConfig` に `git_height: int | None = None` / `git_collapsed: bool = False` / `ai_collapsed: bool = False` が追加される
     - [ ] `save_config` で YAML payload に `panes.git_height` / `panes.git_collapsed` / `panes.ai_collapsed` が常に書かれる
     - [ ] `load_config` は欠落キーをデフォルト値で読み込み、警告なしで動作する (後方互換)
     - [ ] `git_height` は `_is_strict_int` で厳格 int 判定 (bool 弾き)、不正型 → 警告 `_WARN_GIT_HEIGHT_INVALID` + None
     - [ ] `git_collapsed` / `ai_collapsed` は `isinstance(v, bool)` で厳格 bool 判定、不正型 → 警告 `_WARN_GIT_COLLAPSED_INVALID` / `_WARN_AI_COLLAPSED_INVALID` + False
     - [ ] `make_pending_config` の引数に `git_height` / `git_collapsed` / `ai_collapsed` が追加され、すべての save トリガが本ヘルパを通る
     - [ ] Splitter ドラッグ完了 / 折りたたみトグル後 500ms debounce で `config.yaml` に保存される
   - **優先度**: 高
   - **見積もり**: 0.5 日

6. **FR-006: 起動時の状態復元**
   - **説明**: `on_mount` で `cfg.git_collapsed` / `cfg.ai_collapsed` / `cfg.git_height` を読み、以下の順で適用する: (1) `git_height` を `clamp_heights` に通して `#git.styles.height` に反映、(2) `git_collapsed` / `ai_collapsed` が True なら `.collapsed` クラスを付与、(3) ボタンラベルを現在状態に合わせて更新。
   - **受け入れ基準**:
     - [ ] `cfg.git_height` が None でない場合、`#git.styles.height` に値が反映される
     - [ ] `cfg.git_collapsed == True` の場合、起動時に `#git.collapsed` クラス付き、ボタン ▲ で起動する
     - [ ] `cfg.ai_collapsed == True` の場合、起動時に `#ai.collapsed` クラス付き、ボタン ▲ で起動する
     - [ ] 端末高さが小さく下限を割る場合は `clamp_heights` でクランプされる
     - [ ] mutual exclusion 違反 (両方 True) を読み込んだ場合は `ai_collapsed` を優先で False に矯正し、警告ログを出す
   - **優先度**: 高
   - **見積もり**: 0.2 日

7. **FR-007: 下限値クランプ**
   - **説明**: 端末高さに対する下限保証として、`MIN_GIT_HEIGHT = 4` (border 2 + header 2)、`MIN_AI_HEIGHT = 6` (border 2 + ai-header 1 + ai-input 3) を `services/config.py` に定数として定義し、`clamp_heights(git_h: int, terminal_h: int) -> int` ヘルパを追加する。`git_h` は `[MIN_GIT_HEIGHT, terminal_h - MIN_AI_HEIGHT - 1]` (Splitter 1 行) の範囲にクランプする。
   - **受け入れ基準**:
     - [ ] `services/config.py` に `MIN_GIT_HEIGHT = 4` / `MIN_AI_HEIGHT = 6` が定義される
     - [ ] `clamp_heights(git_h, terminal_h) -> int` がモジュール公開関数として提供される
     - [ ] `git_h < MIN_GIT_HEIGHT` の場合は `MIN_GIT_HEIGHT` を返す
     - [ ] `git_h > terminal_h - MIN_AI_HEIGHT - 1` の場合は `terminal_h - MIN_AI_HEIGHT - 1` を返す
     - [ ] `terminal_h` が極端に小さい (`MIN_GIT_HEIGHT + MIN_AI_HEIGHT + 1` 未満) ケースでもクラッシュしない
   - **優先度**: 中
   - **見積もり**: 0.2 日

8. **FR-008: キーボードショートカット (F9 / F10)**
   - **説明**: `TuiApp.BINDINGS` に `Binding("f9", "toggle_git_collapse", "Git collapse")` と `Binding("f10", "toggle_ai_collapse", "AI collapse")` を追加する。既存 BINDINGS (Ctrl+S/R/G/A/Q/B 等) と衝突しない F-キーを採用。
   - **受け入れ基準**:
     - [ ] `BINDINGS` に F9 / F10 が追加される
     - [ ] F9 押下で `#collapse-git` クリックと同じ挙動になる
     - [ ] F10 押下で `#collapse-ai` クリックと同じ挙動になる
     - [ ] Footer に `F9 Git collapse` / `F10 AI collapse` が表示される
     - [ ] 既存 Ctrl+G (Git refresh) / Ctrl+A (AI palette) / Ctrl+B (右ペイントグル) と衝突しない
   - **優先度**: 中
   - **見積もり**: 0.1 日

9. **FR-009: 既存トグル (Ctrl+B / 右ペイン全体非表示) との整合**
   - **説明**: 右ペイン非表示時は新規水平 Splitter とボタンも親 `#right` の display:False で連動して非表示になる (Textual の親 display 連動を活用)。再表示時は `.collapsed` クラスとインライン高さでそのまま復元される。
   - **受け入れ基準**:
     - [ ] 新規水平 Splitter は `#right` の子要素として配置される
     - [ ] Ctrl+B で `#right.display = False` にすると Splitter / ▼▲ ボタンも自動で非表示
     - [ ] 再表示 (`#right.display = True`) 時に `.collapsed` クラスと `#git.styles.height` がそのまま復元される
     - [ ] 既存 `toggle_right_pane` のロジックに変更が不要 (親 display 連動)
   - **優先度**: 中
   - **見積もり**: 0.1 日

#### 除外する機能（将来的に実装予定）

- **AI ペインの絶対高さ保存** - 理由: `#ai` は `1fr` で残余吸収するため `git_height` だけで一意に決まる。将来的にレイアウト方針が変わった場合に再検討。
- **折りたたみアニメーション** - 理由: Textual のアニメ API は使えるが MVP では不要。
- **ペイン高さの個別永続化を Tree/View にも展開** - 理由: 別 PRD のスコープ。

### 3.2 フェーズ2以降の機能

- 折りたたみのアニメーション (Textual `animate`)
- 折りたたみ時のサマリ表示 (例: Git のブランチ名 / AI の最新メッセージ要約)
- ペイン上下入れ替え (Git を下、AI を上)

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: 折りたたみ操作 (ボタン / F9 / F10) の視覚反映は 100ms 以内
- **ドラッグ追随**: Splitter ドラッグ中の再描画は既存 X 軸 Splitter と同等 (60fps 相当)
- **設定保存**: 500ms debounce で `config.yaml` 書き込み (既存 `_save_timer` 再利用)

### 4.2 セキュリティ
- 該当なし（ローカル CLI ツール）。`config.yaml` の atomic write は既存 `save_config` をそのまま利用。

### 4.3 可用性・信頼性
- **後方互換**: 既存 `config.yaml` (`git_height` / `git_collapsed` / `ai_collapsed` キー無し) を読み込んでもエラー/警告なく動作
- **型不正検知**: 既存 `_is_strict_int` / `isinstance(v, bool)` パターンを踏襲し、不正型は警告 + デフォルト値に矯正
- **エラーハンドリング**: 設定保存失敗時は既存の通知パターン

### 4.4 保守性・拡張性
- **コード品質**: Ruff lint clean、行長 88、絶対 import (`from aidd_fv...`)、型ヒント必須
- **テストカバレッジ**: 新規追加コードは単体テスト + Textual Pilot による E2E テスト
- **ドキュメント**: `docs/dev/context.md` に水平 Splitter と折りたたみフローを追記

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### システム構成
```
TuiApp (App)
 ├─ AppHeader (既存)
 ├─ Horizontal
 │   ├─ #tree
 │   ├─ #splitter-left (Splitter axis="x")
 │   ├─ #view
 │   ├─ #splitter-right (Splitter axis="x")
 │   └─ #right (Vertical)
 │       ├─ #git (GitInfoPanel)              ← height 可変 / .collapsed 制御
 │       ├─ #splitter-vertical-right         ← NEW: Splitter axis="y"
 │       │   ├─ Button#collapse-git (左 dock, ▼)
 │       │   └─ Button#collapse-ai (右 dock, ▲)
 │       └─ #ai (AIChatPanel)                ← 1fr / .collapsed 制御
 │           ├─ #ai-header (NEW: Static "AI")
 │           ├─ #ai-log
 │           └─ #ai-input (dock: bottom)
 └─ Footer
```

#### コンポーネント

- **Frontend (TUI)**:
  - `Splitter` (既存変更) - `commands/widgets/splitter.py` に `axis` 引数追加
  - `AIChatPanel` (既存変更) - `commands/widgets/ai_chat_panel.py` に `#ai-header` 追加
  - `tui_layout.py` (既存変更) - `#right` 配下に水平 Splitter とボタン追加
  - `tui_pane_state.py` (既存変更) - `toggle_pane_collapse` ヘルパ追加、`make_pending_config` 引数追加
  - `tui_app.py` (既存変更) - F9/F10 アクション、起動時復元
  - `tui_app.tcss` (既存変更) - `.collapsed` 用 CSS、Splitter axis Y 用スタイル
- **Backend / DB**: なし
- **設定永続化**: `services/config.py` (既存変更)

### 5.2 データモデル

#### `AppConfig` 拡張

| フィールド | 型 | デフォルト | 用途 |
|----------|----|-----------|------|
| `git_height` | `int \| None` | `None` | `#git` の絶対高さ (折りたたみ前)。None = 未保存=初期値 (1fr 等分) |
| `git_collapsed` | `bool` | `False` | `#git` を折りたたみ状態で起動するか |
| `ai_collapsed` | `bool` | `False` | `#ai` を折りたたみ状態で起動するか |

#### `config.yaml` スキーマ

```yaml
version: 1
panes:
  tree_width: 30
  right_width: 40
  right_visible: true
  git_height: 12          # NEW
  git_collapsed: false    # NEW
  ai_collapsed: false     # NEW
theme: gruvbox
ai: { ... }
```

#### 警告メッセージ定数 (`services/config.py`)

```python
_WARN_GIT_HEIGHT_INVALID = "panes.git_height: 整数以外が指定されました。デフォルトを使用します。"
_WARN_GIT_COLLAPSED_INVALID = "panes.git_collapsed: 真偽値以外が指定されました。False を使用します。"
_WARN_AI_COLLAPSED_INVALID = "panes.ai_collapsed: 真偽値以外が指定されました。False を使用します。"
```

### 5.3 API設計

#### 内部 API（クラス/メソッド）の変更

1. **`Splitter.__init__(*, axis: Literal["x", "y"] = "x", sign: int = 1, target_id: str)`** (既存変更)
   - `axis="y"` 時は `screen_y` ベースで `target.styles.height` を更新
   - DEFAULT_CSS は axis に応じて class 切り替え or 動的セット

2. **`tui_pane_state.toggle_pane_collapse(app, target: Literal["git", "ai"]) -> None`** (新規)
   - 動作:
     ```
     other = "ai" if target == "git" else "git"
     other_widget = app.query_one(f"#{other}")
     if other_widget.has_class("collapsed"):
         expand_pane(app, other)  # mutual exclusion
     target_widget = app.query_one(f"#{target}")
     if target_widget.has_class("collapsed"):
         expand_pane(app, target)
     else:
         collapse_pane(app, target)
     update_collapse_button_labels(app)
     schedule_save_pane_state(app)
     ```

3. **`tui_pane_state.collapse_pane(app, target) -> None`** / **`expand_pane(app, target) -> None`** (新規)
   - `collapse_pane`: `_last_<target>_height = widget.size.height` を退避、`.collapsed` 付与
   - `expand_pane`: `.collapsed` 除去、`widget.styles.height = _last_<target>_height` で復元

4. **`tui_pane_state.make_pending_config(app, *, tree_width, right_width, right_visible, git_height, git_collapsed, ai_collapsed) -> AppConfig`** (既存変更)
   - 引数に新フィールド 3 つを追加し、全 save トリガで本ヘルパを通すパターンを維持

5. **`TuiApp.action_toggle_git_collapse(self) -> None`** / **`action_toggle_ai_collapse(self) -> None`** (新規)
   - F9 / F10 から起動。内部で `toggle_pane_collapse(self, "git" | "ai")` を呼ぶ

6. **`TuiApp.on_button_pressed`** (既存変更)
   - `event.button.id == "collapse-git"` / `"collapse-ai"` 分岐を追加

7. **`load_config()` / `save_config()`** (既存変更)
   - `panes.git_height` / `panes.git_collapsed` / `panes.ai_collapsed` の読み書き対応

8. **`services/config.py: clamp_heights(git_h: int, terminal_h: int) -> int`** (新規)
   - 下限 / 上限クランプヘルパ

### 5.4 UI/UX設計

#### 画面要素

1. **`#splitter-vertical-right`** (新規, 1 行高)
   - 左端: `Button("▼", id="collapse-git")` (折りたたみ時 `▲`)
   - 中央: ドラッグハンドル領域 (Splitter 既定背景)
   - 右端: `Button("▲", id="collapse-ai")` (折りたたみ時 `▼`)

2. **`#ai-header`** (新規, AIChatPanel 内 Static, height: 1)
   - 表示文字列: `"AI"`
   - `.pane-title` クラス付き (CSS で背景・文字色を統一)

#### ユーザーフロー

```
[起動]
  ↓
load_config() → cfg.git_height / cfg.git_collapsed / cfg.ai_collapsed 取得
  ↓
on_mount() で
  - clamp_heights(cfg.git_height, terminal_h) を #git.styles.height に反映
  - cfg.git_collapsed → #git.add_class("collapsed")
  - cfg.ai_collapsed  → #ai.add_class("collapsed")
  - ボタンラベル更新
  ↓
[ユーザー: Splitter ドラッグ]
  ↓
on_mouse_move (axis="y") → #git.styles.height = base + delta_y * sign
  ↓
on_mouse_up → schedule_save_pane_state() (500ms debounce)

[ユーザー: ▼/▲ クリック or F9/F10]
  ↓
toggle_pane_collapse(app, target)
  ├─ 他方が折りたたみ中なら expand_pane(other) (mutual exclusion)
  └─ target を expand or collapse
  ↓
ボタンラベル更新 + schedule_save_pane_state()
```

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ A: Splitter Y 軸対応（見積もり: 0.5 日）

1. **task-001: `Splitter` に `axis: Literal["x", "y"]` 引数追加**
   - 内容: `commands/widgets/splitter.py` の `__init__` に axis 引数、`on_mouse_move` を axis 分岐
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: なし

2. **task-002: DEFAULT_CSS / mount 時 styles の axis 切替**
   - 内容: axis="y" 時は `width: 1fr; height: 1` に切替 (CSS class or `on_mount` で動的セット)
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: task-001

3. **task-003: `tests/test_splitter_axis.py` 追加**
   - 内容: axis="x" / "y" それぞれで `target.styles.width` / `target.styles.height` が正しく更新されることを検証 (Textual Pilot で marker drag)
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-002

#### フェーズ B: 設定スキーマ拡張（見積もり: 0.5 日）

4. **task-004: `AppConfig` に 3 フィールド追加**
   - 内容: `services/config.py` の `AppConfig` に `git_height` / `git_collapsed` / `ai_collapsed` を追加
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: なし

5. **task-005: `load_config` / `save_config` 対応 + `clamp_heights` 追加**
   - 内容: 後方互換読み込み・型不正警告・YAML 出力に常に書く・`clamp_heights` 関数定義・`MIN_GIT_HEIGHT` / `MIN_AI_HEIGHT` 定数追加
   - 担当: 開発者
   - 見積もり: 0.3 日
   - 依存: task-004

6. **task-006: config の単体テスト追加**
   - 内容: `tests/test_config_*.py` に新キーの保存/読込/欠落/型不正/`clamp_heights` テストを追加
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-005

#### フェーズ C: Layout / Widget 変更（見積もり: 0.6 日）

7. **task-007: `AIChatPanel` に `#ai-header` を追加**
   - 内容: `widgets/ai_chat_panel.py` の compose 先頭に `Static("AI", id="ai-header", classes="pane-title")` を yield
   - 担当: 開発者
   - 見積もり: 0.1 日
   - 依存: なし

8. **task-008: `tui_layout.py` に水平 Splitter とボタン挿入**
   - 内容: `#right` 内 `#git` と `#ai` の間に `Splitter(axis="y", id="splitter-vertical-right")` を配置し、その内部に `Button("▼", id="collapse-git")` (左 dock) / `Button("▲", id="collapse-ai")` (右 dock) を yield
   - 担当: 開発者
   - 見積もり: 0.3 日
   - 依存: task-001, task-007

9. **task-009: `tui_app.tcss` に `.collapsed` / `#ai-header` / Splitter axis Y 用スタイル追加**
   - 内容: `#git.collapsed`, `#ai.collapsed` で内部子要素 `display: none`、ペイン高さ 3 行固定、`#ai-header` の高さ 1 行・背景・文字色、Splitter Y 軸の見た目
   - 担当: 開発者
   - 見積もり: 0.2 日
   - 依存: task-008

#### フェーズ D: アクション / 状態管理（見積もり: 0.7 日）

10. **task-010: `tui_pane_state.toggle_pane_collapse` / `collapse_pane` / `expand_pane` 追加**
    - 内容: mutual exclusion を含む状態遷移ヘルパを実装、`_last_git_height` / `_last_ai_height` を `TuiApp` に追加
    - 担当: 開発者
    - 見積もり: 0.3 日
    - 依存: task-006, task-009

11. **task-011: `make_pending_config` 引数拡張 + 全 save トリガ更新**
    - 内容: 既存呼び出し全てに新引数を追加、Splitter ドラッグ完了 / 折りたたみトグルから本ヘルパ経由で保存予約
    - 担当: 開発者
    - 見積もり: 0.2 日
    - 依存: task-010

12. **task-012: `TuiApp.action_toggle_git_collapse` / `action_toggle_ai_collapse` 実装 + BINDINGS 追加**
    - 内容: F9/F10 アクション、`on_button_pressed` 分岐 (`#collapse-git` / `#collapse-ai`)、ボタンラベル更新ヘルパ
    - 担当: 開発者
    - 見積もり: 0.1 日
    - 依存: task-010

13. **task-013: `on_mount` で起動時状態復元**
    - 内容: `cfg.git_height` を `clamp_heights` 経由で適用、`cfg.git_collapsed` / `cfg.ai_collapsed` で `.collapsed` 付与、両方 True なら `ai_collapsed` 優先で False に矯正してログ
    - 担当: 開発者
    - 見積もり: 0.1 日
    - 依存: task-010

#### フェーズ E: テスト・統合（見積もり: 0.7 日）

14. **task-014: `tests/test_pane_collapse_state.py` 追加**
    - 内容: `toggle_pane_collapse` の単体テスト (collapse/expand/mutual exclusion/ボタンラベル)
    - 担当: 開発者
    - 見積もり: 0.2 日
    - 依存: task-013

15. **task-015: `tests/test_pane_collapse_e2e.py` 追加 (Textual Pilot)**
    - 内容: ボタンクリック / F9 / F10 / Splitter ドラッグ / 再起動復元の各シナリオ
    - 担当: 開発者
    - 見積もり: 0.4 日
    - 依存: task-013

16. **task-016: ドキュメント更新**
    - 内容: `docs/dev/context.md` の TUI レイアウト節に水平 Splitter と折りたたみフローを追記、README にショートカット (F9/F10) を追記
    - 担当: 開発者
    - 見積もり: 0.1 日
    - 依存: task-015

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: Splitter Y 軸対応 | task-001〜003 完了、X/Y 両軸テスト通過 | 着手+0.5 営業日 |
| M2: 設定スキーマ拡張 | task-004〜006 完了、後方互換テスト通過 | 着手+1 営業日 |
| M3: UI / アクション実装 | task-007〜013 完了、手動操作で折りたたみ・ドラッグ確認 | 着手+2.5 営業日 |
| M4: テスト・ドキュメント完了 | task-014〜016 完了、CI green | 着手+3.5 営業日 |

総工数見積もり: 約 3 日（営業日換算 4 日: バッファ込み）

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**:
  - `Splitter` の axis="x" / "y" それぞれの `on_mouse_move` 挙動
  - `AppConfig` の新フィールド (`git_height` / `git_collapsed` / `ai_collapsed`) 読み書き
  - `load_config` の欠落キー / 型不正 / 正常値の各分岐
  - `clamp_heights` の境界値 (下限 / 上限 / 端末極小)
  - `toggle_pane_collapse` の mutual exclusion 動作
- **カバレッジ目標**: 95%+
- **重点項目**: 後方互換 (既存 `config.yaml` 読み込み) / mutual exclusion 違反矯正

### 7.2 統合テスト
- **対象**: `make_pending_config` から `save_config` までの一連の流れ
- **シナリオ**:
  - Splitter ドラッグ → 500ms debounce 内に折りたたみ → 最終状態のみ保存
  - 折りたたみ → 再起動 → `on_mount` で `.collapsed` 復元
  - 両方 True を仕込んだ `config.yaml` を読み込み → 矯正されて起動

### 7.3 E2Eテスト (Textual Pilot)
- **対象**: 実 TUI の動作
- **ユーザーシナリオ**:
  1. アプリ起動 → `#git` / `#ai` が等分割で表示される
  2. `#splitter-vertical-right` を Y 軸ドラッグ → `#git` の高さが変化、`#ai` が残余を吸収
  3. `#collapse-git` クリック → `#git` がタイトル 1 行に折りたたまれる、ボタンが ▲ に切替
  4. F10 押下 → `#ai` が折りたたまれる、同時に `#git` が展開される (mutual exclusion)
  5. アプリ終了 → 再起動 → 折りたたみ状態と `git_height` が復元される
  6. Ctrl+B で右ペイン全体を畳む → 折りたたみ状態は CSS class で保持 → 再表示で復元

### 7.4 パフォーマンステスト
- **対象**: 折りたたみ操作 / ドラッグの応答時間
- **合格基準**: トグル後の視覚反映 100ms 以内、ドラッグ追随は既存 X 軸 Splitter と同等

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| Textual の Button が Splitter のドラッグハンドラとイベント競合する | 高 | 中 | ボタン側で `event.stop()` を呼び、Splitter の `on_mouse_down` でターゲットがボタンならドラッグ開始しない条件を入れる。`tests/test_pane_collapse_e2e.py` でドラッグ開始位置がボタン上の場合に高さが変わらないことを検証 |
| `#ai-input` の `dock: bottom` が `.collapsed` 中に表示位置を崩す | 中 | 中 | `.collapsed` クラス CSS で `#ai-input { display: none }` を明示。E2E で折りたたみ中の表示を検証 |
| 端末高さが下限合計を下回る | 中 | 低 | `clamp_heights` で `terminal_h - MIN_AI_HEIGHT - 1` 上限を保証、`MIN_GIT_HEIGHT + MIN_AI_HEIGHT + 1` 未満時はクラッシュせずエラーメッセージなしでクランプ |
| `AppConfig` フィールド追加で既存テストが大量に壊れる | 中 | 中 | 全フィールドにデフォルト値を付ける (`= None` / `= False`)、既存 fixture は無修正で動作 |
| `git_collapsed` / `ai_collapsed` が両方 True で保存される競合状態 | 中 | 低 | `toggle_pane_collapse` の mutual exclusion で論理的に発生不可、`load_config` 時の矯正でフェイルセーフ |
| Splitter axis 切替で X 軸の既存挙動に回帰 | 高 | 中 | `tests/test_splitter_axis.py` で X 軸の既存挙動も明示的にカバー |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| F9/F10 が一部ターミナル (古い tmux 等) で送信されない | 中 | 低 | 既存の Ctrl+G / Ctrl+A よりは安全だが、将来的に keybindings 設定可能化を検討。当面は ▼/▲ ボタンを併設しているため代替手段あり |
| 折りたたみで AI の通知が見えなくなり混乱する | 低 | 中 | `#ai-header` のラベルは固定 `"AI"` で MVP は十分。将来的に未読件数表示など拡張余地あり |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- Textual (既存) - `Splitter` の Y 軸対応 / `Button` のイベント分離 / `.collapsed` クラス CSS
- pyyaml (既存) - 設定 YAML 読み書き

### 9.2 ビジネス的依存
- なし

### 9.3 前提条件
- 既存の右ペイン構造 (`#right` Vertical 内に `#git` と `#ai`) が変更されないこと
- 既存 X 軸 Splitter (`#splitter-left` / `#splitter-right`) が引き続き動作すること
- `services/config.py` の `AppConfig` を中心とした永続化パターンを継続使用

---

## 10. 成功の指標（KPI）

### 定量的指標
- **折りたたみ応答時間**: 100ms 以内、計測方法: Textual Pilot による wait_for_idle
- **ドラッグ追随**: 既存 X 軸 Splitter と差分なし、計測方法: 手動 + Pilot
- **テストカバレッジ**: 新規追加コード 95%+、計測方法: `uv run pytest --cov`
- **後方互換**: 既存 `config.yaml` 読み込みでエラー 0 件、計測方法: 後方互換テスト

### 定性的指標
- ユーザーが利用シーンに応じて自然にペイン配分を変えられる
- ▼/▲ ボタンの位置と挙動が直感的に理解できる

---

## 11. リリース計画

### 11.1 リリース戦略
- **リリース方法**: 通常の version bump（パッチリリースで十分）
- **ロールバック計画**: 新フィールドは optional / デフォルト値付きなので、機能を revert しても既存 `config.yaml` への影響なし

### 11.2 移行計画
- 既存ユーザー: 何もしなくて良い。次回の Splitter ドラッグ / 折りたたみ操作時に新キーが追記される
- 新規ユーザー: デフォルト等分割 / 折りたたみなしで起動

### 11.3 トレーニング・ドキュメント
- **ユーザードキュメント**: README にショートカット F9 / F10 を追記
- **開発者ドキュメント**: `docs/dev/context.md` の TUI レイアウト節に水平 Splitter と折りたたみフローを追記
- **トレーニング**: 不要 (TUI の自然な操作で発見可能)

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md) - セッションの全対話記録
- [コンテキスト](./context.md) - 整理された要件情報
- [調査結果](./research.md) - 技術調査の詳細

---

## 13. 承認

| 役割 | 名前 | 承認日 | ステータス |
|------|------|--------|-----------|
| プロダクトオーナー | makotan | - | Pending |
| テックリード | - | - | Pending |
| アーキテクト | - | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|---------|--------|
| 2026-04-28 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前に関係者のレビューと承認を得てください。*
