# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-28 04:01:07

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv（TUIファイルビューア）において、view/diffペインでテキストを選択した際に、選択文字列をキーワードとして自動的にプロジェクト内検索を実行する機能を追加する。検索はファイル名一致とファイル内容（grep）の2種類を並行で行い、結果を右上のGitInfoPanelの位置に表示する。テキスト選択が解除されたら元のGitInfoPanelに戻す。

検索範囲は.gitignore準拠でプロジェクト全体、トリガーはデバウンス付き自動、キーワードは2文字以上・空白を含まない文字列に限定する。

---

## ユーザーストーリー

### As a aidd-fvユーザー（コードを読みながら関連箇所を素早く探したい開発者）
I want to view/diffペインで気になるシンボル/語句を選択するだけで、プロジェクト内の関連ファイル・該当箇所が即座に見える
So that 検索コマンドを叩いたり別ツールに切替えなくても、コードリーディングや差分レビューの流れを切らずに調査できる

---

## 要件定義

### 機能要件
1. **テキスト選択検出**
   - 説明: view（AnnotatedTextArea）とdiff（DiffView）の両方で選択範囲を検出
   - 優先度: 高
   - 実現方法:
     - viewはTextual TextArea標準の`selection`reactiveをwatch
     - diffはDiffView（Static派生）に選択機構を追加する必要あり

2. **キーワード正規化と制約チェック**
   - 説明: 選択文字列が「2文字以上 / 空白を含まない」を満たすときのみ検索発火
   - 優先度: 高
   - 実現方法: 選択イベントでstrip+条件判定。不一致時は検索をキャンセル

3. **デバウンス付き自動検索**
   - 説明: 選択変更後一定時間（例: 250ms）安定したら検索開始
   - 優先度: 高
   - 実現方法: Textualの`set_timer`でデバウンス。次の変更でタイマーリセット

4. **ファイル名検索**
   - 説明: プロジェクト配下（.gitignore準拠）のファイルパス・ファイル名にキーワードを部分一致で検索
   - 優先度: 高
   - 実現方法: pathspecで.gitignoreを解釈して一覧化、ファイル名にlowercase部分一致

5. **ファイル内容検索（grep）**
   - 説明: 同じスコープでファイル内容にキーワード検索。ヒットごとに「ファイルパス・行番号・前後2行」を抽出
   - 優先度: 高
   - 実現方法: ripgrep（rg）が利用可能なら呼び出し、無ければPythonでフォールバック実装

6. **検索結果ペインの差し替え**
   - 説明: 右上のGitInfoPanelをSearchResultPanelに置き換え、選択解除でGitInfoPanelに戻す
   - 優先度: 高
   - 実現方法: 右Vertical(`#right`)内のchildrenを動的に差し替え、状態管理クラスで2モードを管理

7. **キャンセル可能な検索実行**
   - 説明: 選択が連続変化した際、進行中の検索を打ち切って次へ
   - 優先度: 高
   - 実現方法: Textual workerまたはasyncio.Taskで管理しcancel可能に

8. **検索結果からのジャンプ**
   - 説明: 結果項目を選んでEnterするとファイル/該当行へジャンプ
   - 優先度: 中
   - 実現方法: ListView/OptionList選択でExplorerTree+FileViewPaneを更新

### 非機能要件
- **パフォーマンス**: 中規模リポジトリ（1万ファイル以下）で初回キーワード検索結果表示まで500ms以内目標
- **応答性**: 検索中もUIブロックしない（async/worker）
- **キャンセル性**: 100ms以内に進行中検索の打ち切り反映
- **保守性**: 既存pane構造（tui_layout.py / tui_pane_state.py）を尊重し、検索機能は独立widgetとして実装
- **依存最小化**: 既存依存（textual, rich）優先。pathspecの追加検討、ripgrepはオプション

---

## 技術的考慮事項

### 既存システムとの統合
- `src/aidd_fv/commands/widgets/file_view_pane.py` に選択イベントの発火を追加
- `src/aidd_fv/commands/widgets/diff_view.py` （Static派生）への選択機構追加 ← **論点**
- `src/aidd_fv/commands/tui_layout.py` の `#right` Vertical 内でwidget差し替え
- `src/aidd_fv/commands/tui_pane_state.py` の右ペイン状態に「検索結果モード」を追加

### 技術スタック
- **TUI**: Textual 8.2.x
- **検索**: ripgrep優先 + Python fallback（subprocess + pathspec）
- **gitignore解釈**: pathspec ライブラリ追加検討
- **非同期**: Textual Worker / asyncio.Task

### 制約条件
- TextualのStatic（DiffView）はデフォルトで選択非対応 → 構造変更が必要
- AIChatPanelとGitInfoPanelの並びを保ったまま検索結果モードを追加するため、状態遷移の整理が必要

---

## ユーザーインターフェース

### 画面・機能一覧
1. **SearchResultPanel（新規）** - 検索結果表示。上部にキーワードと件数、下にファイル名一致セクション、ファイル内容一致セクション
2. **GitInfoPanel（既存）** - 通常モードで右上に表示
3. **AIChatPanel（既存）** - 右下、検索モードに関わらず維持

### データフロー
1. ユーザーがview/diffでテキスト選択
2. 選択イベント → デバウンス → キーワード正規化 → 検索worker起動
3. 検索worker: ファイル名検索 + grep検索を並行/順次実行
4. 結果到着 → SearchResultPanelに反映、`#right`先頭をGitInfoPanelからSearchResultPanelに差し替え
5. 選択解除/無効キーワード → workerキャンセル + SearchResultPanel removeしてGitInfoPanelをmount

---

## 疑問点・未解決事項

- [x] DiffViewでの選択をどう実現するか → **viewのみMVP対応、diffは後フェーズ**
- [x] ripgrepを必須依存にするか → **ripgrep必須（未インストールはエラー表示）**
- [x] 検索結果のレンダリング形式 → **セクション分け（Files/Matches）+Enterでジャンプ**
- [x] 大量ヒット時の上限 → **ファイル名50件・grep100件で打ち切り**
- [x] 検索スコープ → .gitignore準拠
- [x] トリガー → デバウンス自動（推奨250ms）
- [x] キーワード制約 → 2文字以上・空白なし
- [ ] キャッシュ戦略（直近N件のキーワードで結果再利用） → フェーズ2以降で検討

---

*このコンテキストは対話を通じて継続的に更新されています。*
