---
id: "009"
title: "FileViewPane を AnnotatedTextArea へ統合"
status: done
priority: 2
dependencies: ["006", "007", "008"]
estimated_complexity: medium
---

# Task: FileViewPane を AnnotatedTextArea へ統合

## Goal

`commands/widgets/file_view_pane.py` を `AnnotatedTextArea` 利用に切替え、`load_file` /
`save` / `reload` の各経路で `git_info.get_changed_lines` を呼んで `AnnotatedTextArea.changed_lines`
に反映する。既存の dirty 管理・Diff タブ・キーバインドは完全保持する。

## Interfaces

```python
# commands/widgets/file_view_pane.py 差分

# import 追加
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea  # 🔵 PRD §5.1
from aidd_fv.services.git_info import ChangeKind, get_changed_lines         # 🔵 PRD §5.3


class FileViewPane(Widget):
    # ...

    def compose(self) -> ComposeResult:                              # 🔵 PRD FR-6
        with TabbedContent(initial="view-tab", id="tabs"):
            with TabPane("View", id="view-tab"):
                yield AnnotatedTextArea(                             # ★ TextArea から差替
                    "", id="text-area", read_only=False
                )
            with TabPane("Diff", id="diff-tab"):
                yield Static("(diff placeholder)", id="diff-static")

    def load_file(self, path: Path) -> None:                         # 🔵 既存ロジックに追記
        # ... 既存の read_text / TextArea 設定 ...
        self._recompute_changed_lines()                              # ★ 末尾に追加

    def save(self) -> None:                                          # 🔵 既存ロジックに追記
        # ... 既存の write_text 成功後 ...
        self._recompute_changed_lines()                              # ★ post Saved の前に追加
        self.post_message(self.Saved())

    def _recompute_changed_lines(self) -> None:                      # 🔵 PRD FR-6 (新規)
        """get_changed_lines を呼び AnnotatedTextArea.changed_lines を更新する。

        - _current_path が None / FileTooLarge / Binary → 空辞書を反映
        - 例外時は空辞書を反映 (UI を壊さない / NFR-004)
        - 大ファイル (FileTooLarge / Binary) のときは PRD NFR-003 でマーカー無効
        """
        text_area = self.query_one("#text-area", AnnotatedTextArea)
        if self._current_path is None or self._loaded is None:
            text_area.changed_lines = {}
            return
        try:
            result: dict[int, ChangeKind] = get_changed_lines(
                self._cwd, self._current_path
            )
        except Exception:
            result = {}
        text_area.changed_lines = result

    def reload(self) -> None:                                        # 🔵 既存
        # 既存の load_file 経由で OK (load_file が _recompute を呼ぶ)
        if self._current_path is not None:
            self.load_file(self._current_path)
```

> 信号機: 🔵 全要素 PRD FR-6 で明示

## Test Strategy

- [ ] 既存の `test_file_view_pane.py` 全 pass (回帰: dirty / save / Diff タブ動作維持)
- [ ] git 管理下のファイルを `load_file` した際、`text_area.changed_lines` が
      `get_changed_lines` の結果と一致する
- [ ] 非 git ディレクトリ下のファイルを `load_file` → `changed_lines == {}` (例外無し)
- [ ] 大ファイル (FileTooLarge) を読み込み試行 → `changed_lines == {}`、UI に
      "(File too large)" メッセージが出る (既存挙動維持)
- [ ] バイナリファイル → `changed_lines == {}`、"(Binary file)" メッセージ
- [ ] ファイルを編集して dirty=True 状態でも `changed_lines` は load 時の値を維持
      (PRD FR-6 受入基準: 「編集中の changed_lines は load 時のスナップショット」)
- [ ] `save()` 成功後に `_recompute_changed_lines` が呼ばれ、HEAD と一致した行は
      マーカーから消える
- [ ] `save()` 失敗 (write_text 例外) → `changed_lines` は更新されない (Saved も発火しない)
- [ ] ファイル選択から View タブ描画まで 100ms 以内 (NFR-001 維持。手動計測で十分)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/file_view_pane.py:97-219` (改修対象すべて)
  - `src/aidd_fv/services/git_info.py` (タスク 006 で追加した `get_changed_lines`)
- 実装のヒント:
  - `query_one("#text-area", AnnotatedTextArea)` で型を `AnnotatedTextArea` に絞る
  - load_file の途中フォールバック (FileTooLargeError / BinaryFileError) でも
    `_current_path` は更新済みなので、`_recompute_changed_lines` を末尾で 1 回呼ぶだけで OK
    (関数内で `_loaded is None` なら空辞書を返すガードがあるため)
- 注意事項:
  - タスク 001 で `_TEXTAREA_SUPPORTED_LANGUAGES` を削除済みのはずなので、本タスクで
    残骸を再度確認・削除する
  - Saved メッセージの発火タイミングは既存どおり `_recompute_changed_lines` の **後**
    にすること (親側で git status 再取得→ tree refresh も走るため、
    マーカーが先に揃っている方が一貫する)

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/widgets/file_view_pane.py`
- テスト: `tests/test_file_view_pane.py` (新規ケース追加 + 既存ケースの回帰)
