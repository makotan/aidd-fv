"""Search service: file-name and grep search across the project.

🔵 Intent: view ペイン選択テキストからプロジェクト全体検索 (PRD F2/F4) を提供する
最上位サービス。本ファイルは段階的に拡張される (001: 可用性検出のみ → 後続で
データモデルと検索ロジックを追加)。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pathspec


# 🔵 Intent: PRD §5.2 検索クエリの不変値オブジェクト。UI/サービス間の唯一の入力契約。
@dataclass(frozen=True)
class SearchQuery:
    """🔵 検索クエリの不変値オブジェクト (PRD §5.2)。

    keyword:       strip 後のキーワード
    root:          プロジェクトルート絶対パス
    max_files:     PRD F6 ファイル名検索ヒット上限
    max_matches:   PRD F6 grep ヒット上限
    context_lines: PRD F4 grep 前後コンテキスト行数
    """

    keyword: str
    root: Path
    max_files: int = 50
    max_matches: int = 100
    context_lines: int = 2


# 🔵 Intent: PRD §5.2 ファイル名一致ヒットの不変値オブジェクト。
@dataclass(frozen=True)
class FileNameHit:
    """🔵 ファイル名検索のヒット (root 相対パス)。frozen=True かつ Path は hashable。"""

    path: Path


# 🔵 Intent: PRD §5.2 grep 一致ヒットの不変値オブジェクト。
#   before/after は tuple で持ち、frozen=True と hashable を両立する。
@dataclass(frozen=True)
class GrepHit:
    """🔵 grep ヒット 1 件 (PRD §5.2)。

    path:    root 相対パス
    line:    1-based 行番号
    before:  最大 context_lines 行の前文脈 (tuple)
    matched: ヒット行
    after:   最大 context_lines 行の後文脈 (tuple)
    """

    path: Path
    line: int
    before: tuple[str, ...]
    matched: str
    after: tuple[str, ...]


# 🔵 Intent: PRD §5.2 検索結果ルート。query / hits / truncated / error をまとめる。
@dataclass(frozen=True)
class SearchResult:
    """🔵 検索結果の不変値オブジェクト (PRD §5.2)。

    query:               入力クエリ (再現性のため保持)
    file_name_hits:      ファイル名ヒット列 (tuple)
    grep_hits:           grep ヒット列 (tuple)
    file_name_truncated: ファイル名上限超過時 True (UI で +N more 表示)
    grep_truncated:      grep 上限超過時 True
    error:               ripgrep 未導入等のエラーメッセージ (None=正常)
    """

    query: SearchQuery
    file_name_hits: tuple[FileNameHit, ...]
    grep_hits: tuple[GrepHit, ...]
    file_name_truncated: bool
    grep_truncated: bool
    error: str | None = None


def is_ripgrep_available() -> bool:
    # 🔵 Intent: PRD F4 - rg未導入時はUI誘導するため可用性を判定。
    """Return True if `rg` is resolvable on PATH.

    `shutil.which` のみを使い、サブプロセス起動はしない。バージョン要件は
    課さず、存在チェックに限定する。
    """
    return shutil.which("rg") is not None


# 🔵 Intent: PRD F2 - .gitignore 準拠でディスク走査するため、root直下の
# .gitignore のみを読み込み pathspec.PathSpec に変換する。階層gitignoreは
# 本タスクの対象外（後続タスクで必要なら拡張）。
def _build_gitignore_spec(root: Path) -> pathspec.PathSpec:
    """root 直下の `.gitignore` から PathSpec を構築する。

    `.gitignore` が存在しない / 読み取り失敗 / 空 の場合は空 spec を返す。
    """
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return pathspec.PathSpec.from_lines("gitwildmatch", [])
    try:
        lines = gitignore.read_text(encoding="utf-8").splitlines()
    except OSError:
        # 🔵 読めない .gitignore は無視 (全ファイル走査にフォールバック)
        return pathspec.PathSpec.from_lines("gitwildmatch", [])
    return pathspec.PathSpec.from_lines("gitwildmatch", lines)


# 🔵 Intent: PRD F2 - os.walk で root 配下を列挙する。.git/ は常に除外、
# .gitignore マッチディレクトリは枝刈りする。pathspec の match_file は
# POSIX-style 相対パスを期待するため as_posix() で渡す。
def _walk_files(root: Path, spec: pathspec.PathSpec) -> Iterator[Path]:
    """root 配下のファイル絶対パスを yield する (`.git/` と ignore 該当を除く)。"""
    for dirpath, dirnames, filenames in os.walk(root):
        # 🔵 dirnames を in-place 書き換えして descend を制御
        pruned: list[str] = []
        for d in dirnames:
            if d == ".git":
                continue  # 🔵 .git/ は常に除外
            abs_dir = Path(dirpath) / d
            try:
                rel_dir = abs_dir.relative_to(root)
            except ValueError:
                continue
            # 🔵 ディレクトリは末尾 "/" 付きで照合 (gitwildmatch慣習)
            rel_posix = rel_dir.as_posix() + "/"
            if spec.match_file(rel_posix):
                continue
            pruned.append(d)
        dirnames[:] = pruned

        for fname in filenames:
            abs_path = Path(dirpath) / fname
            try:
                rel = abs_path.relative_to(root)
            except ValueError:
                continue
            if spec.match_file(rel.as_posix()):
                continue
            yield abs_path


def _collect_file_name_hits_sync(
    root: Path, keyword: str, max_files: int
) -> tuple[list[FileNameHit], bool]:
    """同期版ファイル名検索本体 (asyncio.to_thread から呼ぶ)。

    `max_files+1` 件目を見つけた時点で打ち切り、truncated=True を返す。
    """
    needle = keyword.casefold()
    spec = _build_gitignore_spec(root)
    hits: list[FileNameHit] = []
    truncated = False
    for abs_path in _walk_files(root, spec):
        if needle not in abs_path.name.casefold():
            continue
        if len(hits) >= max_files:
            # 🔵 max_files+1 件目に到達 → 打ち切り
            truncated = True
            break
        hits.append(FileNameHit(path=abs_path.relative_to(root)))
    return hits, truncated


# 🔵 Intent: PRD F2 / F6 - .gitignore 準拠ファイル名検索の公開API。
# UI スレッドをブロックしないよう asyncio.to_thread でディスク走査を分離。
async def search_file_names(
    *,
    root: Path,
    keyword: str,
    max_files: int = 50,
) -> tuple[tuple[FileNameHit, ...], bool]:
    """`.gitignore` 準拠でファイル名検索を行う。

    重い `pathspec` 評価とディスク走査は `asyncio.to_thread` で別スレッド実行。
    `asyncio.CancelledError` をそのまま伝播させる (途中ファイル列挙でも止まる)。
    """
    hits, truncated = await asyncio.to_thread(
        _collect_file_name_hits_sync, root, keyword, max_files
    )
    return tuple(hits), truncated


# 🔵 Intent: PRD F4 - ripgrep の JSON stream を file 単位でバッファリングする。
# match 受信時には before の確定 line だけ抽出し、after は後続 context を集約する。
@dataclass
class _FileBuffer:
    """ripgrep `--json` stream を file 単位で集約する作業バッファ。

    matches:  受信した match の (line_number, matched_text)
    contexts: 受信した context の {line_number: text}
    path:     ripgrep が報告した絶対パス
    """

    path: Path
    matches: list[tuple[int, str]] = field(default_factory=list)
    contexts: dict[int, str] = field(default_factory=dict)


# 🔵 Intent: PRD F4 - matched/before/after を _FileBuffer から GrepHit に組み立てる。
def _build_hits_from_buffer(
    buf: _FileBuffer, root: Path, context_lines: int
) -> list[GrepHit]:
    """1 ファイル分の match を GrepHit list に変換する。

    ripgrep の context 出力を line_number で引き当てて before/after を構築する。
    matched と同一 line に context が来る事はない (rg は match 行を context にしない)。
    """
    try:
        rel = buf.path.relative_to(root)
    except ValueError:
        # 🟡 root と異なる drive / 想定外パス: 絶対パスで返す
        rel = buf.path
    hits: list[GrepHit] = []
    for line_no, matched in buf.matches:
        before: list[str] = []
        for offset in range(context_lines, 0, -1):
            text = buf.contexts.get(line_no - offset)
            if text is not None:
                before.append(text)
        after: list[str] = []
        for offset in range(1, context_lines + 1):
            text = buf.contexts.get(line_no + offset)
            if text is not None:
                after.append(text)
        hits.append(
            GrepHit(
                path=rel,
                line=line_no,
                before=tuple(before),
                matched=matched,
                after=tuple(after),
            )
        )
    return hits


# 🔵 Intent: PRD F4 - ripgrep の lines.text フィールドから末尾改行を取り除く。
def _strip_trailing_newline(text: str) -> str:
    r"""ripgrep `lines.text` は改行を含む。表示用に末尾の \n / \r\n を除去する。"""
    if text.endswith("\r\n"):
        return text[:-2]
    if text.endswith("\n"):
        return text[:-1]
    return text


# 🔵 Intent: PRD F4 - ripgrep の subprocess を必ず後始末する。
async def _kill_process(process: asyncio.subprocess.Process) -> None:
    """生きているプロセスを kill して wait する (idempotent)。"""
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            # 🟢 すでに終了している
            return
        try:
            await process.wait()
        except Exception:
            # 🟡 二重 wait など; テストで握り潰しても安全
            return


# 🔵 Intent: PRD F4 - ripgrep を起動し JSON stream を読みながら hits を組み立てる。
# UI のキャンセル/上限到達/プロセス自然終了のいずれでも process を必ず kill+wait する。
async def search_grep(
    *,
    root: Path,
    keyword: str,
    max_matches: int = 100,
    context_lines: int = 2,
) -> tuple[tuple[GrepHit, ...], bool]:
    """ripgrep を起動して JSON stream をパースし grep ヒットを返す (PRD F4)。

    引数:
        root:          走査ルート (絶対パス想定)
        keyword:       検索キーワード (`-F` で fixed-string)
        max_matches:   トータルヒット上限 (PRD F6)。超過で truncated=True
        context_lines: 前後コンテキスト行数 (PRD F4 既定 2)

    戻り値: (hits tuple, truncated)。

    例外:
        FileNotFoundError:  rg バイナリ未導入時に伝播
        asyncio.CancelledError: 受信時 process.kill() 後に再 raise
    """
    # 🔵 ファイルあたり上限は max_matches+1 で十分 (トータル上限到達検知のため)
    per_file_cap = max_matches + 1
    cmd = [
        "rg",
        "--json",
        "-F",
        "--no-heading",
        "--line-number",
        "--context",
        str(context_lines),
        "--max-count",
        str(per_file_cap),
        keyword,
        str(root),
    ]

    # 🔵 引数配列で渡し shell を介さない (コマンドインジェクション不可)
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    buffers: dict[str, _FileBuffer] = {}
    hits: list[GrepHit] = []
    truncated = False

    try:
        assert process.stdout is not None
        while True:
            try:
                line = await process.stdout.readline()
            except asyncio.CancelledError:
                # 🔵 PRD F4 - キャンセル受信時はプロセスを kill して再 raise
                await _kill_process(process)
                raise
            if not line:
                break
            try:
                event = json.loads(line.decode("utf-8", errors="replace"))
            except (json.JSONDecodeError, ValueError):
                # 🔵 不正な JSON 行は無視して走査続行
                continue
            etype = event.get("type")
            data = event.get("data") or {}
            if etype == "begin":
                path_text = (data.get("path") or {}).get("text")
                if isinstance(path_text, str):
                    buffers[path_text] = _FileBuffer(path=Path(path_text))
            elif etype == "match":
                path_text = (data.get("path") or {}).get("text")
                line_no = data.get("line_number")
                lines_text = (data.get("lines") or {}).get("text")
                if (
                    not isinstance(path_text, str)
                    or not isinstance(line_no, int)
                    or not isinstance(lines_text, str)
                ):
                    continue
                buf = buffers.setdefault(path_text, _FileBuffer(path=Path(path_text)))
                buf.matches.append((line_no, _strip_trailing_newline(lines_text)))
            elif etype == "context":
                path_text = (data.get("path") or {}).get("text")
                line_no = data.get("line_number")
                lines_text = (data.get("lines") or {}).get("text")
                if (
                    not isinstance(path_text, str)
                    or not isinstance(line_no, int)
                    or not isinstance(lines_text, str)
                ):
                    continue
                buf = buffers.setdefault(path_text, _FileBuffer(path=Path(path_text)))
                buf.contexts[line_no] = _strip_trailing_newline(lines_text)
            elif etype == "end":
                path_text = (data.get("path") or {}).get("text")
                if not isinstance(path_text, str):
                    continue
                buf = buffers.pop(path_text, None)
                if buf is None:
                    continue
                file_hits = _build_hits_from_buffer(buf, root, context_lines)
                for h in file_hits:
                    if len(hits) >= max_matches:
                        # 🔵 max_matches+1 個目を見つけた → 打ち切り
                        truncated = True
                        await _kill_process(process)
                        return tuple(hits), truncated
                    hits.append(h)
            # 🟢 type=summary など他は無視
    except asyncio.CancelledError:
        await _kill_process(process)
        raise
    finally:
        await _kill_process(process)

    return tuple(hits), truncated


# 🔵 Intent: PRD F4 - rg 未導入時の UI 誘導文言。OS別インストール手順を 1 行に集約。
_RG_MISSING_MESSAGE = (
    "ripgrep が見つかりません。インストール: macOS=`brew install ripgrep`, "
    "Linux=`apt install ripgrep` or `dnf install ripgrep`, "
    "Windows=`winget install BurntSushi.ripgrep.MSVC`"
)


class SearchService:
    """🔵 PRD §5.2 - ファイル名検索 + grep を集約する唯一の公開 API。

    state は ``_root`` のみ持ち、`search()` 1 回ごとに必要関数を呼ぶ。テスト
    では ``aidd_fv.services.search_service`` モジュール属性
    (``is_ripgrep_available`` / ``search_file_names`` / ``search_grep``)
    を monkeypatch することで容易に差し替えられる。
    """

    def __init__(self, root: Path) -> None:
        # 🔵 Intent: PRD §5.2 - 検索ルートのみを保持する不変サービス。
        self._root = root

    # 🔵 Intent: PRD §5.2 - 可用性判定はモジュール関数に委譲し、
    # monkeypatch で差し替えられるようにする (self 経由でモジュール属性を参照)。
    def is_ripgrep_available(self) -> bool:
        """``shutil.which("rg")`` ベースの可用性判定 (モジュール関数を委譲)。"""
        # 🔵 module 属性経由で参照 → テストの monkeypatch が確実に効く
        import sys

        module = sys.modules[__name__]
        return bool(module.is_ripgrep_available())

    # 🔵 Intent: PRD §5.2 - 集約検索の唯一エントリポイント。rg 有無で分岐し、
    # rg ある場合は asyncio.gather で 2 検索を並列実行する。
    async def search(self, query: SearchQuery) -> SearchResult:
        """ファイル名検索と grep 検索を実行し ``SearchResult`` を返す。

        - rg 未導入時: ``search_file_names`` のみ実行し、``grep_hits=()`` /
          ``error=_RG_MISSING_MESSAGE`` で結果を組み立てる。
        - rg 利用可: ``asyncio.gather`` で双方を並列実行 (``return_exceptions``
          は既定 ``False``)。一方が ``CancelledError`` を出すと他方も cancel
          されてから ``CancelledError`` が伝播する。
        """
        import sys

        module = sys.modules[__name__]

        if not module.is_ripgrep_available():
            # 🔵 rg 未導入経路: ファイル名検索のみ実行し、エラーメッセージを詰める
            file_name_hits, fn_truncated = await module.search_file_names(
                root=query.root,
                keyword=query.keyword,
                max_files=query.max_files,
            )
            return SearchResult(
                query=query,
                file_name_hits=file_name_hits,
                grep_hits=(),
                file_name_truncated=fn_truncated,
                grep_truncated=False,
                error=_RG_MISSING_MESSAGE,
            )

        # 🔵 rg 利用可: 双方を並列実行。CancelledError は伝播 (既定挙動)。
        (file_name_result, grep_result) = await asyncio.gather(
            module.search_file_names(
                root=query.root,
                keyword=query.keyword,
                max_files=query.max_files,
            ),
            module.search_grep(
                root=query.root,
                keyword=query.keyword,
                max_matches=query.max_matches,
                context_lines=query.context_lines,
            ),
        )
        file_name_hits, fn_truncated = file_name_result
        grep_hits, grep_truncated = grep_result
        return SearchResult(
            query=query,
            file_name_hits=file_name_hits,
            grep_hits=grep_hits,
            file_name_truncated=fn_truncated,
            grep_truncated=grep_truncated,
            error=None,
        )
