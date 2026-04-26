# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 19:55:00

[← インデックスに戻る](./index.md)

---

## 調査1: 既存レイアウトと右ペイン構造

**実施日時**: 2026-04-26 19:51:30
**目的**: 右ペインの構造と、表示/非表示にすべきウィジェットの範囲を確認する。

### 調査方法
- Read による以下ファイルの読解
  - `src/aidd_fv/commands/tui_layout.py`
  - `src/aidd_fv/commands/tui_app.py`
  - `src/aidd_fv/commands/tui_app.tcss`
  - `src/aidd_fv/services/config.py`

### 調査結果

`build_main_layout()` の構造:

```python
yield Header()
with Horizontal():
    yield _ExplorerTree(..., id="tree")
    yield Splitter(..., id="splitter-left")
    yield FileViewPane(..., id="view")
    yield Splitter(..., id="splitter-right")
    with Vertical(id="right"):
        yield GitInfoPanel(..., id="git")
        yield AIChatPanel(..., id="ai")
yield Footer()
```

「右ペイン非表示」の対象:
- `#splitter-right` (左隣の Splitter)
- `#right` (Vertical コンテナ → 中の `#git` `#ai` も自動で消える)

### 関連ファイル
- [tui_layout.py](../../src/aidd_fv/commands/tui_layout.py)
- [tui_app.py](../../src/aidd_fv/commands/tui_app.py)
- [tui_app.tcss](../../src/aidd_fv/commands/tui_app.tcss)

### 結論

`#splitter-right` と `#right` の 2 つを一括で `display=False` にすれば、`view` ペインが残余を吸収して幅 1fr のまま自然に拡張される。

---

## 調査2: 幅管理ロジック (`clamp_widths` / `_max_*_w`)

**実施日時**: 2026-04-26 19:52:00
**目的**: 右ペイン非表示時のサイズ計算が破綻しないか確認する。

### 調査方法
- `services/config.py` の `clamp_widths` / `compute_initial_widths` を読解
- `tui_app.py` の `_max_tree_w` / `_max_right_w` / `on_mount` を読解

### 調査結果

#### 現状の挙動
- `_max_tree_w()` は `terminal_w - MIN_VIEW_WIDTH - right_w` を返す
- `_max_right_w()` は `terminal_w - MIN_VIEW_WIDTH - tree_w` を返す
- 右ペイン非表示時 `right.size.width == 0` になるため、`_max_tree_w` が大きくなりすぎる

#### 必要な対応
- 右ペイン非表示時は `_max_tree_w()` の計算で `right_w = 0` をそのまま使えば、`tree` の最大幅が `terminal - MIN_VIEW_WIDTH` まで広がるため、ロジック上は破綻しない（むしろ意図通り）。
- ただし `on_splitter_resized` で `right_w = 0` を `AppConfig.right_width` として保存してしまわないよう、「`right_visible == True` の時のみ `right_width` を上書き保存」というガードが必要。

### 結論

幅管理ロジックは大きな書き換え不要。`on_splitter_resized` と `_pending_config` 構築箇所に「右ペイン非表示時は `right_width` を保持」ガードを入れる。

---

## 調査3: Textual Header のカスタマイズ方法

**実施日時**: 2026-04-26 19:53:00
**目的**: Header 右端に Button を配置する実装方針を決める。

### 調査方法
- Textual ドキュメントの Header / HeaderIcon の挙動知識
- 過去の dcs セッション (`.dcs/20260426*`) の構造確認

### 調査結果

Textual `Header` の構造（要点）:
- 標準 `Header` は内部に `HeaderIcon` (左) / `HeaderTitle` (中央) / `HeaderClock` (右、`show_clock=True` 時) を持つ
- 公式 API ではボタン追加スロットは無い
- カスタマイズ手段:
  1. **`Header` をサブクラス化**して `compose()` をオーバーライドし、内部にボタンを yield する
  2. **独自の `Horizontal` でヘッダーを自作**する
  3. **`Header` の上に重ねる `Container` を `dock: top` で配置**し、その右端にボタンを置く

### 推奨アプローチ

**案 1: `Header` サブクラス化**
- 長所: 既存のヘッダー外観 (タイトル表示) を維持しつつボタンを追加できる
- 短所: Textual 内部実装に依存（Header の `compose()` が将来変わるリスク）

**案 2: 独自ヘッダー**
- 長所: 内部実装に依存しない、自由度が高い
- 短所: タイトル表示など Header の既存機能を再実装する必要

**判断**: PRD では **案 1（Header サブクラス）** を第一候補とし、Textual バージョンの API 互換性に問題があれば案 2 へフォールバック。

### 関連ファイル
- [tui_layout.py](../../src/aidd_fv/commands/tui_layout.py) (Header をここで yield)

### 結論

`aidd_fv/commands/widgets/app_header.py` を新設し、`AppHeader(Header)` を実装。
`compose()` で右側に `Button(id="toggle-right", classes="header-toggle")` を `dock: right` で配置。
クリックで `App.action_toggle_right_pane()` を呼ぶか、`Button.Pressed` イベントを App 側で受ける。

---

## 調査4: 設定スキーマの後方互換性戦略

**実施日時**: 2026-04-26 19:53:30
**目的**: `right_visible` フィールド追加時のスキーマ version をどう扱うかを決める。

### 調査方法
- `services/config.py` の `load_config` / `save_config` を読解
- 既存 `CURRENT_VERSION = 1` の扱いを確認

### 調査結果

`load_config` は以下のロジック:
- `version != CURRENT_VERSION` → `_DEFAULT_CONFIG` + warnings
- `panes.tree_width` / `panes.right_width` のいずれか欠落 → `_WARN_SCHEMA_INVALID`

→ 単純に `panes.right_visible` を必須キーにすると、既存 `config.yaml` がスキーマ不正扱いになって幅情報も失われる。

### 推奨アプローチ

**追加キーは optional 扱いとする**:
- `panes.right_visible` の有無を `panes.get("right_visible", True)` で判定
- 型チェックで bool 厳格チェック (`isinstance(v, bool)`)
- 不正な型なら警告を出して既定値 `True` 採用
- `version` は据え置き (CURRENT_VERSION = 1)

**既存テストへの影響**:
- 既存の `config.yaml` フィクスチャに `right_visible` キーが無くても動作する保証が必要
- 新規テストとして `right_visible: false` 含むケース、欠落ケース、型不正ケースを追加

### 結論

version は据え置き、`right_visible` は optional 扱いにすることで、既存ユーザーの設定を壊さずにフィールド追加できる。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**:
  - 既存レイアウト構造 (`#right` / `#splitter-right`) はトグル対象を id で特定できるよう既に整っている
  - 幅計算ロジックは右ペイン非表示時もそのまま動作する（`right_w = 0` で OK）
  - 設定永続化のスキーマ拡張も後方互換的に実現可能
  - Textual `Header` の拡張は内部依存があるが、サブクラス化で対応できる前例あり

### リスク

1. **Textual バージョン依存**
   - 内容: `Header.compose()` のオーバーライドが将来の Textual バージョンで動かなくなる可能性
   - 対策: 案 2 (独自ヘッダー) へのフォールバック実装パスを PRD に明記。Textual のバージョン pin を `pyproject.toml` で管理。

2. **AppConfig の dataclass(frozen=True) 拡張**
   - 内容: `frozen=True` の dataclass に新フィールドを追加すると、既存コードでの `AppConfig(...)` 呼び出しが壊れる
   - 対策: `right_visible: bool | None = None` をデフォルト値付きで追加（既存呼び出し互換）。テストで全呼び出し箇所を網羅確認。

3. **状態の保存と読み込みのタイミングミスマッチ**
   - 内容: トグル直後に `terminal` を閉じると 500ms debounce 内のため保存されない
   - 対策: 既存の `on_unmount` 内 `_flush_save()` で吸収済み（同じパターン）

### 推奨アプローチ

1. `AppConfig` に `right_visible: bool | None = None` を追加（フィールド最後尾）
2. `load_config` を後方互換的に拡張（`right_visible` キーは optional）
3. `app_header.py` に `AppHeader(Header)` サブクラスを新設
4. `tui_layout.py` で `Header` を `AppHeader` に置換
5. `tui_app.py` に `action_toggle_right_pane()` と `Ctrl+B` バインディングを追加
6. `tui_app.py` の `on_mount` で `cfg.right_visible == False` 時に右ペインを初期非表示にする
7. ユニットテスト + Textual Pilot による E2E テストを追加

---

*調査結果は時系列順に記録されています。*
