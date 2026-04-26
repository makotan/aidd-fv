---
id: 005
name: verify
status: done
complexity: low
depends_on: [001, 002, 003, 004]
affects:
  - uv.lock  # uv sync により再生成
---

# 005: ビルド・テスト・残存チェックによる検証

## ゴール

リネーム後のプロジェクトが正しく動作することを確認する。残存する旧名表記がないこと、CLI が新名で起動できること、全テストが通ることを保証する。

## 検証手順

### 1. 依存関係の再同期

```bash
cd "$(git rev-parse --show-toplevel)"
uv sync
```

- 期待: 成功。`uv.lock` が新プロジェクト名で更新される
- 期待: `aidd-fv` という名前のスクリプトが `.venv/bin/` に配置される

### 2. CLI 起動確認

```bash
uv run aidd-fv --help
uv run aidd-fv hello
```

- 期待: ヘルプ出力に `aidd-fv` と表示される
- 期待: `hello` サブコマンド（既存）が成功する

### 3. テスト実行

```bash
uv run pytest
```

- 期待: 全テストがパス（perf マーカー付きを除く既存テスト全件）

### 4. Lint・フォーマット

```bash
uv run ruff check .
uv run ruff format --check .
```

- 期待: エラー・差分なし

### 5. 残存チェック（grep）

```bash
# src/, tests/, README.md, CLAUDE.md, docs/dev/context.md, pyproject.toml
grep -rn "agent[_-]tsumiki" \
  --include="*.py" --include="*.toml" --include="*.md" --include="*.tcss" \
  src tests README.md CLAUDE.md docs/dev/context.md pyproject.toml \
  2>/dev/null
```

- 期待: 0 件
- 例外: `.dcs/`, `docs/dev/plans/` 配下は対象外（過去スナップショット）
- 例外: `uv.lock` は `uv sync` で再生成されるため気にしない

### 6. 旧パッケージディレクトリの不在確認

```bash
test ! -d src/agent_tsumiki && echo "OK: removed"
test -d src/aidd_fv && echo "OK: present"
```

## 失敗時のロールバック

- このリネームは git で追跡されているため、問題があれば `git restore .` および `git clean -fd src/aidd_fv` で戻せる
- ただし `uv.lock` 再生成後にロールバックする場合は `uv.lock` も `git restore` 対象に含めること

## 信号機

- 🔵 検証手順: ビルド・テスト・lint の標準的な確認
