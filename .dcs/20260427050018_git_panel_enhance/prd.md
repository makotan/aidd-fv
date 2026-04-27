# PRD: GitInfoPanel 強化（worktree 識別 + 更新ファイル一覧クリック連動）

**作成日**: 2026-04-27
**最終更新日**: 2026-04-27
**ステータス**: Draft
**優先度**: 中
**対象プロダクト**: aidd-fv (Python / Typer / Textual TUI ファイルエクスプローラ)
**関連セッション**: `.dcs/20260427050018_git_panel_enhance/`

---

## 1. エグゼクティブサマリー

aidd-fv の TUI 右上に配置されている `GitInfoPanel` は、現在 `Static` ウィジェット 1 個に branch 名と `git status -s` の結果をそのまま流し込むだけの最小実装である。本 PRD では、このパネルを次の 3 軸で強化する。

1. **worktree 識別アイコン**: branch 名の隣に `🌿`（main worktree）/ `🌴`（linked worktree）を表示し、複数 worktree 環境での現在地誤認を防ぐ。
2. **更新ファイル一覧の構造化表示 + スクロール**: ステータス記号 + 相対パス形式の一覧を `OptionList` として描画し、行数・パス長に依存せず全件閲覧できるようにする。
3. **クリック連動**: 一覧行を選択すると中央 `FileViewPane` に該当ファイルを開き、左 `_ExplorerTree`（DirectoryTree）でも対象パスまで自動展開・選択する。

サービス層は純粋関数を 2 つ追加するだけで済み、Widget 層は内部構造を `Vertical(Static, OptionList)` に差し替える。既存の `Ctrl+G` / `FileViewPane.Saved` 経由の更新トリガと DI 設計（`GitInfoService`）を維持し、テスト容易性は引き続き担保する。

---

## 2. ユーザーストーリー

### US-01: 変更ファイルへの直行
**As a** aidd-fv 利用者
**I want to** 右上の更新ファイル一覧から、変更中のファイルを直接クリックして開けるようにしたい
**So that** Tree から探さずに即座に編集対象に到達でき、レビュー・修正サイクルが短くなる

**受け入れ基準**:
- 一覧の任意の行を選択すると、中央 FileViewPane が該当ファイルを表示する
- 同時に左 DirectoryTree が該当ファイルまで自動展開され、ノードがハイライトされる
- 行数 50 件、パス長 200 文字でも UI が破綻しない

### US-02: worktree の現在地確認
**As a** linked worktree を併用する開発者
**I want to** ヘッダ表示でいま自分が main 側か linked 側かを判別したい
**So that** ブランチ名だけでは紛らわしい複数 worktree 構成でも、誤ったツリーで作業するミスを防げる

**受け入れ基準**:
- main worktree では branch 名の左に `🌿` が表示される
- `git worktree add` で作成した linked worktree では `🌴` が表示される
- 非 git ディレクトリ / `git` 未インストール環境ではアイコンも例外も出さず、`(not a git repo)` のみを表示する

### US-03: 大量更新時の閲覧
**As a** 大規模変更レビュー中の利用者
**I want to** 更新ファイルが画面高さを超えても全件確認したい
**So that** スクロールアウトした変更を見落とさずに済む

**受け入れ基準**:
- 行数が右ペイン高さを超えると縦スクロール可能になる
- パスが右ペイン幅を超える場合は末尾省略（`…`）で 1 行に収め、横スクロールで UI が崩れない

---

## 3. 機能要件

### 3.1 MVP（必須）

| ID | 要件 | 優先度 | 受け入れ基準 |
|----|------|--------|--------------|
| FR-01 | worktree 種別を判定し、branch ヘッダに `🌿` / `🌴` を併記する | 高 | main / linked / 非 git の 3 ケースで表示が切り替わる |
| FR-02 | 更新ファイル一覧をステータス記号 + 相対パス形式で 1 ファイル 1 行表示する | 高 | `get_status_map` の全エントリが UI 上に出現する |
| FR-03 | ステータスコード → 表示記号の変換を services 層の純粋関数として提供する | 高 | M / A / D / R / ?? / UU の 6 種が単体テストで検証される |
| FR-04 | `OptionList` 内蔵スクロールで縦スクロール可能にする | 高 | 行数が高さを超えても全件アクセス可能 |
| FR-05 | パスが幅を超える場合は末尾省略（`…`）で吸収する | 中 | 200 文字パスでもレイアウト破綻なし |
| FR-06 | 一覧行クリック / Enter で `GitInfoPanel.FileChosen(path: Path)` Message を post する | 高 | `Pilot` テストで Message 発火が確認できる |
| FR-07 | `TuiApp.on_git_info_panel_file_chosen` で `current_path` を更新し、`_ExplorerTree.reveal_path(path)` を呼ぶ | 高 | クリック後に FileViewPane と Tree の両方が連動する |
| FR-08 | `_ExplorerTree.reveal_path(path)` を実装し、ルート→子方向に `expand()` を呼んで最終ノードを `select_node` する | 高 | 未ロード祖先を含むパスでも展開・選択される |
| FR-09 | `Ctrl+G` および `FileViewPane.Saved` 受信時にヘッダと一覧の両方が再構築される | 中 | 既存の `refresh_status()` 経路にぶら下がる |
| FR-10 | 非 git ディレクトリでは `(not a git repo)` のみを表示し、一覧は空または非表示にする | 中 | 既存挙動を維持 |

### 3.2 除外（本フェーズではやらない）

- 一覧行の右クリックメニュー（差分表示、stage / unstage 等のアクション）
- 一覧の並び替え・フィルタ UI
- 一覧へのキーボードショートカット追加（既存 `OptionList` のデフォルトキーのみ使用）
- ファイルアイコン / 言語別カラーリング
- branch 切替、commit、push 等の git 操作

### 3.3 フェーズ2（将来検討）

- 行ホバー時にフルパスを Tooltip / Footer に表示
- ステータスごとの色分け（CSS component class 化）
- staging 状態（X 列 / Y 列）の 2 文字表示
- ahead / behind カウントの併記
- `git stash list` 件数の表示

---

## 4. 非機能要件

| ID | 種別 | 要件 |
|----|------|------|
| NFR-01 | パフォーマンス | 一覧再描画は既存 `Ctrl+G` / `Saved` 経路に乗せ、追加 git コマンドは `rev-parse --git-dir` / `--git-common-dir` の 2 回のみ |
| NFR-02 | セキュリティ | 全 git 起動は既存 `_run_git()` 経由（`shell=False`、argv 渡し）。worktree 判定でも同じヘルパを使う |
| NFR-03 | テスト容易性 | services 層は純粋関数 + DI 維持。Widget は `FakeGitInfo` で差し替え可能 |
| NFR-04 | 保守性 | 行長 88 文字、Ruff format / ruff check 通過、`tui_app.py` 250 行制限維持 |
| NFR-05 | 型安全性 | 全関数・メソッドに戻り値含む型ヒント。`Literal` で worktree 種別を表現 |
| NFR-06 | 後方互換 | `GitInfoPanel.refresh_status()` の外部呼び出し API は維持し、既存の `Ctrl+G` / `Saved` ハンドラを変更しない |
| NFR-07 | 障害耐性 | `git` バイナリ不在 / linked worktree 不在環境で例外を投げず空状態にフォールバックする |

---

## 5. 技術仕様

### 5.1 アーキテクチャ概要

```
┌──────────────────────────────────────────────────────────────┐
│ TuiApp (commands/tui_app.py)                                 │
│   on_git_info_panel_file_chosen(event)                       │
│     ├─ self.current_path = event.path  → FileViewPane 更新   │
│     └─ _ExplorerTree.reveal_path(event.path)                 │
└──────────────────────────────────────────────────────────────┘
              │ Message: GitInfoPanel.FileChosen(path)
              ▼
┌──────────────────────────────────────────────────────────────┐
│ GitInfoPanel (commands/widgets/git_info_panel.py)            │
│   Vertical(                                                  │
│     Static     #git-header   ← "🌿 main"                     │
│     OptionList #git-list     ← "M  src/.../foo.py"           │
│   )                                                          │
│   refresh_status() で両方を再構築                            │
│   on_option_list_option_selected → FileChosen を post        │
└──────────────────────────────────────────────────────────────┘
              │ services 呼び出し
              ▼
┌──────────────────────────────────────────────────────────────┐
│ services/git_info.py（純粋関数追加）                          │
│   get_worktree_kind(cwd) -> Literal["main","linked"] | None  │
│   list_changed_files(cwd, root) -> list[ChangedFile]         │
│   STATUS_DISPLAY_SYMBOL: dict[StatusCode, str]               │
└──────────────────────────────────────────────────────────────┘
```

#### 主な変更点

1. `services/git_info.py` に **純粋関数 2 個** と **表示記号テーブル** を追加。
2. `GitInfoPanel` を **`Static` 単体から `Vertical(Static, OptionList)`** にリファクタ。
3. `GitInfoPanel.FileChosen(path: Path)` という **Textual `Message`** を新設。
4. `_ExplorerTree.reveal_path(path: Path)` を追加（ルート → 子方向への段階展開）。
5. `TuiApp.on_git_info_panel_file_chosen` ハンドラを追加。

### 5.2 データモデル

#### 5.2.1 `ChangedFile`（新規 dataclass）

`services/git_info.py` に追加する。

```python
@dataclass(frozen=True)
class ChangedFile:
    abs_path: Path        # cwd 起点で resolve 済みの絶対パス
    rel_path: str         # root からの POSIX 形式相対パス（表示用）
    code: StatusCode      # 既存 StatusCode を再利用
    symbol: str           # 表示記号（M / A / D / R / ?? / UU）
```

#### 5.2.2 `STATUS_DISPLAY_SYMBOL` テーブル（新規定数）

```python
STATUS_DISPLAY_SYMBOL: dict[StatusCode, str] = {
    "modified":  "M ",
    "staged":    "A ",   # add も modify-staged も A 表示で統一（FR-03）
    "deleted":   "D ",
    "renamed":   "R ",
    "untracked": "??",
    "conflict":  "UU",
}
```

- いずれも 2 文字幅。表示時はその後ろに半角スペース 1 個 + 相対パスを連結する。
- `staged` は porcelain の `M` (X 列) と `A` (X 列) の両方を含むため、表示は `A` に丸める（議論決着の通り）。

#### 5.2.3 worktree 種別

```python
WorktreeKind = Literal["main", "linked"]

WORKTREE_ICON_MAIN = "🌿"
WORKTREE_ICON_LINKED = "🌴"
```

### 5.3 API 設計

#### 5.3.1 新規: `get_worktree_kind`

```python
def get_worktree_kind(cwd: Path) -> Literal["main", "linked"] | None:
    """worktree 種別を返す純粋関数。

    実装:
      1. _run_git(cwd, ["rev-parse", "--git-dir"])
      2. _run_git(cwd, ["rev-parse", "--git-common-dir"])
      3. 両者を `(cwd / out).resolve()` で絶対化して比較
      4. 一致 → "main" / 不一致 → "linked"

    エラーハンドリング:
      - 非 git ディレクトリ（returncode != 0） → None
      - FileNotFoundError（git 未インストール） → None
    """
```

#### 5.3.2 新規: `list_changed_files`

```python
def list_changed_files(cwd: Path, root: Path) -> list[ChangedFile]:
    """更新ファイル一覧を表示用に整形する純粋関数。

    実装:
      1. get_status_map(cwd) を呼ぶ
      2. 各 (abs_path, code) について root からの相対パスを計算
         - root 配下でないものはスキップ
      3. STATUS_DISPLAY_SYMBOL[code] を symbol に詰める
      4. rel_path のソート順（POSIX 文字列の自然順）で list 化

    エラーハンドリング:
      - get_status_map が空辞書を返すケース → 空 list
    """
```

#### 5.3.3 新規 Message: `GitInfoPanel.FileChosen`

```python
class GitInfoPanel(Vertical):  # Static から Vertical へ変更
    class FileChosen(Message):
        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path
```

#### 5.3.4 新規メソッド: `_ExplorerTree.reveal_path`

```python
def reveal_path(self, path: Path) -> None:
    """指定パスまで Tree を段階展開し、最終ノードを select_node する。

    実装方針:
      1. path.resolve() を得る
      2. path.parents を root 側から順に列挙（ルート除く）し、
         該当ノードを探して expand() する
      3. 各 expand 後、Textual のレイアウト更新を待たず即座に次の階層を辿る
         （ノードが未ロードならリロードを試みるが、失敗時は best-effort）
      4. 最終ノード（path 自身）を select_node する
      5. 任意ステップでノードが見つからない場合は静かに return（フォールバック）

    制約:
      - Textual の公開 API（expand / select_node）のみを使用
      - 内部 _paths_to_nodes 等の private state には触らない
    """
```

#### 5.3.5 新規ハンドラ: `TuiApp.on_git_info_panel_file_chosen`

```python
def on_git_info_panel_file_chosen(
    self, event: GitInfoPanel.FileChosen
) -> None:
    self.current_path = event.path
    if (tree := self._try_query(_ExplorerTree)) is not None:
        tree.reveal_path(event.path)
```

### 5.4 UI / UX

#### 5.4.1 通常時レイアウト

```
┌── #git (Vertical) ───────────────────────────────┐
│ 🌿 main                                          │  #git-header (Static)
│ ──────────────────────────────────────────────── │
│ M  src/aidd_fv/commands/widgets/git_info_pan…    │  #git-list (OptionList)
│ A  tests/test_git_info_panel.py                  │
│ ?? notes/scratch.md                              │
│ D  obsolete/old_module.py                        │
│ ...                                              │
└──────────────────────────────────────────────────┘
```

- ヘッダは `bold` を維持し、アイコンは branch 名の前に半角スペース 1 個挟む。
- 一覧の各行は `f"{symbol}  {rel_path}"`（記号 2 文字 + 半角スペース 2 個 + 相対パス）。
- 長すぎる場合は `OptionList` 既定の挙動で末尾を `…` 省略（横スクロールはしない）。

#### 5.4.2 非 git / git 未インストール

```
┌── #git ──────────────┐
│ (not a git repo)     │
└──────────────────────┘
```

- ヘッダ Static のみ `dim` で表示。OptionList は空 or `display=False`。

#### 5.4.3 操作

| 操作 | 結果 |
|------|------|
| 一覧行を矢印キーで選択 | `OptionList` 既定のハイライト変更 |
| 一覧行で Enter / クリック | `FileChosen` Message 発火 → 中央ペイン表示 + Tree 展開 |
| `Ctrl+G` | ヘッダ + 一覧 + Tree git status 全更新 |
| ファイル保存 | `FileViewPane.Saved` 経由で同様に全更新 |

#### 5.4.4 CSS（`tui_app.tcss`）

```css
#git {
    height: 1fr;
    border: solid $primary;
}

#git-header {
    height: 2;        /* アイコン + branch 1 行 + 区切り */
    padding: 0 1;
}

#git-list {
    height: 1fr;
}
```

---

## 6. 実装計画

### 6.1 フェーズ別タスク

#### フェーズ1: services 層の純粋関数追加
- T1-1. `ChangedFile` dataclass を `services/git_info.py` に追加
- T1-2. `STATUS_DISPLAY_SYMBOL`、`WORKTREE_ICON_MAIN`、`WORKTREE_ICON_LINKED` 定数を追加
- T1-3. `get_worktree_kind(cwd)` を実装（`--git-dir` / `--git-common-dir` 比較、`FileNotFoundError` → None）
- T1-4. `list_changed_files(cwd, root)` を実装（`get_status_map` 利用、root 外スキップ、ソート）
- T1-5. 単体テスト追加（`tests/test_git_info_extra.py`）
  - subprocess を monkeypatch して main / linked / 非 git を網羅
  - 表示記号変換と相対パス整形を網羅

#### フェーズ2: GitInfoPanel リファクタ
- T2-1. `GitInfoPanel` を `Static` から `Vertical` に変更
- T2-2. `compose()` で `Static(id="git-header")` と `OptionList(id="git-list")` を yield
- T2-3. `refresh_status()` を「ヘッダ更新 + 一覧再構築」に拡張
- T2-4. `Message` クラス `FileChosen(path: Path)` を追加
- T2-5. `on_option_list_option_selected` ハンドラで `FileChosen` を post
- T2-6. Widget テスト追加（`tests/test_git_info_panel.py` を拡張）
  - `Pilot` で OptionList の選択 → Message 発火を検証
  - 非 git 時に `(not a git repo)` のみ表示されることを検証

#### フェーズ3: Tree 展開 + App 統合
- T3-1. `_ExplorerTree.reveal_path(path)` を実装（ルート → 子へ段階 `expand()`、最終 `select_node`）
- T3-2. `TuiApp.on_git_info_panel_file_chosen` ハンドラを追加
- T3-3. 統合テスト追加（`tests/test_tui_app_git_panel.py` 新規）
  - `tmp_path` に実 git リポジトリを作成
  - `Pilot` で OptionList クリック → FileViewPane 表示 + Tree 展開を確認
- T3-4. `tui_app.py` の行数が 250 行以内に収まることを確認

#### フェーズ4: CSS とドキュメント
- T4-1. `tui_app.tcss` に `#git-header` / `#git-list` のスタイルを追加
- T4-2. `HelpScreen` の該当タブにクリック連動の説明を追記（必要なら）
- T4-3. README が GitInfoPanel に言及している場合は更新

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 想定工数 |
|----------------|----------|----------|
| M1: services 層完成 | フェーズ1 のテスト全 pass | 0.5 日 |
| M2: Widget 単体動作 | フェーズ2 の Pilot テスト pass | 1.0 日 |
| M3: クリック連動成立 | フェーズ3 の統合テスト pass | 1.0 日 |
| M4: スタイル + ドキュメント完了 | フェーズ4 完了、Ruff / pytest 全通過 | 0.5 日 |
| **合計** | | **約 3 日** |

---

## 7. テスト戦略

### 7.1 サービス層（純粋関数テスト）

- 配置先: `tests/test_git_info_extra.py`
- 方針:
  - `subprocess.run` を `monkeypatch` で差し替え、`--git-dir` / `--git-common-dir` の戻り値を制御
  - `tmp_path` 上にダミーディレクトリを置き、`Path.resolve()` の比較を実体で確認
  - `FileNotFoundError` を起こすケースは monkeypatch で `_run_git` を直接 raise させる
- 主要ケース:
  - `get_worktree_kind`: main / linked / 非 git / git 未インストール
  - `list_changed_files`: 空 / 1 件 / 全 6 種混在 / root 外パス除外 / ソート順

### 7.2 Widget 層（Textual `Pilot`）

- 配置先: `tests/test_git_info_panel.py`（既存ファイルに追加）
- 方針:
  - `FakeGitInfo` を DI して deterministic な status を流し込む
  - `OptionList` の選択イベントを `pilot.click` または `pilot.press("enter")` でトリガ
  - `app.message_log` または専用キャプチャで `FileChosen` の発火を検証
- 主要ケース:
  - main worktree → ヘッダに `🌿 <branch>` が表示される
  - linked worktree → ヘッダに `🌴 <branch>` が表示される
  - 非 git → `(not a git repo)` のみ
  - 行クリック → `FileChosen(path=絶対パス)` が post される

### 7.3 統合テスト（実 git リポジトリ）

- 配置先: `tests/test_tui_app_git_panel.py`（新規）
- 方針:
  - `tmp_path` に `git init` した実リポジトリを構築（`subprocess.run` 直接実行）
  - 数ファイル commit → 1 ファイル modify → 1 ファイル untracked 追加
  - `TuiApp` を `Pilot` で起動し、OptionList の行を選択
  - 検証:
    1. `app.current_path` が選択ファイルに更新される
    2. `_ExplorerTree.cursor_node` が同パスを指す
    3. `FileViewPane` がそのファイル内容を表示する
- linked worktree ケース:
  - `git worktree add` で linked worktree を作成し、その cwd で TuiApp 起動
  - ヘッダが `🌴` に切り替わることを確認

### 7.4 Lint / フォーマット

- `uv run ruff check .` および `uv run ruff format --check .` が CI 通過すること
- 新規ファイル / 変更ファイルすべてで型ヒント完備

---

## 8. リスクと対策

| ID | リスク | 影響度 | 発生確率 | 対策 |
|----|--------|--------|----------|------|
| R-01 | linked worktree 不在環境（`git worktree add` 失敗 / 権限なし）で `FileNotFoundError` が発生する | 中 | 中 | `get_worktree_kind` 内部で `try/except FileNotFoundError → None`。`_run_git` の returncode != 0 も None にフォールバック |
| R-02 | Textual の DirectoryTree / Tree の内部実装に依存しすぎてバージョン更新で壊れる | 高 | 中 | `expand()` / `select_node` の公開 API のみ使用。private な `_paths_to_nodes` 等は参照しない。失敗時は best-effort（ハイライトのみ）でフォールバック |
| R-03 | 絵文字（🌿 / 🌴）が一部ターミナルで 2 セル幅扱いされ、レイアウトが崩れる | 低 | 中 | branch 名の前に半角スペース 1 個を必ず挟む。崩れは許容範囲とする。Phase 2 で代替記号への切替オプションを検討 |
| R-04 | パスが極端に長い場合（200 文字超）に OptionList の省略表示で識別性が落ちる | 中 | 低 | MVP では末尾 `…` 省略で対応。Phase 2 で hover tooltip に full path を表示する案を検討 |
| R-05 | `reveal_path` の段階展開中に DirectoryTree のリロードが非同期で完了し、目的ノードが見つからない | 中 | 中 | best-effort 実装とし、見つからない階層で静かに return。テストで失敗ケースもカバー |
| R-06 | 大量ファイル更新（数千件）時に OptionList 構築コストが UI ブロックを引き起こす | 低 | 低 | `list_changed_files` で件数上限ガードは設けず、観測されたら Phase 2 で virtualization / 上限化を検討 |
| R-07 | `FileChosen` Message 名が将来の Textual 標準と衝突する | 低 | 低 | `GitInfoPanel.FileChosen` のクラス内ネスト命名で衝突回避済み |

---

## 9. 依存関係と前提条件

### 9.1 依存ライブラリ
- `textual >= 0.x`（既存。`OptionList`、`Vertical`、`Message`、`Tree.select_node` が必要）
- `rich`（既存）
- 追加依存なし

### 9.2 前提条件
- `git` バイナリが PATH に存在する環境を主要ターゲットとする（不在時は空状態フォールバック）
- 既存の `services/git_info.py` が `get_status_map` / `is_git_repo` / `_run_git` を提供している
- 既存の `_ExplorerTree` が `commands/widgets/explorer_tree.py` に切り出されている
- `tui_app.py` の 250 行制限を維持する split-tui-app の方針

### 9.3 影響を受けるファイル
- 変更: `src/aidd_fv/services/git_info.py`
- 変更: `src/aidd_fv/commands/widgets/git_info_panel.py`
- 変更: `src/aidd_fv/commands/widgets/explorer_tree.py`
- 変更: `src/aidd_fv/commands/tui_app.py`
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- 追加: `tests/test_git_info_extra.py`
- 追加: `tests/test_tui_app_git_panel.py`
- 変更: `tests/test_git_info_panel.py`

---

## 10. 成功の指標

### 10.1 機能指標
- 一覧行クリック → FileViewPane 表示 + Tree 自動展開が 3 ケース（main / linked / 非 git）で動作
- worktree アイコンが正しいリポジトリで正しく表示
- `Ctrl+G` 1 回でヘッダ・一覧・Tree color が同期更新

### 10.2 品質指標
- 新規追加テストすべて pass
- 既存テスト regression 0 件
- `uv run ruff check .` / `uv run ruff format --check .` 0 警告
- `tui_app.py` 行数 ≤ 250

### 10.3 UX 指標（手動確認）
- 50 件の更新ファイルでスクロールが滑らか
- 200 文字パスでもレイアウト崩れなし
- linked worktree で起動した瞬間に種別が見分けられる

---

## 11. リリース計画

### 11.1 リリース戦略
- main ブランチに段階マージ（フェーズ単位の small PR を推奨）
- 機能フラグは設けず、リリースと同時に全ユーザに有効化

### 11.2 リリースステップ
1. フェーズ1 マージ → services 層のみ変更、UI 影響なし
2. フェーズ2 マージ → Widget 内部リファクタ。挙動互換を維持
3. フェーズ3 マージ → クリック連動が有効化（ユーザ可視）
4. フェーズ4 マージ → CSS 仕上げとドキュメント反映

### 11.3 ロールバック計画
- 各フェーズが独立 PR のため、問題発生時は当該 PR を revert することで前フェーズの状態に戻せる
- 設定ファイル（`config.yaml`）への破壊的変更なし

---

## 12. 関連ドキュメント

- セッション インデックス: `.dcs/20260427050018_git_panel_enhance/index.md`
- 会話履歴: `.dcs/20260427050018_git_panel_enhance/conversation.md`
- 整理されたコンテキスト: `.dcs/20260427050018_git_panel_enhance/context.md`
- 技術調査結果: `.dcs/20260427050018_git_panel_enhance/research.md`
- 関連既存コード:
  - `src/aidd_fv/services/git_info.py`
  - `src/aidd_fv/commands/widgets/git_info_panel.py`
  - `src/aidd_fv/commands/widgets/explorer_tree.py`
  - `src/aidd_fv/commands/tui_app.py`
  - `src/aidd_fv/commands/tui_layout.py`
  - `src/aidd_fv/commands/tui_app.tcss`
- プロジェクト規約: `CLAUDE.md`
- 開発コンテキスト: `docs/dev/context.md`

---

## 13. 承認 + 変更履歴

### 13.1 承認

| 役割 | 氏名 | 承認日 | 備考 |
|------|------|--------|------|
| プロダクトオーナー | （未承認） | | |
| 技術リード | （未承認） | | |
| 実装担当 | （未承認） | | |

### 13.2 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|-----------|---------|--------|
| 2026-04-27 | 0.1 | 初版作成（ラバーダックセッション結果より） | Claude Code |
