---
id: "005"
title: "E2E テストとドキュメント更新"
status: done
priority: 3
dependencies: ["004"]
estimated_complexity: medium
---

# Task: E2E テストとドキュメント更新

## Goal

ユーザーシナリオ全体を Textual Pilot で E2E 検証し、README と `docs/dev/context.md` に新しいショートカットと右ペイン制御フローを追記する。

## Test Strategy

E2E シナリオ（`tests/test_tui_app_toggle.py` または既存 pane size テストファイルへ追加）:

- [ ] **シナリオ1**: アプリ起動 → 右ペインが表示 → Header の `#toggle-right` をクリック → `#right.display==False`、view が拡張、ボタンラベル `"◀"`
- [ ] **シナリオ2**: 起動 → `Ctrl+B` → 非表示 → `Ctrl+B` → 再表示、初期幅で復元
- [ ] **シナリオ3**: 起動 → splitter ドラッグで右ペインを 30 桁に → 閉じる → 開く → 30 桁で復元
- [ ] **シナリオ4**: 閉じた状態で正常終了（save flush）→ 再起動して右ペインが非表示で起動
- [ ] **シナリオ5**: AIChatPanel の Input にフォーカス → `Ctrl+B` 押下 → クラッシュなし、トグル発動、フォーカス退避
- [ ] **シナリオ6**: 既存 `config.yaml`（`right_visible` キー無し）で起動 → 警告なし、右ペイン表示

## Documentation Updates

- [ ] `README.md`: ショートカット一覧に `Ctrl+B: 右ペイン開閉` を追記（既存セクションがあれば追加、なければ「TUI Shortcuts」節を新設）
- [ ] `docs/dev/context.md`: 「TUI レイアウト」相当の節に右ペイン制御フローと `AppHeader` の存在を追記

## Implementation Notes

- 参照すべき既存コード:
  - `tests/test_tui_app_pane_size.py` の Pilot fixture と既存シナリオ
  - `tests/conftest.py` の `tmp_path` / `config.yaml` 配置パターン
- 実装のヒント:
  - シナリオ4 の再起動シミュレーションは「`save_config` が flush された YAML を別の `TuiApp` インスタンスで再ロード」する形でテスト
  - シナリオ5 はフォーカス確認に `app.focused is None or app.focused not in right_pane.ancestors_with_self` で検証
  - debounce 待機には `await pilot.pause(0.6)` のような明示的待機を使用
- 注意事項:
  - パフォーマンス基準（トグル後 100ms 以内で視覚反映）は Pilot で正確に測れないため、シナリオ実行が `pilot.pause(0.5)` 以内に完了することを以て代用
  - Textual バージョンによる Header.compose の挙動差はシナリオ1の Button click 動作で間接的に検証

## Files

- テスト: `tests/test_tui_app_toggle.py`（新規）または既存ファイルへの追加
- 変更: `README.md`
- 変更: `docs/dev/context.md`
