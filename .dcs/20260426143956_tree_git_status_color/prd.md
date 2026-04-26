# PRD: DirectoryTree への git ステータス色付け

**作成日**: 2026-04-26
**最終更新**: 2026-04-26
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
`agent-tsumiki tui` で起動する Textual ベースの TUI ファイルエクスプローラーの左ペイン DirectoryTree について、各ファイル／ディレクトリのラベル色を git の作業状態 (untracked / modified / staged / deleted / renamed / conflict) に応じて変化させる。配下に変更を含むディレクトリは集約色 (modified と同色) で一律ハイライトする。色は `tui_app.tcss` の component class として宣言し、ハードコードしない。

### 背景と目的
現在の `_ExplorerTree` (`src/agent_tsumiki/commands/tui_app.py`) は Textual の標準色のままラベルを描画しており、ユーザーは `git status` の結果を `GitInfoPanel` のテキストでしか把握できない。tree 上で視覚的に変更箇所を区別できないため、変更ファイルへの遷移にユーザーの注意が余分に必要となる。本機能は VS Code / GitHub 風の色分けを tree に持ち込み、変更箇所への到達速度を向上させる。

### 期待される成果
- 変更ファイル／ディレクトリの発見時間の体感的短縮 (PR レビュー / 編集ループの高速化)
- `GitInfoPanel` の status 情報と tree 表現の整合性向上
- 既存の Ctrl+G / 保存後リフレッシュ経路に乗るシンプルな同期モデル
- `services/git_info.py` に再利用可能な `get_status_map` を追加し、将来機能 (diff tab、ai context 拡張) の基盤とする

---

## 2. ユーザーストーリー

### US-01 変更箇所の即時識別
**As a** agent-tsumiki TUI ユーザー (開発者)
**I want to** DirectoryTree 上で git の変更状態 (untracked / modified / staged / deleted / renamed / conflict) を色で識別する
**So that** 変更したファイルへ素早く移動でき、編集ループを途切れさせない

### US-02 ディレクトリ単位の概観
**As a** TUI ユーザー
**I want to** 配下に変更を含むディレクトリだけが色付きで強調される
**So that** 折り畳まれている階層でも変更がどこにあるか俯瞰できる

### US-03 操作直後の同期
**As a** TUI ユーザー
**I want to** Ctrl+G を押した時、または FileViewPane で保存した直後に tree の色が最新の git 状態を反映する
**So that** 別ウィンドウや手動 `git add` の結果が tree に追従し、信頼できる UI として使える

---

## 3. 機能要件

### 3.1 MVP

#### FR-01 ファイルへの git ステータス色付け
- 説明: tree の各ファイルラベルに、git ステータスに基づく色を適用する
- 対象ステータス: untracked / modified / staged / deleted / renamed / conflict
- 実現方法: `_ExplorerTree.render_label` を override し、ノードの `DirEntry.path` をキーに `_status_map` を引いて Rich `Text` にスタイルを適用する。スタイルは component class 経由で tcss から取得する。

#### FR-02 ディレクトリへの集約色付け
- 説明: 配下に FR-01 のいずれかの状態を持つファイルが存在するディレクトリは、modified と同色の集約色 (bold なし) でハイライトする
- 実現方法: `services/git_info.py::compute_dirty_dirs(status_map)` で全変更ファイルの祖先ディレクトリ集合を構築し、`_ExplorerTree._dirty_dirs: set[Path]` として保持。`render_label` でディレクトリノードがその集合に含まれるかで色付け判定。

#### FR-03 既存リフレッシュ経路への乗り入れ
- 説明: Ctrl+G (`action_refresh_git`) および FileViewPane.Saved 受信 (`on_file_view_pane_saved`) のときに、`GitInfoPanel.refresh_status` と並行して `_ExplorerTree.refresh_git_status()` を呼ぶ
- 実現方法: `_ExplorerTree.refresh_git_status()` 公開メソッドが (1) `get_status_map` を再実行 (2) `_status_map` / `_dirty_dirs` を差し替え (3) `self.refresh()` で再描画

#### FR-04 カラーテーマ (tcss component class)
- 説明: 色は `src/agent_tsumiki/commands/tui_app.tcss` に component class として定義し、ハードコードしない
- デフォルト提案 (Catppuccin Mocha 系。PR レビューで調整可能):
  - untracked: `#A6E3A1` (緑)
  - modified: `#F9E2AF` (黄)
  - staged: `#89B4FA` (青)
  - deleted: `#F38BA8` (赤)
  - renamed: `#CBA6F7` (紫)
  - conflict: `#EBA0AC` (赤強調 / `text-style: bold`)
  - directory (配下に変更あり集約): `#F9E2AF` (modified と同色、`bold` なし)
- component class 名 (案):
  - `directory-tree--git-untracked`
  - `directory-tree--git-modified`
  - `directory-tree--git-staged`
  - `directory-tree--git-deleted`
  - `directory-tree--git-renamed`
  - `directory-tree--git-conflict`
  - `directory-tree--git-dir-dirty`

#### FR-05 ステータス優先順位
- 説明: 1 ファイルが index と work tree の両方で変化している場合 (例: `MM`, `AM`) の優先順位を一意に決める
- ルール (高 → 低): `conflict > deleted > renamed > untracked > staged > modified`
- 例: `MM` は modified、`AM` は untracked 由来の追加が staged なので `untracked` ではなく `staged` を選ぶ。具体マッピングは 5.2 で定義。

### 3.2 フェーズ2以降 (本 MVP 範囲外)

- **F2-01 ignored ファイルの淡色表示**: `git status --porcelain --ignored` を併用し、`.gitignore` 対象を dim 色で描画
- **F2-02 submodule 内ファイルの色付け**: submodule 配下を再帰的に解析
- **F2-03 ステータス凡例パネル**: footer / sidebar に色の凡例ヘルプを表示
- **F2-04 Windows 公式サポート**: パス区切り正規化と CRLF 対応の検証
- **F2-05 ファイル数閾値超過時の表示制限**: 1 万ファイルを超える場合の段階的レンダリング

---

## 4. 非機能要件

### NFR-01 パフォーマンス
- `get_status_map` 1 回の呼び出しで `git status --porcelain=v1 -z` を 1 度だけ実行する
- 1 万ファイル規模 (porcelain 出力 ~1MB 程度) で `refresh_git_status()` の処理 (parse + dirty_dirs 構築 + `self.refresh()`) を **1 秒以内**に完了させる
- `render_label` あたりの追加処理は dict / set のルックアップ 1〜2 回のみで O(1) に抑える

### NFR-02 保守性
- ステータスコードのパースは `services/git_info.py` の純粋関数とし、単体テストで `XY <space> path` パターンを網羅できる構造にする
- 色は CSS 側 (tcss) に集約し、Python 側にはカラーコードを書かない
- `StatusCode` は `Literal["untracked", "modified", "staged", "deleted", "renamed", "conflict"]` として宣言し、UI 層の component class 名と 1:1 対応させる

### NFR-03 既存挙動の維持
- 色付け以外 (フィルタ / 選択 / 展開 / `filter_paths` の hidden 制御 / FileSelected → current_path) は完全に現行と同一動作
- `git` バイナリ不在、または非 git ディレクトリで起動した場合、tree は色付けなしで通常描画され例外でアプリが落ちない

### NFR-04 セキュリティ
- 既存 `_run_git` (`shell=False` の argv 渡し) を踏襲。新規関数でも `subprocess.run([...], shell=False)` を維持

### NFR-05 アクセシビリティ
- 色のみで情報を伝える方式は将来 F2-03 (凡例パネル) 等で補強する想定。MVP は `GitInfoPanel` のテキスト表示が補完的役割を果たす。

---

## 5. 技術仕様

### 5.1 アーキテクチャ

```
[Ctrl+G / FileViewPane.Saved]
    │
    ▼
TuiApp.action_refresh_git / on_file_view_pane_saved
    ├─▶ GitInfoPanel.refresh_status            (既存)
    └─▶ _ExplorerTree.refresh_git_status()     (新規 FR-03)
            │
            ▼
        services.git_info.get_status_map(cwd)  (新規 FR-01)
            │   → dict[Path, StatusCode]
            ▼
        services.git_info.compute_dirty_dirs(map)  (新規 FR-02)
            │   → set[Path]
            ▼
        _ExplorerTree._status_map / _dirty_dirs を更新
            │
            ▼
        self.refresh()  → render_label(node) 再呼出
            │
            ▼
        Rich Text に component class スタイル適用
```

レイヤー分離:
- **Domain (services/git_info.py)**: subprocess 呼び出し / parse / dict・set 構築 (UI 非依存)
- **UI (commands/tui_app.py::_ExplorerTree)**: status_map 保持、render_label override
- **Style (commands/tui_app.tcss)**: 色定義のみ

### 5.2 データモデル

#### StatusCode (Literal 型)

```python
StatusCode = Literal[
    "untracked", "modified", "staged",
    "deleted", "renamed", "conflict",
]
```

#### porcelain XY → StatusCode マッピング (FR-05 優先順位適用後)

| porcelain XY     | StatusCode  | 備考                              |
|------------------|-------------|-----------------------------------|
| `??`             | untracked   | 追跡外の新規ファイル              |
| `UU`/`AA`/`DD`/`AU`/`UA`/`DU`/`UD` | conflict | merge conflict (最優先) |
| ` D` / `D `      | deleted     |                                   |
| `R ` / `RM` / `RD` | renamed   | rename + 後続変更                 |
| `A ` / `AM`      | staged      | 追加 (staged 扱い)                |
| `M ` / `MM`      | staged      | index に変更あり (work tree 変更も同居なら staged 優先) |
| ` M`             | modified    | work tree のみ変更                |
| その他           | (無視)      | `!!` (ignored) は MVP 対象外      |

> 注: 上表は単純化した一覧であり、実装は X (index) と Y (work tree) を独立に判定し、FR-05 の優先順位で 1 つに丸める。詳細は services/git_info.py の docstring と単体テストで網羅する。

#### 内部データ構造 (`_ExplorerTree`)

```python
self._status_map: dict[Path, StatusCode] = {}    # 絶対パス → status
self._dirty_dirs: set[Path] = set()              # 配下に変更あり (絶対パス)
```

> パスはすべて `Path.resolve()` を経た絶対パスに揃える。`get_status_map` 内で porcelain の相対パスを `(cwd / rel).resolve()` に正規化する。

### 5.3 API

#### services/git_info.py に追加

```python
StatusCode = Literal[
    "untracked", "modified", "staged",
    "deleted", "renamed", "conflict",
]

def get_status_map(cwd: Path) -> dict[Path, StatusCode]:
    """git status --porcelain=v1 -z を解析し、絶対パス → StatusCode 辞書を返す。

    - 非 git ディレクトリの場合は NotAGitRepoError ではなく **空辞書** を返す
      (TUI は git 不在でも起動するため、UI 層で try/except する手間を避ける)。
    - rename 形式 `R  orig\0new` は `new` を絶対パスに正規化したエントリのみ
      に格納する (orig 側は MVP では追跡しない)。
    """

def compute_dirty_dirs(
    status_map: dict[Path, StatusCode],
    *,
    root: Path,
) -> set[Path]:
    """status_map の各パスについて、root を上限とする全祖先ディレクトリ集合を返す。

    root 自身は集合に含めない (DirectoryTree のルートを集約色にしないため)。
    """
```

> シグネチャ確認のため `is_git_repo` チェックは `get_status_map` 内に内蔵。`GitInfoService` Protocol に追加する必要は MVP では無い (Tree が直接モジュール関数を呼ぶ)。Protocol 拡張はフェーズ2で判断。

#### `_ExplorerTree` に追加

```python
COMPONENT_CLASSES: ClassVar[set[str]] = DirectoryTree.COMPONENT_CLASSES | {
    "directory-tree--git-untracked",
    "directory-tree--git-modified",
    "directory-tree--git-staged",
    "directory-tree--git-deleted",
    "directory-tree--git-renamed",
    "directory-tree--git-conflict",
    "directory-tree--git-dir-dirty",
}

def refresh_git_status(self) -> None: ...
def render_label(
    self,
    node: TreeNode[DirEntry],
    base_style: Style,
    style: Style,
) -> Text: ...
```

#### `TuiApp` の変更

- `action_refresh_git()` に `_ExplorerTree.refresh_git_status()` の呼び出しを 1 行追加
- `on_file_view_pane_saved()` に同上 1 行追加
- `on_mount()` で初回 `_ExplorerTree.refresh_git_status()` を呼び、起動時から色が反映されるようにする

### 5.4 UI/UX

#### 視覚仕様

| 状態        | デフォルト色 | スタイル | 適用対象                    |
|-------------|-------------|----------|-----------------------------|
| untracked   | `#A6E3A1`   | -        | ファイル                    |
| modified    | `#F9E2AF`   | -        | ファイル                    |
| staged      | `#89B4FA`   | -        | ファイル                    |
| deleted     | `#F38BA8`   | -        | ファイル                    |
| renamed     | `#CBA6F7`   | -        | ファイル                    |
| conflict    | `#EBA0AC`   | bold     | ファイル                    |
| dir-dirty   | `#F9E2AF`   | -        | ディレクトリ (集約)         |

#### tcss 例 (実装イメージ、PR レビューで調整可)

```tcss
_ExplorerTree > .directory-tree--git-untracked { color: #A6E3A1; }
_ExplorerTree > .directory-tree--git-modified  { color: #F9E2AF; }
_ExplorerTree > .directory-tree--git-staged    { color: #89B4FA; }
_ExplorerTree > .directory-tree--git-deleted   { color: #F38BA8; }
_ExplorerTree > .directory-tree--git-renamed   { color: #CBA6F7; }
_ExplorerTree > .directory-tree--git-conflict  { color: #EBA0AC; text-style: bold; }
_ExplorerTree > .directory-tree--git-dir-dirty { color: #F9E2AF; }
```

#### ユーザー操作
- 既存ショートカットのみ。**新規キーバインドは追加しない**。
- Ctrl+G で `GitInfoPanel` と tree の双方が同期更新される。

#### エラー時の挙動
- `git` バイナリ不在 (`FileNotFoundError`): 色付け無効化、`_status_map` は空のまま、tree は通常描画。エラーは `_notify_error` で AIChatPanel に流す (任意)。
- `GitCommandError`: 同上。stderr を `_notify_error` に流す。

---

## 6. 実装計画

### 6.1 タスク分解

| # | タスク | 主担当ファイル | テスト |
|---|--------|---------------|--------|
| T1 | `services/git_info.py` に `StatusCode` Literal と `get_status_map(cwd) -> dict[Path, StatusCode]` を追加 | `src/agent_tsumiki/services/git_info.py` | `tests/services/test_git_info_status_map.py` |
| T2 | `services/git_info.py` に `compute_dirty_dirs(status_map, *, root) -> set[Path]` を追加 | 同上 | `tests/services/test_git_info_dirty_dirs.py` |
| T3 | `_ExplorerTree` に `_status_map` / `_dirty_dirs` 保持と `refresh_git_status()` 公開メソッド追加 | `src/agent_tsumiki/commands/tui_app.py` | T7 で統合 |
| T4 | `_ExplorerTree.render_label` を override し、ファイル/ディレクトリ別に Rich Text にスタイル適用 (component class) | 同上 | T7 で統合 |
| T5 | `tui_app.tcss` に component class 用色定義を追加 | `src/agent_tsumiki/commands/tui_app.tcss` | 視覚確認 |
| T6 | `TuiApp.on_mount` / `action_refresh_git` / `on_file_view_pane_saved` で tree のリフレッシュも呼ぶ | `src/agent_tsumiki/commands/tui_app.py` | T7 で統合 |
| T7 | 統合テスト: pilot で tree の Rich style が期待通り適用されるか検証 | `tests/commands/test_tui_tree_git_color.py` | - |

#### タスク依存関係

```
T1 ─┬─▶ T3 ─▶ T4 ─▶ T6 ─▶ T7
T2 ─┘                ▲
                     │
                     T5
```

### 6.2 マイルストーン

| マイルストーン | 内容 | 想定工数 |
|---------------|------|---------|
| M1 services 層 | T1, T2 完了 + 単体テスト緑化 | 0.5 day |
| M2 UI 統合     | T3〜T6 完了 + 手動 TUI で目視確認 | 1.0 day |
| M3 統合テスト  | T7 完了 + CI 緑化 | 0.5 day |
| **合計**       |                                    | **2.0 days** |

---

## 7. テスト戦略

### 7.1 services 層 (pytest 単体テスト)

#### `tests/services/test_git_info_status_map.py`
- `??` → untracked
- ` M` → modified、`M ` → staged、`MM` → staged (FR-05 優先順位)
- `A ` / `AM` → staged
- ` D` / `D ` → deleted
- `R  orig\0new` → new 側のみ renamed として登録
- `UU` / `AA` / `DD` → conflict
- 非 git ディレクトリ: 空辞書を返す
- 空白を含むパス (`-z` 区切り) を正しくパースする
- マルチバイトファイル名を含む porcelain 出力を正しくパースする

#### `tests/services/test_git_info_dirty_dirs.py`
- 単一ファイル `a/b/c.txt` → `{a, a/b}` を返す (root = 親ディレクトリ)
- root 自体は集合に含めない
- 複数階層の重複が正しくユニーク化される
- 空 status_map → 空 set

### 7.2 UI 統合 (`textual.pilot`)

#### `tests/commands/test_tui_tree_git_color.py`
- 一時 git リポジトリを作成 (`git init` + ファイル追加 / 変更 / staged 化)
- `TuiApp` を pilot で起動
- `_ExplorerTree.render_label` の戻り値 `Text` の span を検査し、対応 component class スタイルが含まれることを assert
- 検証ケース:
  - untracked ファイル → `directory-tree--git-untracked` が含まれる
  - modified ファイル → `directory-tree--git-modified` が含まれる
  - staged ファイル → `directory-tree--git-staged` が含まれる
  - 親ディレクトリ → `directory-tree--git-dir-dirty` が含まれる
  - クリーンファイル → 上記いずれの class も含まれない
- `Ctrl+G` で `_status_map` が更新されることを pilot.press 後の状態で確認

### 7.3 既存テストへの影響
- `tests/commands/test_tui_app.py` の既存スモーク (compose / Ctrl+Q / Ctrl+G) は引き続き緑であることを CI で確認

### 7.4 手動確認チェックリスト (開発者用)
- [ ] dotfile (`.gitignore` 等) の color と show_hidden トグルが整合する
- [ ] 大規模リポ (`tests/fixtures/large_repo` 想定) で 1 秒以内に Ctrl+G が完了する
- [ ] git 不在環境でも tui が起動し、tree は標準色で描画される

---

## 8. リスクと対策

| # | リスク | 影響 | 対策 |
|---|--------|------|------|
| R1 | DirectoryTree の遅延ロードで未展開ノードに色が付かない | 中 | `render_label` は展開時に毎回呼ばれるため、`_status_map` を保持していれば自動適用される (追加処理不要)。テストで遅延展開後の color を pilot で確認。 |
| R2 | porcelain 出力サイズが極端に大きい (10 万ファイル超) | 中 | MVP では制限なし。ベンチマークで 1 万ファイル / 1 秒 を確認し、超過時は F2-05 (段階的レンダリング) で対応。`subprocess.run` の `text=True` を `bytes` に切り替える選択肢も将来検討。 |
| R3 | Windows パス区切り (`\` vs `/`) で `Path` 比較が失敗 | 低 | MVP は macOS/Linux のみサポート (既存 TUI と同じ前提)。`Path` 経由で正規化することで論理的には問題なし。Windows 公式サポートは F2-04 で実施。 |
| R4 | rename の旧パス追跡漏れによる UI 不整合 | 低 | MVP では new 側のみ renamed 表示。orig 側は porcelain に存在しないため tree に存在すれば普通に色なしで描画される。F2 で詳細化検討。 |
| R5 | conflict マーカー優先順位の誤判定 | 中 | FR-05 ルールを 5.2 表で明記し、単体テストで境界ケース (`MM`, `AM`, `RM`, `UU`) を網羅。 |
| R6 | `git status` 実行のオーバーヘッドが体感的に長い | 低 | `--porcelain=v1 -z` を 1 回のみ。Ctrl+G / 保存時のみ実行し、編集中は再実行しない。 |
| R7 | tcss 色定義の追加が既存 component class と衝突 | 低 | 名前空間を `directory-tree--git-*` に限定し、既存 `directory-tree--folder` 等とは独立 class とする。 |

---

## 9. 依存関係と前提条件

### 依存ライブラリ
- 追加なし。既存の Textual / Rich / Python 標準 `subprocess` のみで実現する。

### 既存コードへの依存
- `src/agent_tsumiki/services/git_info.py`: `_run_git`, `_ensure_git_repo`, `is_git_repo` を再利用
- `src/agent_tsumiki/commands/tui_app.py::_ExplorerTree`: 既存の `filter_paths` override を温存
- `src/agent_tsumiki/commands/tui_app.tcss`: 既存 CSS 構造に追記する形で拡張

### 前提条件
- ユーザー環境に `git` バイナリがインストールされていること (なくても tree は通常描画されるが、本機能の効果は得られない)
- カレントディレクトリが git 作業ツリー内であること (非 git の場合は色付け無効、エラー無し)
- Python 3.12+ / Typer / Textual の既存依存が `uv sync` で導入されていること

---

## 10. 成功の指標

### 定量指標
- **S1 機能網羅**: 7 種類の色 (untracked / modified / staged / deleted / renamed / conflict / dir-dirty) すべてで pilot 統合テストが緑
- **S2 パフォーマンス**: `tests/services/test_git_info_status_map.py::test_perf_10k_files` で `get_status_map + compute_dirty_dirs` が 1 秒以内に完了
- **S3 テストカバレッジ**: `services/git_info.py` の `get_status_map` / `compute_dirty_dirs` が行カバレッジ 90% 以上

### 定性指標
- **S4** Ctrl+G を押した直後に tree の色が変わることを目視で確認 (5/5 開発者)
- **S5** GitHub / VS Code を普段使うユーザーが追加学習なしで色の意味を理解できる (色の対応表が直感的)

### 受け入れ基準 (チェックリスト)

**ファイル単位の色付け**
- [ ] 新規ファイル `tmp/new.txt` を作成すると tree 上で `#A6E3A1` (untracked) で表示される
- [ ] modified ファイル `src/foo.py` を変更すると tree 上で `#F9E2AF` (modified) で表示される
- [ ] `git add src/foo.py` 後に Ctrl+G を押すと tree 上で `#89B4FA` (staged) に変わる
- [ ] `git rm src/bar.py` 後に Ctrl+G を押すと tree 上で `#F38BA8` (deleted) で表示される
- [ ] `git mv a.txt b.txt` 後に Ctrl+G を押すと b.txt が `#CBA6F7` (renamed) で表示される
- [ ] merge conflict 状態の `c.txt` は `#EBA0AC` + bold で表示される
- [ ] `MM` (staged + work tree 変更) のファイルは staged 色 (`#89B4FA`) で表示される (FR-05 優先順位)

**ディレクトリ単位の色付け**
- [ ] `src/foo.py` (modified) があると `src/` ディレクトリラベルが `#F9E2AF` (dir-dirty) で表示される
- [ ] 配下に変更を含まないディレクトリは標準色 (色付けなし) で表示される
- [ ] root ディレクトリは集約色を適用しない

**リフレッシュ経路**
- [ ] FileViewPane で Ctrl+S を押した後、tree の対象ファイル色が修正状態 (modified / staged) に追従する
- [ ] Ctrl+G で `GitInfoPanel` と tree が同時に更新される
- [ ] 起動時 (`on_mount`) に初回の status map が読み込まれ、初期表示で色が出る

**フォールバック**
- [ ] 非 git ディレクトリで起動しても tui が落ちず、tree が標準色で描画される
- [ ] `git` バイナリ未インストール環境で起動しても tui が落ちない (色付けは無効)

---

## 11. リリース計画

### Phase 1: 開発 (~ 2 day)
- M1 → M2 → M3 を順次実施
- 各タスク完了時に `uv run pytest` / `uv run ruff check .` / `uv run ruff format --check .` をパスさせる

### Phase 2: 内部レビュー
- カラーコードの最終決定 (Catppuccin Mocha 提案 → PR 上で議論)
- 大規模リポでの体感確認 (本リポジトリ + agent-tsumiki 自身でドッグフーディング)

### Phase 3: マージ
- main ブランチへの PR、CI 緑化を確認
- リリースノート (`README.md` の Features 節) に「DirectoryTree git status coloring」を追記

### Phase 4: フェーズ2移行判断
- ユーザーフィードバックを 1〜2 週間収集
- 3.2 のフェーズ2項目から優先順位を決定 (特に F2-01 ignored, F2-03 凡例)

### ロールバック戦略
- 機能フラグは設けない (色付けは破壊的変更ではないため)
- 問題発生時は対象 PR を revert することで完全に旧挙動に戻る

---

## 12. 関連ドキュメント

### セッション内ドキュメント
- [インデックス](./index.md)
- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)

### プロジェクト内関連
- `CLAUDE.md` - プロジェクト規約 (Python / Typer / Textual / ruff / 88 字行長 / typer.echo)
- `docs/dev/context.md` - 開発コンテキスト
- `docs/dev/plans/ai-tui-explorer/plan.md` - 親計画 (TUI Explorer)
- `docs/dev/plans/ai-tui-explorer/tasks/007-directory-tree-integration.md` - DirectoryTree 統合の既存タスク
- `docs/dev/plans/ai-tui-explorer/requirements.md` - TUI 全体要件

### 既存コード
- `src/agent_tsumiki/commands/tui_app.py` - `_ExplorerTree` / `TuiApp` 本体
- `src/agent_tsumiki/commands/tui_app.tcss` - CSS
- `src/agent_tsumiki/services/git_info.py` - git 情報取得サービス

### 外部参考
- Textual `DirectoryTree.render_label` API ドキュメント
- `git status --porcelain=v1 -z` 仕様 (`man git-status`)
- VS Code / GitHub の Source Control color 規約

---

## 13. 承認

| 役割              | 氏名       | ステータス | 日付       |
|-------------------|-----------|-----------|------------|
| 作成者            | Claude Code | Draft     | 2026-04-26 |
| プロダクトオーナー | (未割当)  | 未承認    | -          |
| テックリード      | (未割当)  | 未承認    | -          |

### 承認条件
- [ ] カラーコード (Catppuccin Mocha 提案) のレビュー完了
- [ ] FR-05 優先順位ルールの妥当性確認
- [ ] tcss component class 命名の合意
- [ ] フェーズ2項目 (ignored / submodule / 凡例) の優先順位確認

---

*本 PRD は `.dcs/20260426143956_tree_git_status_color/` 配下のラバーダックセッション成果物を基に作成されている。*
