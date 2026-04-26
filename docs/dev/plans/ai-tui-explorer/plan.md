# Plan: ai-tui-explorer

`agent-tsumiki tui` サブコマンドとして、Textual + hermes-agent ベースの AI 付き TUI ファイルエクスプローラを実装する。

## Requirements Summary

ターミナル上の単一画面で「ディレクトリツリー / ファイルビュー / git 状態 / diff / AI チャット」を提供し、IDE を起動しないレビュー・調査用途を満たす。MVP は読み取り中心 + 簡易編集 + AI プリセット 3 種に絞り、git 書込・LSP・複数タブ・プラグイン・AI 自動適用は v2 以降に分離。

詳細:
- [requirements.md](requirements.md) — EARS 形式の機能/非機能/制約（FR-001〜FR-406, NFR-001〜NFR-402, CON-001〜CON-010）
- [user-stories.md](user-stories.md) — 3 ペルソナ・5 エピック・US-001〜US-018（MoSCoW）
- [acceptance-criteria.md](acceptance-criteria.md) — Given/When/Then の AC-001〜AC-027 + 横断的基準

参考: [PRD](../../../../.dcs/20260426115421_ai_tui_explorer/prd.md)

### 主要決定事項（Phase 1 ヒアリング）

- **AI プロバイダー**: hermes-agent のデフォルト解決ロジックに完全準拠。`--model` で `provider/name` 指定、対応する API キー環境変数が無ければ AI 機能のみ無効化。
- **テスト深度**: CLI スモーク + services 純関数ユニット + Textual `App.run_test()`（Pilot）による主要 UI フロー自動テスト。
- **文字コード**: UTF-8 固定、改行は読み込み時のものを保持（`newline=""`）。非 UTF-8 はバイナリ扱いでスキップ。
- **AI 会話履歴**: 1 セッション中はターン履歴を保持（hermes-agent 内部状態）。プロセス終了で消失、永続化なし。

## Design Overview

### モジュール構成

```
src/agent_tsumiki/
├── cli.py                              # 既存。app.add_typer(tui_app, name="tui") を追加
├── commands/
│   ├── __init__.py
│   ├── tui.py                          # Typer サブコマンド定義
│   ├── tui_app.py                      # Textual TuiApp 本体
│   ├── tui_app.tcss                    # CSS（最小）
│   └── widgets/
│       ├── __init__.py
│       ├── git_info_panel.py           # branch + status -s
│       ├── file_view_pane.py           # TabbedContent(View/Diff)
│       ├── ai_chat_panel.py            # RichLog + Input + @work
│       └── ai_command_palette.py       # ModalScreen で 3 プリセット
└── services/
    ├── __init__.py
    ├── git_info.py                     # subprocess ラッパ（読み取り専用）
    ├── file_io.py                      # UTF-8 / 2MB 制限 / $EDITOR argv
    └── ai_agent.py                     # hermes-agent 強制パラメータラッパ + Protocol
```

### インターフェースファースト方針

- `services/*` は Python `Protocol` で契約を切り、UI は Protocol 越しに依存（テストで fake / mock を注入）
- hermes-agent の強制パラメータ（`save_trajectories=False`, `disabled_toolsets=("terminal",)`, `skip_memory=True`, `skip_context_files=True`）は `services/ai_agent.py` に定数化、コンストラクタで上書き不可
- 例外型を明示（`NotAGitRepoError`, `FileTooLargeError`, `BinaryFileError`, `EditorLaunchError`, `AIUnavailableError`, `AICallError`）し、UI 層でキャッチして RichLog / Footer 領域に表示
- Worker は `AIChatPanel._call_agent_worker` 必須、`GitInfoPanel.refresh_status` / `FileViewPane.show_diff` は遅延の可能性に応じて適用判断

### データフロー（要約）

1. **起動**: `tui()` → `create_ai_agent(model, enabled=not no_ai)` → `TuiApp(root_path, agent, show_hidden).run()`
2. **ファイル選択**: `DirectoryTree.FileSelected` → `FileViewPane.load_file()` → `fio.read_text()`（2MB / 非 UTF-8 ガード）
3. **保存**: `Ctrl+S` → `FileViewPane.save()` → `fio.write_text(path, content, newline)` → `GitInfoPanel.refresh_status()`
4. **Diff**: タブ切替 → `git.is_git_repo` チェック → `git.get_diff()` → `Syntax(diff)` 表示
5. **AI 質問**: Input submit → `@work(thread=True)` → `agent.chat(text, file_context, diff_context)` → `call_from_thread(append_ai)`
6. **外部エディタ**: `e` → `with self.suspend(): fio.launch_editor(path)` → `FileViewPane.reload()`

## Task Dependency Graph

```
TASK-001 (deps & scaffolding)
   ├──> TASK-002 (services/git_info)
   ├──> TASK-003 (services/file_io)
   └──> TASK-004 (services/ai_agent)
                          │
                          ▼
TASK-002, TASK-003, TASK-004 ──> TASK-005 (commands/tui + cli registration)
                                       │
                                       ▼
                                  TASK-006 (TuiApp skeleton + layout)
                                       │
                                       ▼
                                  TASK-007 (DirectoryTree integration)
                                       │
                                       ▼
                       TASK-003 ──> TASK-008 (FileViewPane: View tab)
                                       │
                       TASK-002 ──┬──> TASK-009 (FileViewPane: Diff tab + GitInfoPanel)
                                  │
                       TASK-004 ──┴──> TASK-010 (AIChatPanel)
                                              │
                                              ▼
                                        TASK-011 (AICommandPalette)

TASK-008 ──> TASK-012 (External editor launch)

TASK-005..TASK-012 ──> TASK-013 (Scope guard tests + README)
TASK-008..TASK-012 ──> TASK-014 (E2E smoke + perf)
```

実装順序の推奨: 001 → 002/003/004（並列可）→ 005 → 006 → 007 → 008 → 009/010（並列可）→ 011/012（並列可）→ 013/014（並列可）

### マイルストーン

| マイルストーン | 完了条件 | 対応タスク |
|--------------|---------|----------|
| M1: スケルトン起動 | `agent-tsumiki tui` が空レイアウトで起動・終了できる | 001-006 |
| M2: ファイル閲覧 + git 情報 | View / Diff / GitInfoPanel が動作 | 007-009 |
| M3: AI 連携 | AIChatPanel + プリセット 3 種が動作 | 010-012 |
| M4: v1 リリース候補 | スコープ静的検査・E2E スモーク・perf・README 完了 | 013-014 |

## Cross-Plan Dependencies

なし（agent-tsumiki 内で完結する追加機能）。既存 `cli.py` の `hello` コマンドには影響を与えない。

## Open Questions

設計時の 🔴 は 0 件。実装時に再評価する 🟡 推測:

- `GitInfoPanel.refresh_status` を `@work(thread=True)` 化するか（大規模リポ対応）
- `language_hint` の拡張子マップ初期セット
- AI 「diff説明」プリセットでの diff サイズ切り詰め基準
