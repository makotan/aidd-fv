# PRD: GitInfoPanel ヘッダ worktree プルダウン切替

**作成日**: 2026-04-27
**最終更新**: 2026-04-27
**ステータス**: Draft
**優先度**: 中

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
TUI 右上 `GitInfoPanel` のヘッダに表示されているブランチ名を `Select` プルダウンに置換し、現在の git worktree 一覧から選択して切り替えられるようにする。
切替時は TUI の作業ルートを当該 worktree のパスへ変更し、Tree / FileView / GitInfoPanel を新パスでリロードする。
未保存ファイルがある場合は確認ダイアログを表示する。

### 背景と目的
- 複数 worktree で開発する際、別ターミナルを開かずに TUI 内で worktree を行き来したい
- 既存 `GitInfoPanel` は単一 worktree 表示のみで、切替手段が無い

### 期待される成果
- worktree 横断の差分確認・編集が 1 セッションで完結
- ブランチ表示の視認性は維持しつつ機能拡張
- 既存の git 情報取得ロジック (`get_branch` / `get_worktree_kind`) は無変更で後方互換

---

## 2. ユーザーストーリー

```
As a 複数 worktree で開発するユーザー
I want to TUI のヘッダから現在の worktree を選び直したい
So that 別ターミナルを開かずに main / 機能ブランチ / hotfix を行き来して差分を確認できる
```

---

## 3. 機能要件

### 3.1 MVP 範囲

#### 必須機能

1. **FR-01: worktree 一覧プルダウンの表示**
   - **説明**: `GitInfoPanel` のヘッダ `Static("", id="git-header")` を `Select` ウィジェットに置換し、`(worktree_icon) (branch名)` 形式で全 worktree を選択肢表示。現在の worktree が初期選択値
   - **受け入れ基準**:
     - [ ] worktree が複数あれば全て選択肢に表示される
     - [ ] worktree が 1 つでも `Select` UI が表示される（項目1個）
     - [ ] 現在 worktree がプルダウンの初期値
     - [ ] 非 git ディレクトリでは `Select` 非表示・`(not a git repo)` のみ表示
     - [ ] detached HEAD は `(detached: <sha7>)` 形式で表示
   - **優先度**: 高
   - **見積もり**: 0.5d

2. **FR-02: list_worktrees サービス関数**
   - **説明**: `services/git_info.py` に `list_worktrees(cwd: Path) -> list[Worktree]` を追加。`git worktree list --porcelain` 出力をパースして dataclass を返す
   - **受け入れ基準**:
     - [ ] 戻り値の `Worktree` は `path / branch / is_detached / is_main` を持つ
     - [ ] main worktree は `is_main=True`、それ以外は False
     - [ ] detached HEAD は `is_detached=True`、`branch` は `DETACHED_MARKER` を返す
     - [ ] 非 git ディレクトリは空リストを返す（例外を投げない）
     - [ ] `git` バイナリ不在 (`FileNotFoundError`) は空リストを返す
     - [ ] `bare` worktree は除外する
     - [ ] 戻り値は `is_main` 降順 → `path` 昇順でソート
   - **優先度**: 高
   - **見積もり**: 0.5d

3. **FR-03: worktree 切替トリガー（Message 発火）**
   - **説明**: `GitInfoPanel` で `Select.Changed` を検知し、`WorktreeChanged(new_path: Path, old_path: Path)` Message を post
   - **受け入れ基準**:
     - [ ] 切替前の値と新値が異なる場合のみ Message 発火
     - [ ] `prevent(Select.Changed)` で値をロールバックしても二重発火しない
     - [ ] event は親 (`TuiApp`) で受信できる
   - **優先度**: 高
   - **見積もり**: 0.3d

4. **FR-04: TuiApp の worktree 切替適用**
   - **説明**: `TuiApp.on_git_info_panel_worktree_changed` が dirty 状態に応じて確認モーダル or 即時切替を行う
   - **受け入れ基準**:
     - [ ] `FileViewPane.dirty == False` のときは即時 `_apply_worktree_switch(new_path)` を実行
     - [ ] `dirty == True` のときは `WorktreeSwitchConfirmDialog` を `push_screen` で表示
     - [ ] 確認結果が「破棄して切替」: そのまま切替
     - [ ] 「保存して切替」: `FileViewPane.save()` 成功後に切替
     - [ ] 「キャンセル」: `Select.value` を `old_path` に戻す（再 Message 発火しない）
   - **優先度**: 高
   - **見積もり**: 0.5d

5. **FR-05: _apply_worktree_switch 実装**
   - **説明**: 新 `root_path` で TUI 全体をリロードする。各子ウィジェットの cwd を差し替え、Tree / FileView / GitInfoPanel をリロード
   - **受け入れ基準**:
     - [ ] `self.root_path = new_path`
     - [ ] `_ExplorerTree.set_root(new_path)` で Tree が新 root で再ロードされる
     - [ ] `FileViewPane.set_cwd(new_path)` + `clear()` で FileView が空表示
     - [ ] `GitInfoPanel.set_cwd(new_path)` + `refresh_status()` でヘッダとファイル一覧が更新
     - [ ] `current_path = None` に設定
     - [ ] Tree のフォーカスがルートに戻る
   - **優先度**: 高
   - **見積もり**: 0.5d

6. **FR-06: WorktreeSwitchConfirmDialog**
   - **説明**: dirty 時に表示する `ModalScreen`。「破棄 / キャンセル / 保存して切替」の 3 択
   - **受け入れ基準**:
     - [ ] モーダルにファイル名 + 「未保存の変更があります」を表示
     - [ ] 3 つのボタン or キーバインド (`d` / `Esc` / `s`) で選択可能
     - [ ] 選択結果がコールバックで `TuiApp` に返る
   - **優先度**: 高
   - **見積もり**: 0.5d

7. **FR-07: 各子ウィジェットの set_cwd API 追加**
   - **説明**: `_ExplorerTree.set_root(path)`, `FileViewPane.set_cwd(path)` + `clear()`, `GitInfoPanel.set_cwd(path)` を新設
   - **受け入れ基準**:
     - [ ] private 属性 (`_cwd`, `_root_resolved`) への外部直接アクセスを排除
     - [ ] 各メソッドは内部状態を更新し、必要に応じて `reload()` / `refresh_status()` を呼ぶ
   - **優先度**: 中
   - **見積もり**: 0.3d

#### 除外する機能（将来的に実装予定）
- worktree の追加・削除操作 — 理由: スコープ拡大、別 PRD で扱う
- bare repository サポート — 理由: aidd-fv の利用想定外
- worktree 一覧の自動更新（Watch） — 理由: 切替時 / `Ctrl+G` での明示更新で十分

### 3.2 フェーズ2以降の機能
- worktree 追加 (`git worktree add`) ダイアログ
- worktree 削除 (`git worktree remove`)
- 切替時の AI チャット履歴の保持/破棄選択

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: `list_worktrees` 呼び出し含む `refresh_status()` 全体で 100ms 以下（worktree 10 個まで想定）
- **リソース使用量**: subprocess 呼び出しは既存と同等（追加 1 コール / refresh）

### 4.2 セキュリティ
- **Subprocess**: shell=False / argv 渡し（既存 NFR-S1 継続）
- **パス**: worktree のパスは git からの出力をそのまま使う（ユーザ入力経路なし）

### 4.3 可用性・信頼性
- **エラーハンドリング**:
  - 非 git → `Select` 非表示、ヘッダ dim
  - `git` 不在 → 空リスト返却で `Select` は項目 0 → 1 (current のみ) で表示維持
  - 切替先パスが存在しなければ `notify_error` で警告し旧 worktree のまま

### 4.4 保守性・拡張性
- **コード品質**: ruff 準拠、型ヒント完備
- **テストカバレッジ**: 新規追加コードに対して 90% 以上
- **ドキュメント**: 既存 `git_info.py` のコメント方針 (🔵🟡 Intent コメント) に準拠

---

## 5. 技術仕様

### 5.1 アーキテクチャ

```
┌─────────────────────────────────────────────────────┐
│ TuiApp                                              │
│  - root_path (mutable)                              │
│  - _apply_worktree_switch(new_path)                 │
│  - on_git_info_panel_worktree_changed(event)        │
└──────────────┬──────────────┬───────────────────────┘
               │              │
        ┌──────▼─────┐   ┌────▼──────────┐  ┌─────────────┐
        │ ExplorerTr │   │ FileViewPane  │  │ GitInfoPanel│
        │ .set_root  │   │ .set_cwd      │  │ .set_cwd    │
        │ .reload    │   │ .clear        │  │ .refresh    │
        └────────────┘   └───────────────┘  └──────┬──────┘
                                                   │ Select
                                                   ▼
                                          WorktreeChanged Msg
```

### 5.2 データモデル

#### 新規 dataclass

```python
# services/git_info.py
@dataclass(frozen=True)
class Worktree:
    """🔵 PRD §5.2: list_worktrees 戻り値要素。

    - path:        worktree の絶対パス
    - branch:      branch名 / DETACHED_MARKER
    - is_detached: detached HEAD なら True
    - is_main:     main worktree なら True
    """
    path: Path
    branch: str
    is_detached: bool
    is_main: bool
```

### 5.3 API 設計

#### 新規関数

```python
# services/git_info.py
def list_worktrees(cwd: Path) -> list[Worktree]:
    """`git worktree list --porcelain` をパースして全 worktree を返す。

    - 非 git / git 不在 → 空リスト（例外無し）
    - bare worktree は除外
    - is_main 降順 → path 昇順でソート
    """
```

#### 新規 Message

```python
# widgets/git_info_panel.py
class WorktreeChanged(Message):
    """🔵 FR-03: Select で別 worktree が選ばれたことを TuiApp に伝える。"""
    def __init__(self, new_path: Path, old_path: Path) -> None:
        super().__init__()
        self.new_path = new_path
        self.old_path = old_path
```

#### 既存 Widget への追加メソッド

```python
# widgets/explorer_tree.py
def set_root(self, new_path: Path) -> None:
    """🔵 FR-07: tree の root を変更し reload する。"""

# widgets/file_view_pane.py
def set_cwd(self, new_path: Path) -> None: ...
def clear(self) -> None:
    """🔵 FR-05: 編集内容と current_path を破棄して空表示にする。"""

# widgets/git_info_panel.py
def set_cwd(self, new_path: Path) -> None: ...
```

### 5.4 UI/UX 設計

#### Select の見た目

```
┌──────────────────────────────────────┐
│ 🌿 main                       ▼     │   ← 通常時
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│ 🌿 main                       ▼     │
├──────────────────────────────────────┤   ← 展開時
│ 🌿 main                              │
│ 🌴 feature/login                     │
│ 🌴 hotfix/payment-bug                │
│ 🌴 (detached: 7004b9a)               │
└──────────────────────────────────────┘
```

#### 確認ダイアログ

```
┌──── 未保存の変更 ────┐
│                      │
│ src/foo.py に未保存の│
│ 変更があります       │
│                      │
│ [破棄] [キャンセル]  │
│      [保存して切替]  │
└──────────────────────┘
```

---

## 6. 実装計画

### 6.1 タスク分解

#### フェーズ1: サービス層（見積もり: 0.5d）
1. **TASK-001: `Worktree` dataclass + `list_worktrees` 実装**
   - 内容: `services/git_info.py` に dataclass / 関数を追加。`git worktree list --porcelain` パース。bare 除外、ソート
   - 見積もり: 0.3d
   - 依存: なし
2. **TASK-002: `list_worktrees` 単体テスト**
   - 内容: `tests/test_git_info_worktrees.py` を新設し、porcelain 出力を mock した複数ケース（main 単独 / 複数 / detached / bare 混在 / 非 git）を網羅
   - 見積もり: 0.2d
   - 依存: TASK-001

#### フェーズ2: GitInfoPanel への Select 統合（見積もり: 0.7d）
3. **TASK-003: ヘッダ Static → Select 置換**
   - 内容: `compose()` を `Static / Select` どちらか出し分けに変更。`refresh_status()` で `list_worktrees` を呼んで options を更新。`prompt` を現在 worktree に設定
   - 見積もり: 0.4d
   - 依存: TASK-001
4. **TASK-004: `WorktreeChanged` Message 発火 + テスト**
   - 内容: `on_select_changed` を実装し Message を post。pilot テストで Select 操作 → Message 発火を検証
   - 見積もり: 0.3d
   - 依存: TASK-003

#### フェーズ3: TuiApp への切替フロー統合（見積もり: 1.0d）
5. **TASK-005: 子ウィジェット set_cwd / set_root / clear API 追加**
   - 内容: `_ExplorerTree.set_root`, `FileViewPane.set_cwd` + `clear`, `GitInfoPanel.set_cwd` を実装
   - 見積もり: 0.3d
   - 依存: なし
6. **TASK-006: TuiApp `_apply_worktree_switch` 実装**
   - 内容: `root_path` 差し替え + 子ウィジェット API を順に呼び、`current_path = None` に
   - 見積もり: 0.3d
   - 依存: TASK-005
7. **TASK-007: `WorktreeSwitchConfirmDialog` ModalScreen 実装**
   - 内容: `widgets/worktree_switch_confirm.py` を新設。3 択ボタン + キーバインド
   - 見積もり: 0.4d
   - 依存: なし

#### フェーズ4: dirty 時フロー統合 + 統合テスト（見積もり: 0.7d）
8. **TASK-008: `on_git_info_panel_worktree_changed` 実装**
   - 内容: dirty チェック → モーダル / 即時切替分岐。キャンセル時の Select ロールバック
   - 見積もり: 0.3d
   - 依存: TASK-004, TASK-006, TASK-007
9. **TASK-009: 統合 App テスト**
   - 内容: `tests/test_tui_app_worktree_switch.py` で pilot 経由のフローを検証（即時切替 / 破棄 / キャンセル / 保存して切替）
   - 見積もり: 0.4d
   - 依存: TASK-008

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|---------------|----------|------|
| M1: サービス層完了 | TASK-001/002 マージ | +0.5d |
| M2: UI Select 完成 | TASK-003/004 マージ | +1.2d |
| M3: 切替フロー完成 | TASK-005/006/007 マージ | +2.2d |
| M4: 統合完了 | TASK-008/009 マージ | +2.9d |

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**: `list_worktrees` (`tests/test_git_info_worktrees.py`)
- **重点項目**:
  - main 単独
  - main + linked 複数
  - detached HEAD
  - bare 除外
  - 非 git / git 不在
  - ソート順

### 7.2 統合テスト
- **対象**: `GitInfoPanel` widget (`tests/test_git_info_panel_select.py`)
- **シナリオ**:
  - Select option 構築（worktree 1個 / 複数）
  - Select 選択 → `WorktreeChanged` Message 発火
  - 同値選択時に Message 発火しない
  - 非 git 時は Select 非表示

### 7.3 E2E (App) テスト
- **対象**: `TuiApp` (`tests/test_tui_app_worktree_switch.py`)
- **シナリオ**:
  - clean 状態で切替 → root / Tree / GitInfoPanel が更新
  - dirty 状態で切替 → ConfirmDialog 表示
  - 「破棄」選択 → 切替実行
  - 「キャンセル」選択 → Select 値が旧値に戻る
  - 「保存して切替」選択 → save 後に切替

### 7.4 パフォーマンステスト
- 対象: `refresh_status()` の総合所要時間
- 合格基準: worktree 10 個で 100ms 以下

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|----------|------|
| Select キャンセル時のロールバックで二重 Changed 発火 | 中 | 中 | `with select.prevent(Select.Changed)` で囲む |
| `DirectoryTree.path` 差し替えで内部キャッシュが残る | 中 | 低 | `path = ...; reload()` を採用、ダメなら親で `_ExplorerTree` を re-mount |
| dirty + 保存失敗時の状態不整合 | 中 | 低 | `Saved` Message 受信を待ってから `_apply_worktree_switch`、失敗時は notify_error |
| 切替先 worktree が削除されている | 低 | 低 | `Path.exists()` 事前チェックで notify_error |

### 8.2 ビジネスリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|----------|------|
| ヘッダ UI 変更に対する違和感 | 低 | 中 | worktree 1 個でも Select を出す一貫設計、ヘルプ画面に説明追加 |

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- Textual `Select` ウィジェット（既存依存）
- 既存 `services/git_info.py` の `_run_git`, `is_git_repo` 等

### 9.2 前提条件
- ユーザ環境に `git` バイナリがある（既存前提と同じ）
- `git worktree list --porcelain` がサポートされている git バージョン (2.7+) を使用

---

## 10. 成功の指標（KPI）

### 定量的指標
- worktree 切替操作の所要時間: 平均 200ms 以下（select → 反映完了）
- 関連テストのカバレッジ: 90% 以上

### 定性的指標
- ターミナル切替なしで複数 worktree の差分確認が完結すること
- dirty 時のデータ消失事故が発生しないこと

---

## 11. リリース計画

### 11.1 リリース戦略
- 単一 PR でマージ。フェーズ1〜4 の TASK を順に積む
- ロールバック: revert で完結（既存挙動はサービス層追加のみで影響なし）

### 11.2 トレーニング・ドキュメント
- `widgets/help_screen.py` に「ヘッダの Select で worktree 切替」の説明を追記

---

## 12. 関連ドキュメント

- [会話履歴](./conversation.md)
- [コンテキスト](./context.md)
- [調査結果](./research.md)

---

## 13. 承認

| 役割 | 名前 | 承認日 | ステータス |
|------|------|--------|-----------|
| プロダクトオーナー | makotan | - | Pending |
| テックリード | - | - | Pending |

---

## 変更履歴

| 日付 | バージョン | 変更内容 | 変更者 |
|------|----------|----------|--------|
| 2026-04-27 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前にレビューと承認を得てください。*
