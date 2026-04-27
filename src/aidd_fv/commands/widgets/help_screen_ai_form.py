"""🔵 タスク004: AI 設定フォームの値オブジェクトと純関数群。

UI から切り離してテスト容易性を確保するため、フォームの編集値スナップショット
(`AIFormValues`) を `AIConfig` に変換する純関数と、最低限のバリデーション関数を
提供する。後続のフォーム UI (タスク 005) と Test/Save ハンドラ (タスク 006/007)
はこの純関数群を呼ぶだけになる。

PRD: F1 / F3 / F8 / §7 単体テスト。
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from aidd_fv.services.config import AICloudConfig, AIConfig, AILocalConfig


# 🔵 Intent: AI タブフォームの編集値スナップショット (UI 非依存・不変)。
#   タプル相当の比較容易性を持たせるため frozen=True。
@dataclass(frozen=True)
class AIFormValues:
    """🔵 AI タブフォームの編集値スナップショット (UI 非依存)。

    provider: "local" | "cloud" (UI 側 RadioSet で値域制約)
    local_base_url: ローカル LLM の OpenAI 互換エンドポイント
    local_model: ローカル LLM のモデル名
    local_api_key: フォーム入力値そのまま (空文字許容 / LM Studio 互換)
    save_api_key: True なら YAML へ api_key を残す (False なら空文字に置換)
    cloud_model: クラウド側のモデル名 (現状 UI 表示のみだが YAML には保存する)
    """

    provider: str
    local_base_url: str
    local_model: str
    local_api_key: str
    save_api_key: bool
    cloud_model: str


def build_ai_config_for_runtime(values: AIFormValues) -> AIConfig:
    """🔵 ランタイム agent 再生成 / Test 用に、フォーム値そのまま AIConfig を構築する。

    api_key は `save_api_key` の値に関係なくフォーム値をそのまま採用する
    (セッション中のみ反映する用途)。
    """
    return AIConfig(
        provider=values.provider,
        local=AILocalConfig(
            base_url=values.local_base_url,
            model=values.local_model,
            api_key=values.local_api_key,
        ),
        cloud=AICloudConfig(model=values.cloud_model),
    )


def build_ai_config_for_save(values: AIFormValues) -> AIConfig:
    """🔵 save_config() 渡し用 AIConfig を構築する。

    `save_api_key=False` のときは local.api_key を空文字に置換し、
    既存の `save_config()` 仕様 (config.py 423-436) によって YAML から
    api_key キーが省略されるようにする。
    """
    cfg = build_ai_config_for_runtime(values)
    if not values.save_api_key:
        cfg = replace(cfg, local=replace(cfg.local, api_key=""))
    return cfg


def validate_ai_form(values: AIFormValues) -> str | None:
    """🔵 PRD F8: フォーム値の最低限バリデーション。

    OK のとき None、NG のとき短いステータス文字列を返す。
    - base_url 空文字 → "base_url is empty"
    - base_url が http(s):// 始まりでない → "base_url must start with http(s)://"
    - provider に応じた model 空文字 → "model is empty"

    provider が "local"/"cloud" 以外のときは UI 側 RadioSet が値域を制約する
    ため、ここでは到達しない想定で None を返す。
    """
    if not values.local_base_url:
        return "base_url is empty"
    if not values.local_base_url.startswith(("http://", "https://")):
        return "base_url must start with http(s)://"
    if values.provider == "local":
        if not values.local_model:
            return "model is empty"
    elif values.provider == "cloud":
        if not values.cloud_model:
            return "model is empty"
    return None
