"""Config service: AppConfig dataclass, width helpers, and YAML I/O.

🔵 タスク002 (002-config-types-and-width-helpers.md) のインターフェース仕様に完全準拠。
🔵 タスク003 (003-config-load-save.md): YAML I/O (get/load/save) を追加。
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from aidd_fv.services._config_ai_section import _read_ai_section_raw

# 🔵 PRD §5.3: 各ペインの最小幅 (信号機: 全 🔵 で確定済)
MIN_TREE_WIDTH: int = 15
MIN_VIEW_WIDTH: int = 20
MIN_RIGHT_WIDTH: int = 10

# 🔵 `#git` 最小高さ。Splitter min_width / clamp_heights で使用。
MIN_GIT_HEIGHT: int = 4

# 🔵 clamp_heights が `#git` 最大値計算に用いる AI 領域最小高さ (内部定数)。
#   collapse 機能撤去後も Y 軸 splitter ドラッグ時に AI 表示領域を確保するため残す。
_MIN_AI_HEIGHT_INTERNAL: int = 6

# 🔵 PRD §5.3: tree:view:right のデフォルト比率 (2:4:1)
DEFAULT_RATIO: tuple[int, int, int] = (2, 4, 1)

# 🔵 PRD §5.3: AppConfig スキーマバージョン (将来的なマイグレーション用)
CURRENT_VERSION: int = 1


# 🔵 Intent: AI ローカル LLM 接続設定 (PRD §5.2)。LM Studio / OpenAI 互換 API を想定。
#   api_key は LM Studio ではデフォルト不要なので空文字を許容する。
@dataclass(frozen=True)
class AILocalConfig:
    """🔵 ローカル LLM (OpenAI 互換 API) への接続設定。

    base_url: OpenAI 互換エンドポイント (LM Studio 既定: http://localhost:1234/v1)
    model: 既定モデル名 (実用性は今後再評価)
    api_key: LM Studio はデフォルト不要なので空文字許容
    """

    base_url: str = "http://localhost:1234/v1"
    model: str = "lmstudio-community/Llama-3.2-3B-Instruct"
    api_key: str = ""


# 🔵 Intent: クラウド側 AI プロバイダ設定。今後 provider 種別追加時の拡張ポイント。
@dataclass(frozen=True)
class AICloudConfig:
    """🔵 クラウド AI プロバイダ設定。既存 DEFAULT_MODEL を踏襲。"""

    model: str = "anthropic/claude-sonnet-4"


# 🔵 Intent: AI 機能全体の設定ルート。provider で local/cloud を切り替える。
#   frozen dataclass のデフォルト値に他 frozen dataclass を直接置くのは安全
#   (hashable & immutable)。
@dataclass(frozen=True)
class AIConfig:
    """🔵 AI 機能全体のルート設定。provider で local/cloud を切り替える。"""

    provider: str = "local"
    local: AILocalConfig = AILocalConfig()
    cloud: AICloudConfig = AICloudConfig()


@dataclass(frozen=True)
class AppConfig:
    """🔵 YAML 永続化対象のイミュータブル設定値オブジェクト。

    tree_width / right_width が None の場合は「未保存=初期比率を使う」を意味する。
    🔵 right_visible はタスク001で追加。デフォルト True で後方互換維持。
    🔵 theme はテーマ永続化タスク001で追加。None = Textual 既定テーマを使う。
    🔵 ai は ai-local-llm タスク001で追加。None = AI 機能未設定 (既定挙動)。
    🔵 git_height は Y 軸 splitter ドラッグ後の `#git` 高さを保持する。
        None = 未保存 (1fr 等分にフォールバック)。
    """

    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None
    ai: AIConfig | None = None
    git_height: int | None = None


def compute_initial_widths(
    terminal_width: int,
    ratio: tuple[int, int, int] = DEFAULT_RATIO,
) -> tuple[int, int, int]:
    """🔵 端末幅と比率から (tree, view, right) を返す。下限値クランプ込み。

    アルゴリズム:
      1. floor(W * r / sum(ratio)) で各幅を仮算出
      2. view = W - tree - right で残余を view に充当
      3. tree/right が下限割れ、または view が下限割れなら全下限フォールバック
         (tree=MIN_TREE_WIDTH, right=MIN_RIGHT_WIDTH, view=max(残余, MIN_VIEW_WIDTH))

    保証:
      - 戻り値の各要素は対応する下限値以上
      - 端末幅が下限合計以上なら sum(戻り値) == terminal_width
      - 端末幅が下限合計未満なら下限値を維持し sum(戻り値) > terminal_width となる
    """
    total_ratio = sum(ratio)
    tree = (terminal_width * ratio[0]) // total_ratio
    right = (terminal_width * ratio[2]) // total_ratio
    view = terminal_width - tree - right

    # 🔵 いずれかが下限割れしていれば下限フォールバック
    if tree < MIN_TREE_WIDTH or right < MIN_RIGHT_WIDTH or view < MIN_VIEW_WIDTH:
        tree = MIN_TREE_WIDTH
        right = MIN_RIGHT_WIDTH
        view = max(terminal_width - tree - right, MIN_VIEW_WIDTH)

    return tree, view, right


def clamp_widths(
    tree_w: int,
    right_w: int,
    terminal_width: int,
) -> tuple[int, int]:
    """🔵 tree/right を下限と端末幅制約に対してクランプし (tree, right) を返す。

    保証:
      tree   >= MIN_TREE_WIDTH
      right  >= MIN_RIGHT_WIDTH
      terminal_width - tree - right >= MIN_VIEW_WIDTH (端末幅が下限合計以上の場合)

    アルゴリズム:
      1. max(MIN_*, ...) で下限を保証
      2. tree+right が view 下限を圧迫するなら、right から優先削減 → tree からも削減
      3. それでも下限割れする極端なケース (端末幅 < 下限合計) は下限値ペアを返す
    """
    # Step 1: 下限保証
    tree = max(MIN_TREE_WIDTH, tree_w)
    right = max(MIN_RIGHT_WIDTH, right_w)

    # 🔵 Step 2: 端末幅が下限合計未満なら下限値ペアを返す (view は呼び出し側で判断)
    if terminal_width < MIN_TREE_WIDTH + MIN_VIEW_WIDTH + MIN_RIGHT_WIDTH:
        return MIN_TREE_WIDTH, MIN_RIGHT_WIDTH

    # 🔵 Step 3: view 下限を満たすための上限値
    max_tree_plus_right = terminal_width - MIN_VIEW_WIDTH
    overflow = (tree + right) - max_tree_plus_right

    if overflow <= 0:
        return tree, right

    # 🔵 right から優先削減 (下限まで)
    right_reducible = right - MIN_RIGHT_WIDTH
    right_reduction = min(overflow, right_reducible)
    right -= right_reduction
    overflow -= right_reduction

    # 🔵 残超過は tree から削減 (下限まで)
    if overflow > 0:
        tree_reducible = tree - MIN_TREE_WIDTH
        tree_reduction = min(overflow, tree_reducible)
        tree -= tree_reduction

    return tree, right


def clamp_heights(git_h: int, terminal_h: int) -> int:
    """🔵 git_h を [MIN_GIT_HEIGHT, terminal_h - _MIN_AI_HEIGHT_INTERNAL - 1] に
    クランプする。terminal_h<下限合計+1 なら MIN_GIT_HEIGHT。"""
    if terminal_h < MIN_GIT_HEIGHT + _MIN_AI_HEIGHT_INTERNAL + 1:
        return MIN_GIT_HEIGHT
    return max(MIN_GIT_HEIGHT, min(git_h, terminal_h - _MIN_AI_HEIGHT_INTERNAL - 1))


# ---------------------------------------------------------------------------
# YAML 永続化 (タスク003)
# ---------------------------------------------------------------------------

# 🔵 警告メッセージ固定 (PRD FR-006: grep 可能にする)
_WARN_PARSE_FAILURE: str = "config.yaml 読み込み失敗、既定値で起動"
_WARN_VERSION_MISMATCH: str = "config.yaml version 不一致、既定値で起動"
_WARN_SCHEMA_INVALID: str = "config.yaml スキーマ不正、既定値で起動"
_WARN_VALUE_CLAMPED: str = "config.yaml の値が下限を下回ったためクランプしました"
_WARN_RIGHT_VISIBLE_INVALID: str = "panes.right_visible は bool である必要があります"
# 🔵 タスク002: トップレベル theme が文字列でない場合の警告 (PRD §3.1.3)
_WARN_THEME_INVALID: str = "config.yaml の theme は文字列である必要があります"
# 🔵 ai-local-llm タスク002: ai セクション不正時の警告 (PRD §3.1 FR-03)
_WARN_AI_INVALID: str = "config.yaml の ai セクションが不正、既定値で起動"
# 🔵 panes.git_height の型不正警告 (PRD §5.2 FR-006)。
_WARN_GIT_HEIGHT_INVALID: str = (
    "panes.git_height: 整数以外が指定されました。デフォルトを使用します。"
)

# 🔵 ファイル無し / スキーマ不正時に返す既定 AppConfig (tree_width/right_width 未保存)
_DEFAULT_CONFIG: AppConfig = AppConfig(
    version=CURRENT_VERSION,
    tree_width=None,
    right_width=None,
    right_visible=True,
    theme=None,
)


def get_config_path() -> Path:
    """🔵 XDG Base Directory 仕様に基づく config.yaml の絶対パスを返す。

    優先順:
      1. $XDG_CONFIG_HOME が設定されていればそれをベース
      2. なければ $HOME/.config をベース
    末尾に aidd-fv/config.yaml を append。
    """
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "aidd-fv" / "config.yaml"


def _is_strict_int(value: object) -> bool:
    """🔵 bool を弾く int 厳格判定 (Python の bool は int サブクラスのため)。"""
    return not isinstance(value, bool) and isinstance(value, int)


# 🔵 Intent: タスク001 bool 厳格判定。int(1)/int(0)/str を拒否し True にフォールバック。
def _read_right_visible(panes: dict, warnings: list[str]) -> bool:
    """🔵 panes から right_visible を厳格 bool として読む。

    - キー欠落 → True (後方互換)
    - bool 値 → そのまま採用
    - それ以外 → 警告追加して True
    """
    if "right_visible" not in panes:
        return True
    v = panes["right_visible"]
    if isinstance(v, bool):
        return v
    warnings.append(_WARN_RIGHT_VISIBLE_INVALID)
    return True


# 🔵 Intent: ai-pane-resize-collapse タスク003。panes.git_height を厳格 int で読む。
#   bool は int サブクラスのため _is_strict_int で弾く。
def _read_git_height(panes: dict, warnings: list[str]) -> int | None:
    """🔵 panes から git_height を厳格 int として読む (bool は弾く)。

    - キー欠落 / None        → None (後方互換)
    - _is_strict_int(v)       → 採用
    - それ以外 (bool/str 等)  → None + _WARN_GIT_HEIGHT_INVALID
    """
    if "git_height" not in panes:
        return None
    v = panes["git_height"]
    if v is None:
        return None
    if _is_strict_int(v):
        return v  # type: ignore[no-any-return]
    warnings.append(_WARN_GIT_HEIGHT_INVALID)
    return None


# 🔵 Intent: ai-local-llm タスク002。`ai` セクションを安全にパースし AIConfig を返す。
#   重い分岐ロジックは services._config_ai_section._read_ai_section_raw に切り出して
#   行数を抑え、本関数では dataclass 構築と警告追加に専念する
#   (ai-pane-resize-collapse タスク003 の責務分割)。
def _read_ai_section(data: dict, warnings: list[str]) -> AIConfig | None:
    """🔵 data['ai'] を解釈し AIConfig | None を返す。警告は warnings へ追記。"""
    defaults_local = AILocalConfig()
    defaults_cloud = AICloudConfig()
    defaults_ai = AIConfig()
    result = _read_ai_section_raw(
        data=data,
        default_provider=defaults_ai.provider,
        default_base_url=defaults_local.base_url,
        default_local_model=defaults_local.model,
        default_api_key=defaults_local.api_key,
        default_cloud_model=defaults_cloud.model,
    )
    if not result.present:
        return None
    # 🔵 ai キーが dict 以外だった既存挙動: 警告 + None を返す
    if result.dict_invalid:
        warnings.append(_WARN_AI_INVALID)
        return None
    if result.invalid:
        warnings.append(_WARN_AI_INVALID)
    return AIConfig(
        provider=result.provider,
        local=AILocalConfig(
            base_url=result.base_url,
            model=result.local_model,
            api_key=result.api_key,
        ),
        cloud=AICloudConfig(model=result.cloud_model),
    )


def load_config() -> tuple[AppConfig, list[str]]:
    """🔵 YAML 設定を読み込み (cfg, warnings) を返す。

    挙動:
      ファイル無し           → (デフォルト, [])
      パース失敗             → (デフォルト, [_WARN_PARSE_FAILURE])
      version != 1           → (デフォルト, [_WARN_VERSION_MISMATCH])
      必須キー欠落 / 型不一致 → (デフォルト, [_WARN_SCHEMA_INVALID])
      値が下限割れ           → クランプ済み AppConfig + 警告
    """
    path = get_config_path()
    warnings: list[str] = []

    # 🔵 ファイル無しは警告無しで既定値
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return _DEFAULT_CONFIG, []
    except OSError:
        return _DEFAULT_CONFIG, [_WARN_PARSE_FAILURE]

    # 🔵 YAML パース失敗
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return _DEFAULT_CONFIG, [_WARN_PARSE_FAILURE]

    # 🔵 トップレベル構造検証
    if not isinstance(data, dict):
        return _DEFAULT_CONFIG, [_WARN_SCHEMA_INVALID]

    # 🔵 version 厳格チェック (bool 弾き含む)
    version = data.get("version")
    if not _is_strict_int(version):
        return _DEFAULT_CONFIG, [_WARN_SCHEMA_INVALID]
    if version != CURRENT_VERSION:
        return _DEFAULT_CONFIG, [_WARN_VERSION_MISMATCH]

    # 🔵 panes セクション検証
    panes = data.get("panes")
    if not isinstance(panes, dict):
        return _DEFAULT_CONFIG, [_WARN_SCHEMA_INVALID]

    tree_w = panes.get("tree_width")
    right_w = panes.get("right_width")
    if not _is_strict_int(tree_w) or not _is_strict_int(right_w):
        return _DEFAULT_CONFIG, [_WARN_SCHEMA_INVALID]

    # 🔵 下限割れクランプ (端末幅は不明なのでこの段階では下限のみ適用)
    assert isinstance(tree_w, int) and isinstance(right_w, int)
    clamped_tree = max(MIN_TREE_WIDTH, tree_w)
    clamped_right = max(MIN_RIGHT_WIDTH, right_w)
    if clamped_tree != tree_w or clamped_right != right_w:
        warnings.append(_WARN_VALUE_CLAMPED)

    # 🔵 タスク001: right_visible を厳格 bool で読む (キー欠落は True)
    right_visible = _read_right_visible(panes, warnings)

    # 🔵 タスク002: トップレベル theme を str のみ採用。
    #   - キー欠落 / None         → None, 警告なし
    #   - isinstance(v, str)       → 採用 (空文字も str 扱い)
    #   - bool/int/list/dict 等    → None + _WARN_THEME_INVALID
    theme: str | None = None
    if "theme" in data:
        theme_value = data.get("theme")
        if theme_value is None:
            theme = None
        elif isinstance(theme_value, str):
            theme = theme_value
        else:
            warnings.append(_WARN_THEME_INVALID)
            theme = None

    # 🔵 ai-local-llm タスク002: ai セクションを読み出し (キー欠落は None)
    ai = _read_ai_section(data, warnings)

    # 🔵 panes.git_height を読み出す。git_collapsed / ai_collapsed は後方互換の
    #   ため未知キーとして黙ってスルーする (旧 config.yaml をエラーにしない)。
    git_height = _read_git_height(panes, warnings)

    cfg = AppConfig(
        version=CURRENT_VERSION,
        tree_width=clamped_tree,
        right_width=clamped_right,
        right_visible=right_visible,
        theme=theme,
        ai=ai,
        git_height=git_height,
    )
    return cfg, warnings


def save_config(cfg: AppConfig) -> None:
    """🔵 AppConfig を YAML へ atomic write する。

    - 親ディレクトリが無ければ mkdir(parents=True, exist_ok=True)
    - tempfile を同ディレクトリに作成 → flush → os.replace で最終名へ rename
    - OSError は呼び出し側に re-raise する
    """
    path = get_config_path()
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)

    # 🔵 YAML スキーマ準拠で dump (sort_keys=False で版管理しやすい順序を維持)
    payload: dict[str, object] = {
        "version": cfg.version,
        "panes": {
            "tree_width": cfg.tree_width,
            "right_width": cfg.right_width,
            "right_visible": cfg.right_visible,
            # 🔵 git_height は常に書き出す (None も `null` として書く)。
            "git_height": cfg.git_height,
        },
    }
    # 🔵 タスク003: theme は None のときキー省略 (ユーザ YAML を綺麗に保つ)。
    #   文字列 (空文字含む) のときのみトップレベルに `theme: <value>` を追加する。
    if cfg.theme is not None:
        payload["theme"] = cfg.theme
    # 🔵 ai-local-llm タスク002: cfg.ai is None のときは "ai" キーを書かない。
    #   ai が設定済みなら provider/local/cloud を構築する。
    #   local.api_key が空文字なら api_key キーを省略 (PRD §5.2 の意図)。
    if cfg.ai is not None:
        local_dict: dict[str, object] = {
            "base_url": cfg.ai.local.base_url,
            "model": cfg.ai.local.model,
        }
        if cfg.ai.local.api_key != "":
            local_dict["api_key"] = cfg.ai.local.api_key
        payload["ai"] = {
            "provider": cfg.ai.provider,
            "local": local_dict,
            "cloud": {
                "model": cfg.ai.cloud.model,
            },
        }
    serialized = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)

    # 🔵 同ディレクトリの tempfile に書いてから os.replace で atomic rename
    tmp = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=str(parent),
        prefix=".config.yaml.",
        suffix=".tmp",
        delete=False,
    )
    tmp_name = tmp.name
    try:
        try:
            tmp.write(serialized)
            tmp.flush()
            os.fsync(tmp.fileno())
        finally:
            tmp.close()
        os.replace(tmp_name, path)
    except OSError:
        # 🔵 失敗時は tempfile を残さず削除して例外を再送出
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
