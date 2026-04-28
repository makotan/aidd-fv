# PRD: Ctrl+R による TUI 全体リロード（ディレクトリツリーを含む）

**作成日**: 2026-04-28
**最終更新**: 2026-04-28
**ステータス**: Draft
**優先度**: 高 - すぐに必要

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
`aidd-fv tui` の `Ctrl+R` を、現状の「ファイルビューのみ再読込」から「TUI 全体の状態同期」へ拡張する。具体的には、ファイルビュー・ディレクトリツリー・git ステータス・検索結果パネルを同時に最新状態へ揃える。これにより、外部ツール（git, IDE, スクリプト等）で発生したファイルシステムの変更を、TUI を再起動せずに反映できるようになる。

### 背景と目的
現在 `Ctrl+R` は `FileViewPane.reload()` のみを呼ぶため、外部で追加・削除・リネームされたファイルやディレクトリは左ペインに反映されない。利用者は TUI を再起動するか、worktree 切替に頼る必要があり、開発フローのテンポを損ねている。

### 期待される成果
- TUI を再起動せず、外部変更を即座に反映できる
- git ステータス（色分け・パネル）が常に最新の状態になる
- 古い検索結果が混在することによる誤操作を防ぐ
- 既存のキーバインドのみで完結し、ユーザー学習コストはゼロ

---

## 2. ユーザーストーリー

### プライマリーユーザーストーリー
```
As a aidd-fv TUI を使う開発者
I want to Ctrl+R 一つでファイル・ディレクトリツリー・git ステータス・検索結果を同期したい
So that 外部ツールでファイル変更後も TUI を再起動せず作業を継続できる
```

---

## 3. 機能要件

### 3.1 MVP 範囲

#### 必須機能
1. **`Ctrl+R` でファイルビュー再読込（既存動作の維持）**
   - **説明**: `FileViewPane.reload()` を従来どおり呼ぶ
   - **受け入れ基準**:
     - [ ] 編集中のファイルが外部で書き換えられた場合、`Ctrl+R` で表示が最新内容に更新される
   - **優先度**: 高

2. **`Ctrl+R` でディレクトリツリー再列挙**
   - **説明**: `_ExplorerTree.reload()` を呼び、外部で追加・削除・リネームされたファイル/ディレクトリを反映する
   - **受け入れ基準**:
     - [ ] tree.path 配下に新規ファイルを追加 → `Ctrl+R` でツリーに表示される
     - [ ] tree.path 配下のファイルを削除 → `Ctrl+R` でツリーから消える
     - [ ] サブディレクトリを新規作成 → `Ctrl+R` でツリーに表示される
   - **優先度**: 高

3. **`Ctrl+R` で git ステータス更新**
   - **説明**: `_ExplorerTree.refresh_git_status()` および `GitInfoPanel.refresh_status()` を呼ぶ
   - **受け入れ基準**:
     - [ ] 外部で `git add` 実行後、`Ctrl+R` でツリーの色分けと git パネルが staged 表示に変わる
     - [ ] 外部で新規ファイル作成後、`Ctrl+R` で当該ファイルが untracked 色になる
   - **優先度**: 高

4. **`Ctrl+R` で検索結果パネルをクリア**
   - **説明**: `SearchResultPanel.clear()` を呼び、直前の検索結果を破棄する
   - **受け入れ基準**:
     - [ ] 検索結果が表示されている状態で `Ctrl+R` → ヒットリストが空になる（または初期表示に戻る）
     - [ ] エラー表示中（rg 未導入等）→ クリアされる
   - **優先度**: 中

5. **ツリーの展開状態を best-effort で保持**
   - **説明**: reload 前に展開済みノードのパスを収集し、reload 完了後に `reveal_path()` で再展開する。`current_path` がある場合は最後にそれを reveal して選択を戻す。
   - **受け入れ基準**:
     - [ ] 複数階層が展開された状態で `Ctrl+R` → 展開状態が（完全でなくとも）大部分維持される
     - [ ] `current_path` が設定されている場合、リロード後も該当ファイルが選択される
     - [ ] reload 中に外部で削除されたパスは黙って無視する（例外を投げない）
   - **優先度**: 中

#### 除外する機能（スコープ外）
- **`e`（外部エディタ）復帰後の同等処理** - 理由: 現状動作で問題なく、影響範囲を最小化したい
- **ファイル監視（watchdog 等）による自動リロード** - 理由: 別機能として独立検討
- **別キーバインド（F5, Ctrl+Shift+R 等）の追加** - 理由: 既存キーで十分

### 3.2 フェーズ2以降の機能候補
- 自動リロード（FS イベント駆動）
- リロード進捗の通知（大規模リポジトリで時間がかかる場合）

---

## 4. 非機能要件

### 4.1 パフォーマンス
- **応答時間**: `Ctrl+R` で UI スレッドがブロックしない（DirectoryTree.reload は非同期実装）
- **大規模対応**: 数千ファイル規模のディレクトリでも UI フリーズが発生しない

### 4.2 セキュリティ
- 既存と同等。外部入力なし

### 4.3 可用性・信頼性
- **エラーハンドリング**: reload 中にディレクトリが消えていてもアプリがクラッシュしない
- **再展開失敗**: 一部パスの再展開に失敗しても他のパスの再展開は継続する

### 4.4 保守性・拡張性
- **コード品質**: 既存スタイル（type hints, snake_case, double quote, 88 col, ruff format）に準拠
- **テスト**: 既存テストが通る + 新規スモークテストを最低 1 本追加
- **構造**: `action_reload` 内処理が増えるため、`tui_worktree_switch.py` のようにヘルパー関数 `tui_full_reload.py`（または既存ファイルに関数追加）として切り出すことを推奨

---

## 5. 技術仕様

### 5.1 アーキテクチャ

#### 影響箇所
- `src/aidd_fv/commands/tui_app.py` — `action_reload()` を拡張
- `src/aidd_fv/commands/widgets/search_result_panel.py` — `clear()` メソッド新設
- `src/aidd_fv/commands/widgets/explorer_tree.py` — 展開ノード列挙ヘルパを必要なら追加
- 新規（任意）: `src/aidd_fv/commands/tui_full_reload.py` — フローを切り出し

#### コンポーネント
- **TuiApp**: フローのオーケストレーター
- **_ExplorerTree**: ツリー再列挙 + git status 更新
- **FileViewPane**: ファイル再読込
- **GitInfoPanel**: git パネル更新
- **SearchResultPanel**: クリア（新メソッド `clear()` を追加）

### 5.2 データモデル

#### 新規モデル
なし。

#### 既存への変更
- `SearchResultPanel` に `clear()` メソッドを追加（state を初期表示に戻す）

### 5.3 API 設計

#### 新規メソッド
1. **`SearchResultPanel.clear() -> None`**
   - 目的: 検索結果を初期表示（空セクション + error 非表示）に戻す
   - 実装方針:
     - `_file_hits_by_idx` / `_grep_hits_by_idx` をクリア
     - `#files` / `#matches` の OptionList を `clear_options()` で空にする
     - `#keyword-header` を空文字に
     - `_set_error_visible(False)` / `_set_results_visible(False)` 相当を呼ぶ

2. **（任意）`_ExplorerTree.collect_expanded_paths() -> list[Path]`**
   - 目的: 現在展開中ノードのパス一覧を取得
   - 代替: `tui_app.py` 側で Tree のノードを巡回するヘルパでもよい

#### 既存メソッドの変更
- **`TuiApp.action_reload()`**
  - 変更前:
    ```python
    def action_reload(self) -> None:
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.reload()
    ```
  - 変更後（疑似コード）:
    ```python
    def action_reload(self) -> None:
        # 1. ファイルビュー再読込
        if (pane := self._try_query(FileViewPane)) is not None:
            pane.reload()

        # 2. ツリー展開状態を退避
        tree = self._try_query(_ExplorerTree)
        expanded_paths: list[Path] = []
        if tree is not None:
            expanded_paths = _collect_expanded_paths(tree)

        # 3. ツリー再列挙（非同期）→ 完了後に再展開
        async def _restore() -> None:
            if tree is None:
                return
            await tree.reload()
            for p in expanded_paths:
                with contextlib.suppress(Exception):
                    tree.reveal_path(p)
            if self.current_path is not None:
                with contextlib.suppress(Exception):
                    tree.reveal_path(self.current_path)
            tree.refresh_git_status()

        if tree is not None:
            self.run_worker(_restore(), exclusive=False)

        # 4. git パネル更新
        if (panel := self._try_query(GitInfoPanel)) is not None:
            panel.refresh_status()

        # 5. 検索結果クリア
        if (sp := self._try_query(SearchResultPanel)) is not None:
            sp.clear()
    ```
  - 後方互換性: キーバインド `Ctrl+R` 自体は不変。挙動が「ファイルのみ」→「全体」に拡大される（破壊的ではないが期待値変更あり）

### 5.4 UI/UX 設計

#### 画面の変化
- 視覚的には大きな変化なし（リロード結果に応じてツリー/色/パネルが更新される）
- リロード中に一瞬ツリーが空になる可能性あり（Textual 標準挙動）

---

## 6. 実装計画

### 6.1 タスク分解

#### タスク 1: `SearchResultPanel.clear()` の追加
- 内容: メソッド実装 + 単体テスト
- 見積もり: 0.5 日
- 依存: なし
- 受け入れ:
  - [ ] `clear()` 後、`update()` で再描画できる
  - [ ] テスト追加

#### タスク 2: ツリー展開ノード列挙ヘルパ
- 内容: `tui_app.py` または `explorer_tree.py` に `_collect_expanded_paths(tree)` を追加
- 見積もり: 0.5 日
- 依存: なし
- 受け入れ:
  - [ ] 展開済みノードのパス一覧（Path 型）が返る
  - [ ] 再帰巡回でサブツリーも含める

#### タスク 3: `action_reload` の拡張
- 内容: 上記 5.3 の疑似コードに基づく実装。worker での非同期再展開を含む
- 見積もり: 1 日
- 依存: タスク 1, 2
- 受け入れ:
  - [ ] 機能要件 1〜5 の受け入れ基準をすべて満たす
  - [ ] 既存スモークテストが落ちない

#### タスク 4: スモークテストの追加
- 内容: `tests/test_tui_*.py` に「Ctrl+R でツリーが再列挙されること」「検索結果がクリアされること」のテストを追加
- 見積もり: 0.5 日
- 依存: タスク 3

#### タスク 5: ヘルプ表示・ドキュメント更新
- 内容: README の Ctrl+R 説明を「Reload (file + tree + git + search)」相当に更新。フッター表示は既存ラベル `Reload` のまま
- 見積もり: 0.25 日
- 依存: タスク 3

### 6.2 マイルストーン

| マイルストーン | 完了条件 | 期日 |
|--------------|---------|------|
| M1: clear/ヘルパ実装 | タスク 1, 2 完了、テスト緑 | 着手 +1 日 |
| M2: action_reload 拡張 | タスク 3 完了、手動動作確認OK | 着手 +2 日 |
| M3: テスト・ドキュメント | タスク 4, 5 完了、レビュー反映 | 着手 +3 日 |

---

## 7. テスト戦略

### 7.1 単体テスト
- **対象**: `SearchResultPanel.clear()`
- **重点**: クリア後に `update()` を呼んでも例外が出ないこと

### 7.2 統合テスト（Textual Pilot 利用）
- **対象**: `TuiApp.action_reload`
- **シナリオ**:
  - tmp ディレクトリに新規ファイル追加 → `await pilot.press("ctrl+r")` → ツリーに反映される
  - tmp ディレクトリのファイル削除 → ツリーから消える
  - 検索結果ありの状態で Ctrl+R → 検索結果がクリアされる
  - 複数階層展開状態で Ctrl+R → 主要な展開が維持される（best-effort、完全一致は要求しない）
  - `current_path` がある場合 → リロード後も選択が維持される

### 7.3 手動テスト
- 大きいリポジトリでの体感確認（UI ブロックなし）

---

## 8. リスクと対策

### 8.1 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 展開状態の保持が思ったとおり動かない（reveal_path のタイミング問題） | 中 | 中 | `await tree.reload()` 後に reveal_path を呼ぶワーカで完結。失敗時は best-effort としてサイレントスキップ |
| reload 中に外部でディレクトリ削除 → reveal_path で例外 | 低 | 低 | `contextlib.suppress(Exception)` でラップ |
| 大規模リポジトリで体感悪化 | 中 | 低 | DirectoryTree は非同期だが、必要なら将来 reload_node を活用した部分リロードを検討 |
| 既存テストへの影響（特に `Ctrl+R` 関連） | 中 | 中 | 既存テストを回した上で、期待値変更が必要なテストを差分修正 |

### 8.2 ビジネスリスク
特になし（内部 CLI ツールの UX 改善）

---

## 9. 依存関係と前提条件

### 9.1 技術的依存
- Textual の `DirectoryTree.reload()` / `reveal_path()` API（既存利用）
- 既存 `_ExplorerTree.refresh_git_status()` / `GitInfoPanel.refresh_status()`

### 9.2 前提条件
- `aidd-fv tui` の現行構造（左ペイン: tree、中央: file view、右ペイン: git/search/AI）

---

## 10. 成功の指標（KPI）

### 定量的指標
- **再起動回数**: 開発者が外部変更反映のため TUI を再起動する頻度がほぼゼロになる（自己申告）
- **リロード応答**: 中規模リポジトリ（数百〜数千ファイル）で 1 秒以内に体感更新

### 定性的指標
- 利用者から「外部変更が反映されない」苦情が出ない

---

## 11. リリース計画

### 11.1 リリース戦略
- 単発 PR としてマージ。既存ユーザーへは README 更新で周知

### 11.2 移行計画
- なし（破壊的変更なし）

### 11.3 ドキュメント
- README の Ctrl+R 説明を更新
- 必要なら CLAUDE.md / docs/dev/context.md にも反映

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
|------|----------|---------|--------|
| 2026-04-28 | 1.0 | 初版作成 | Claude Code |

---

*このPRDは対話セッションを通じて作成されました。実装前に関係者のレビューと承認を得てください。*
