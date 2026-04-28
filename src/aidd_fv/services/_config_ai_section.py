"""Internal helper: ai セクション (config.yaml) のパース。

🔵 ai-local-llm タスク002 の `_read_ai_section` を config.py から切り出した
モジュール。config.py の行数を 500 行以内に抑えるための責務分割
(ai-pane-resize-collapse タスク003 で実施)。

外部 API ではない (アンダースコア始まり) ため、利用は services.config 経由に
留める。テスト互換性のため `services.config._read_ai_section` で従来どおり
import 可能になるよう、config.py 側で再エクスポートする。
"""

from __future__ import annotations

from dataclasses import dataclass


# 🔵 循環 import を避けるため、AIConfig 等の dataclass 型は config.py 側に置き、
#   このモジュールではジェネリックな dict として受け取り構築結果のみ返す。
@dataclass(frozen=True)
class _AISectionResult:
    """🔵 _read_ai_section_raw の戻り値: invalid フラグ + 構築用パラメータ。

    config.py 側で AIConfig を組み立てるためのデータコンテナ。
    `present=False` または `dict_invalid=True` のとき呼び出し側は AIConfig を
    構築せず None を返すこと (既存挙動の保持: dict 以外なら ai=None)。
    """

    present: bool
    invalid: bool
    # 🔵 ai キーが dict 以外だった場合に True。既存仕様 (PRD §3.1 FR-03) で
    #   このケースは AIConfig を構築せず None にフォールバックする。
    dict_invalid: bool
    provider: str
    base_url: str
    local_model: str
    api_key: str
    cloud_model: str


def _read_ai_section_raw(
    data: dict,
    default_provider: str,
    default_base_url: str,
    default_local_model: str,
    default_api_key: str,
    default_cloud_model: str,
) -> _AISectionResult:
    """🔵 data['ai'] を解釈し _AISectionResult を返す (型構築は呼び出し側で実施)。

    挙動:
      - "ai" キー欠落              → present=False, invalid=False
      - dict 以外                   → present=True, invalid=True (既定値で埋める)
      - provider 不正               → invalid=True, provider=default_provider
      - local/cloud 各セクション不正 → 該当フィールドのみ既定値、invalid=True
      - フィールド型不正            → 該当フィールドのみ既定値、invalid=True
    """
    if "ai" not in data:
        return _AISectionResult(
            present=False,
            invalid=False,
            dict_invalid=False,
            provider=default_provider,
            base_url=default_base_url,
            local_model=default_local_model,
            api_key=default_api_key,
            cloud_model=default_cloud_model,
        )
    ai_raw = data.get("ai")
    if not isinstance(ai_raw, dict):
        return _AISectionResult(
            present=True,
            invalid=True,
            dict_invalid=True,
            provider=default_provider,
            base_url=default_base_url,
            local_model=default_local_model,
            api_key=default_api_key,
            cloud_model=default_cloud_model,
        )

    invalid: bool = False

    # 🔵 provider: "local"|"cloud" 以外なら全体既定値
    provider_raw = ai_raw.get("provider", default_provider)
    if provider_raw in ("local", "cloud"):
        provider: str = provider_raw
    else:
        invalid = True
        provider = default_provider

    # 🔵 local セクション
    local_raw = ai_raw.get("local", {})
    if not isinstance(local_raw, dict):
        invalid = True
        base_url = default_base_url
        local_model = default_local_model
        api_key = default_api_key
    else:
        base_url_raw = local_raw.get("base_url", default_base_url)
        model_raw = local_raw.get("model", default_local_model)
        api_key_raw = local_raw.get("api_key", default_api_key)

        if isinstance(base_url_raw, str):
            base_url = base_url_raw
        else:
            invalid = True
            base_url = default_base_url
        if isinstance(model_raw, str):
            local_model = model_raw
        else:
            invalid = True
            local_model = default_local_model
        if isinstance(api_key_raw, str):
            api_key = api_key_raw
        else:
            invalid = True
            api_key = default_api_key

    # 🔵 cloud セクション
    cloud_raw = ai_raw.get("cloud", {})
    if not isinstance(cloud_raw, dict):
        invalid = True
        cloud_model = default_cloud_model
    else:
        cloud_model_raw = cloud_raw.get("model", default_cloud_model)
        if isinstance(cloud_model_raw, str):
            cloud_model = cloud_model_raw
        else:
            invalid = True
            cloud_model = default_cloud_model

    return _AISectionResult(
        present=True,
        invalid=invalid,
        dict_invalid=False,
        provider=provider,
        base_url=base_url,
        local_model=local_model,
        api_key=api_key,
        cloud_model=cloud_model,
    )
