---
name: click_to_copy_path-prd
description: ファイル名ヘッダ・行番号クリックでクリップボードコピーする機能のPRD
type: prd
---

# PRD: ファイルパス・行番号クリックでクリップボードコピー

**作成日**: 2026-04-28
**バージョン**: 1.0
**対象プロダクト**: aidd-fv (Textual TUI)
**関連セッション**: [.dcs/20260428181352_click_to_copy_path](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv の中央ペイン（FileViewPane）におけるファイル名ヘッダおよび View タブの行番号 (gutter) をクリックすると、`path/filename` または `path/filename:line` 形式の文字列をクリップボードへコピーする機能を追加する。

### 背景と目的
- ユーザーは aidd-fv で閲覧中のコードを Claude Code 等の AI に貼り付けて参照させる場面が多い
- 現状、参照文字列は手動で組み立てる必要があり、行番号や相対パスを毎回確認する手間がある
- ワンクリックで AI に貼れる文字列が手に入れば、AI 連携ワークフローが加速する

### 期待される成果
- ファイル参照文字列の入力工数削減（タイプ操作 0 回）
- AI への質問品質向上（行番号付き参照が即得られる）
- 既存機能・テスト・依存に影響を与えず、薄い追加実装で導入できる

---

## 2. ユーザーストーリー

- **As a** aidd-fv ユーザー（開発者）
  **I want to** ファイル名ヘッダや行番号をクリックして即座にパス情報をクリップボードへコピーしたい
  **So that** AI への参照付き質問を素早く組み立てられる

- **As a** aidd-fv ユーザー
  **I want to** コピーが成功したことを視覚的に確認したい
  **So that** 何度もクリックして無駄に上書きすることを避けられる

- **As a** aidd-fv ユーザー
  **I want to** 行範囲を選択してから行番号をクリックすると `:start-end` 形式でコピーされたい
  **So that** 関数や塊単位で AI に参照範囲を伝えられる

---

## 3. 機能要件

### F-1: ファイル名ヘッダのクリックコピー（MVP）
中央ペイン上部の `Static#file-view-path` をクリックすると、現在開いているファイルの cwd 相対パスをクリップボードにコピーする。

**仕様**:
- コピー文字列は `FileViewPane._format_relative_path(self._current_path, self._cwd)` の戻り値（省略前の生パス）
- `self._current_path is None`（ファイル未ロード時）は no-op（フィードバックも出さない）
- cwd 外ファイルは既存ロジックに従い絶対パスがコピーされる（デフォルト採用）

**受け入れ基準**:
- [ ] ファイルが開かれた状態で `Static#file-view-path` をクリックすると `app.copy_to_text(<相対パス>)` が呼ばれる
- [ ] ファイルが開かれていない状態でクリックしても `app.copy_to_text` は呼ばれない
- [ ] 表示が `truncate_path_left` で省略されていても、コピーされる文字列は省略前の生パス
- [ ] cwd 外ファイルでは絶対パスがコピーされる
- [ ] クリック成功時にハイライト（F-3）が発火する

### F-2: 行番号クリックでのコピー（MVP / View タブのみ）
`AnnotatedTextArea` の gutter（行番号エリア）をクリックすると `path/filename:line` 形式（範囲選択中は `:start-end`）をコピーする。

**仕様**:
- gutter 判定: `event.x < self.gutter_width` のときのみ作動。本文クリックは TextArea 既定動作（カーソル移動）を維持
- 行番号の算出: `event.y + self.scroll_offset.y + 1`（1-origin）
- 範囲選択考慮:
  - `self.selection.start != self.selection.end` のとき:
    - `start_row != end_row`: `path/filename:start_row-end_row`（行 1-origin）
  - `start_row == end_row` または選択なし: `path/filename:N`（N はクリック行 もしくは 単一行選択の行番号）
- 範囲選択取得元はクリック直前の `self.selection` reactive
- ファイル未ロード時 (`FileViewPane._current_path is None`) は no-op
- 行番号クリック後にカーソル移動・選択解除が起きないよう `event.stop()` する

**受け入れ基準**:
- [ ] gutter (`event.x < gutter_width`) クリックで親 `FileViewPane` に `LineNumberClicked` メッセージが post される
- [ ] 本文 (`event.x >= gutter_width`) クリックでは `LineNumberClicked` は post されず、TextArea 既定のカーソル移動が動く
- [ ] 選択なしで gutter クリック → `path/filename:N`（N はクリック行）
- [ ] 単一行選択（start_row == end_row）で gutter クリック → `path/filename:N`（N は選択行）
- [ ] 複数行選択（start_row != end_row）で gutter クリック → `path/filename:start-end`（昇順正規化）
- [ ] ファイル未ロード時の gutter クリックは no-op
- [ ] クリック成功時にハイライト（F-3）が発火する

### F-3: コピー成功フィードバック（MVP）
コピー実行時に titlebar をハイライトし、約 600ms 後に元に戻す。

**仕様**:
- 対象要素: `Horizontal#file-view-titlebar`（titlebar 全体）に CSS クラス `file-view-titlebar--copied` を付与
- 持続時間: 600ms（`set_timer(0.6, self._unhighlight_titlebar)`）
- 連打時はタイマーを差し替え（前回タイマーを `stop()` してから新規タイマーを起動）
- ハイライトは「コピーが実際に呼び出された」場合のみ発火（no-op 時は発火しない）

**受け入れ基準**:
- [ ] コピー成功直後に titlebar に `file-view-titlebar--copied` クラスが付く
- [ ] 約 600ms 後にクラスが外れる
- [ ] 600ms 以内に再度クリックすると、タイマーがリセットされ最後のクリックから 600ms 後に外れる
- [ ] no-op 条件（ファイル未ロード等）ではクラスが付与されない

---

## 4. 非機能要件

### 互換性
- 既存テスト（`tests/` 配下）を破壊しないこと
- `FileViewPane` / `AnnotatedTextArea` / `DiffView` の既存パブリック API は変更しない
- View タブと Diff タブの既存挙動（カーソル移動・選択・スクロール）は維持

### 保守性
- 新規 Widget は作らない（`FileViewPane` と `AnnotatedTextArea` への薄い追加で完結）
- 行範囲整形などのロジックは小さなプライベートメソッドに切り出す
- 型ヒントを完備し、Ruff のルール (line 88, double quote, import order) を満たす

### 応答性
- クリックからコピー応答まで 50ms 未満（ローカル処理のみ・I/O 無し）
- ハイライトのタイマーは UI スレッドをブロックしない (`set_timer`)

### 依存追加なし
- `pyperclip` 等の新規依存は追加しない
- Textual 標準の `App.copy_to_text(text)`（OSC52 シーケンス）のみ利用
- OSC52 が無効なターミナルでの追加エラーハンドリングは行わない（Textual 標準挙動に委ねる、デフォルト採用）

---

## 5. 技術仕様

### 5.1 アーキテクチャ概要

```
[Static#file-view-path] --on_click--> FileViewPane._on_titlebar_click
                                          |
[AnnotatedTextArea gutter] --on_click--> AnnotatedTextArea._on_click
                                          |  (gutter判定 → 行/範囲算出)
                                          v
                                  post_message(LineNumberClicked(suffix))
                                          |
                                          v
                                  FileViewPane._on_line_number_clicked
                                          |
                                          v
                              FileViewPane._copy_path_to_clipboard(suffix)
                                          |
                              app.copy_to_text(text)  +  _flash_titlebar()
```

### 5.2 該当ファイルへの変更点

#### `src/aidd_fv/commands/widgets/file_view_pane.py`
- 新規メッセージクラスは Pane 側では定義不要（受信側）。`AnnotatedTextArea` 側で定義したものを `on_<message_name>` ハンドラで受ける
- 新規メソッド:
  - `def _copy_path_to_clipboard(self, suffix: str = "") -> None`
    - `self._current_path` が `None` のときは早期 return
    - `path = self._format_relative_path(self._current_path, self._cwd)`
    - `text = f"{path}{suffix}"`（`suffix` は `""` または `":N"` / `":S-E"`）
    - `self.app.copy_to_text(text)`
    - `self._flash_titlebar()`
  - `def _flash_titlebar(self) -> None`
    - 既存タイマーがあれば `stop()` してから新規 `set_timer(0.6, self._unhighlight_titlebar)`
    - titlebar (`self.query_one("#file-view-titlebar", Horizontal)`) に `add_class("file-view-titlebar--copied")`
  - `def _unhighlight_titlebar(self) -> None`
    - titlebar から `remove_class("file-view-titlebar--copied")`
- 新規ハンドラ:
  - `def on_click(self, event: events.Click) -> None`
    - `event.widget` が `Static#file-view-path` の場合のみ `_copy_path_to_clipboard("")` を呼ぶ
    - もしくは Static 個別の `on_click` をクラス内クロージャで結びつける（Pane 側 on_click + id チェックを優先採用）
  - `def on_annotated_text_area_line_number_clicked(self, message: "AnnotatedTextArea.LineNumberClicked") -> None`
    - `self._copy_path_to_clipboard(message.suffix)` を呼ぶ
- 新規 state:
  - `self._copy_flash_timer: Timer | None = None`（`__init__` で初期化）
- CSS（同ファイル `DEFAULT_CSS` または既存 `CSS_PATH`）:
  - `.file-view-titlebar--copied { background: $accent; }`（`$success` でも可、デフォルトは `$accent`）

#### `src/aidd_fv/commands/widgets/annotated_text_area.py`
- 新規メッセージ:
  ```python
  class LineNumberClicked(Message):
      """gutter クリックで親に通知するメッセージ。

      suffix は ":N" または ":S-E" の形式（コロン込み）。
      """

      def __init__(self, suffix: str) -> None:
          super().__init__()
          self.suffix = suffix
  ```
- 新規ハンドラ:
  - `def on_click(self, event: events.Click) -> None`
    - `if event.x >= self.gutter_width: return`（既定動作維持）
    - クリック行: `clicked_row = event.y + self.scroll_offset.y + 1`（1-origin、文書範囲外の場合は no-op）
    - 範囲選択判定:
      - `sel = self.selection`
      - `start_row = sel.start[0] + 1`、`end_row = sel.end[0] + 1`
      - `s, e = sorted((start_row, end_row))`
      - `if sel.start != sel.end and s != e: suffix = f":{s}-{e}"`
      - `elif sel.start != sel.end and s == e: suffix = f":{s}"`（単一行選択）
      - `else: suffix = f":{clicked_row}"`
    - `self.post_message(self.LineNumberClicked(suffix))`
    - `event.stop()` でカーソル移動を抑止

### 5.3 メソッドシグネチャ案（要約）

```python
# annotated_text_area.py
class AnnotatedTextArea(TextArea):
    class LineNumberClicked(Message):
        def __init__(self, suffix: str) -> None: ...

    def on_click(self, event: events.Click) -> None: ...

# file_view_pane.py
class FileViewPane(Widget):
    def on_click(self, event: events.Click) -> None: ...
    def on_annotated_text_area_line_number_clicked(
        self, message: AnnotatedTextArea.LineNumberClicked
    ) -> None: ...
    def _copy_path_to_clipboard(self, suffix: str = "") -> None: ...
    def _flash_titlebar(self) -> None: ...
    def _unhighlight_titlebar(self) -> None: ...
```

### 5.4 CSS クラス
| クラス名 | 役割 | デフォルト |
| --- | --- | --- |
| `file-view-titlebar--copied` | コピー成功時 600ms 付与 | `background: $accent;` |

### 5.5 デフォルト採用事項（明示）
- ハイライト色: `$accent`
- ハイライト持続時間: 0.6 秒
- 単一行選択時の表記: `:N`（`:N-N` ではない）
- cwd 外ファイル: 絶対パスをそのままコピー（既存 `_format_relative_path` の挙動）
- ファイル未ロード時: no-op（フィードバックも出さない）
- OSC52 失敗時: 追加対応なし（Textual 標準挙動に任せる）
- 本文クリック: 既定動作維持（カーソル移動）

---

## 6. 実装計画

### フェーズ1: 基盤
- T1-1: `AnnotatedTextArea.LineNumberClicked` メッセージクラスを追加
- T1-2: `FileViewPane` に `_copy_flash_timer`, `_copy_path_to_clipboard`, `_flash_titlebar`, `_unhighlight_titlebar` を追加（メッセージ送信なしで単独動作確認）
- T1-3: CSS クラス `file-view-titlebar--copied` を追加

依存: なし

### フェーズ2: 機能
- T2-1: `Static#file-view-path` のクリックを Pane で捕捉（F-1）
- T2-2: `AnnotatedTextArea.on_click` で gutter 判定と行/範囲算出（F-2）
- T2-3: `FileViewPane.on_annotated_text_area_line_number_clicked` で `_copy_path_to_clipboard(suffix)` を呼ぶ
- T2-4: コピー成功時に `_flash_titlebar()` でハイライト（F-3）

依存: フェーズ1 完了

### フェーズ3: テスト・統合
- T3-1: `tests/test_file_view_pane.py` に F-1 系テスト追加
- T3-2: `tests/test_annotated_text_area.py` に F-2 系テスト追加（既存ファイルがなければ新設）
- T3-3: ハイライト挙動 (F-3) のテスト追加
- T3-4: 既存テスト一式が通ることを `uv run pytest` で確認
- T3-5: `uv run ruff check .` / `uv run ruff format --check .` を通す

依存: フェーズ2 完了

---

## 7. テスト戦略

### フレームワーク
- `pytest` + `Textual` の `App.run_test()` Pilot

### モック方針
- `app.copy_to_text` は `monkeypatch` で `Mock()` に差し替えて呼び出し引数を検証
- タイマーは `Pilot.pause(seconds)` で進める（`asyncio.sleep` で 0.7s 待機して状態確認）
- ファイルロードは既存の `FileViewPane.load_file(path)` を利用

### 主要シナリオ

#### F-1 ヘッダクリック
1. ファイルをロードしてヘッダ Static をクリック → `copy_to_text(<相対パス>)` が一度呼ばれる
2. ファイル未ロードでヘッダクリック → `copy_to_text` は呼ばれない（call_count == 0）
3. cwd 外パスをロードしてクリック → 絶対パスが渡される

#### F-2 行番号クリック
4. View タブで gutter (x=0) をクリック → `copy_to_text(<path>:<row>)`
5. View タブで本文 (x=gutter_width+1) をクリック → `copy_to_text` は呼ばれない、カーソル移動が発生
6. 3行選択して gutter クリック → `:start-end`（昇順）
7. 1行内選択して gutter クリック → `:N`（単一行）
8. 選択を逆方向（end < start）にしてクリック → `:smaller-bigger` に正規化される

#### F-3 ハイライト
9. クリック直後 → titlebar に `file-view-titlebar--copied` が付く
10. 0.7秒待つ → クラスが外れる
11. 0.3秒間隔で2回クリック → 最後のクリックから 0.6秒後に外れる

### カバレッジ目標
- 新規追加メソッド・分岐 95% 以上（`uv run pytest --cov` で確認）

---

## 8. リスクと対策

| # | リスク | 影響 | 確率 | 対策 |
| - | --- | --- | --- | --- |
| R1 | Textual の `TextArea.gutter_width` 値が期待と異なる | F-2 が誤判定 | 中 | 実機で `gutter_width` を確認し、必要なら +1 バッファを入れる |
| R2 | `event.x` がローカル座標でない可能性 | gutter 判定ミス | 低 | Textual ドキュメントで `Click.x` がローカル座標であることを再確認、テストで検証 |
| R3 | 行番号クリックで TextArea のカーソル移動が走り選択解除 | UX 劣化 | 中 | `event.stop()` で伝播を止める。テストで selection が維持されるか確認 |
| R4 | OSC52 が無効なターミナルで silent fail | コピーされない | 中 | 仕様としてユーザに通知しない（デフォルト採用）。README で前提として明記する余地あり |
| R5 | `set_timer` が Pane 破棄後に発火 | 例外発生 | 低 | `_unhighlight_titlebar` で `is_mounted` 判定を入れる |
| R6 | `Horizontal#file-view-titlebar` の query が DOM 構造変更で失敗 | 例外 | 低 | 単体テストでマウント直後の query を検証 |

---

## 9. 依存関係と前提条件

### 依存関係
- **新規依存パッケージ**: なし
- **既存利用 API**: `textual.app.App.copy_to_text`, `textual.events.Click`, `textual.message.Message`, `textual.widgets.TextArea.gutter_width`, `textual.widgets.TextArea.scroll_offset`, `textual.widgets.TextArea.selection`

### 前提条件
- Textual のバージョンが `App.copy_to_text` を提供している（既存 `pyproject.toml` の Textual バージョンで利用可能と確認済み）
- ターミナルが OSC52 をサポートしている（サポートしない場合は silent fail でデフォルト挙動）
- `FileViewPane._format_relative_path` / `_current_path` / `_cwd` が引き続き存在する

---

## 10. 成功の指標

### 機能指標
- [ ] F-1, F-2, F-3 の全受け入れ基準にチェックが入る
- [ ] 既存テストすべてが green
- [ ] 新規テストのカバレッジが新規コード範囲で 95% 以上

### 体験指標
- [ ] クリックからクリップボード反映までの体感遅延が無いこと（手動確認）
- [ ] 600ms ハイライトが視認可能（手動確認）
- [ ] AI への貼り付けで `path/filename:line` が一発で機能参照として認識される（手動確認）

### 品質指標
- [ ] `uv run ruff check .` / `uv run ruff format --check .` が clean
- [ ] 新規依存追加 0 件
- [ ] 新規 Widget 追加 0 件

---

## 11. リリース計画

- 段階的ロールアウトは行わず、`main` ブランチへ直接マージする
- リリース前確認:
  1. `uv run pytest` 全 green
  2. `uv run ruff check .` / `uv run ruff format --check .` 通過
  3. `uv run aidd-fv hello` 等で起動確認
  4. View タブで実ファイルを開き、ヘッダ・gutter クリックを手動確認
- 既存ユーザーへの影響: 既存 UI 操作は維持されるため互換性影響なし
- ロールバック: 単一コミットで導入し、不具合発生時は revert で対応

---

## 12. 関連ドキュメント

- [会話履歴 (conversation.md)](./conversation.md)
- [整理されたコンテキスト (context.md)](./context.md)
- [調査結果 (research.md)](./research.md)
- 関連実装:
  - `src/aidd_fv/commands/widgets/file_view_pane.py`
  - `src/aidd_fv/commands/widgets/annotated_text_area.py`
  - `src/aidd_fv/commands/widgets/diff_view.py`（フェーズ2 で対応）

---

## 13. 変更履歴

| バージョン | 日付 | 変更者 | 変更内容 |
| --- | --- | --- | --- |
| 1.0 | 2026-04-28 | Claude Code | 初版作成。MVP（F-1, F-2, F-3）と Diff タブをフェーズ2 に切り出す方針を確定 |
