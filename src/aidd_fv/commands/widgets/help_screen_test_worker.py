"""🔵 task 006: 接続テスト worker のロジック (UI 非依存パート)。

HelpScreen から切り出した接続テスト関連の純粋ロジック。
- `_TestResult`: status 行に出すテスト結果
- `run_local_connection_test`: provider=local の同期テスト
- `run_cloud_connection_test`: provider=cloud の同期テスト (Future ガード付き)
- `format_connection_failure`: 例外を NFR-004 準拠の固定文言に整形

NFR-004: api_key 生値が status / log に出ないよう、例外メッセージは固定文言
(`"HTTPError"`, `"URLError"`, `"timeout"`, `"unexpected error"`) に整形する。
"""

from __future__ import annotations

import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, replace

from aidd_fv.commands.widgets.help_screen_ai_form import (
    AIFormValues,
    build_ai_config_for_runtime,
)
from aidd_fv.services.ai_agent import AICallError, create_ai_agent

# 🔵 PRD §5.5: 接続テストのタイムアウト (秒)。テストでは patch して短縮する。
CONNECTION_TIMEOUT_SECONDS: float = 30.0

# 🔵 NFR-004: LM Studio 等で api_key 空のときに渡すプレースホルダ。
_LOCAL_API_KEY_PLACEHOLDER: str = "lm-studio"


@dataclass(frozen=True)
class _TestResult:
    """🔵 接続テスト結果。message は status 行に出す短文 (api_key 生値を含めない)。"""

    ok: bool
    message: str


def format_connection_failure(exc: BaseException) -> str:
    """🔵 NFR-004: 例外を固定文言に整形する (api_key 生値を含めない)。"""
    if isinstance(exc, FuturesTimeoutError) or isinstance(exc, socket.timeout):
        return "timeout"
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTPError {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return "URLError"
    if isinstance(exc, AICallError):
        return "AICallError"
    return "unexpected error"


def _build_models_url(base_url: str) -> str:
    """🔵 base_url 末尾の / 有無に関わらず "/models" が 1 回だけ連結される。"""
    return base_url.rstrip("/") + "/models"


def run_local_connection_test(values: AIFormValues) -> _TestResult:
    """🔵 provider=local の同期テスト。

    `<base_url>/models` に GET し、status=200 のとき成功。
    socket level timeout はそのまま発生する想定。
    """
    url = _build_models_url(values.local_base_url)
    api_key = values.local_api_key or _LOCAL_API_KEY_PLACEHOLDER
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(  # noqa: S310
            req, timeout=CONNECTION_TIMEOUT_SECONDS
        ) as resp:
            status = getattr(resp, "status", None) or getattr(resp, "code", None)
    except urllib.error.HTTPError as exc:
        return _TestResult(False, format_connection_failure(exc))
    except urllib.error.URLError as exc:
        # socket.timeout は URLError の reason に包まれる場合がある
        reason = getattr(exc, "reason", None)
        if isinstance(reason, socket.timeout) or isinstance(reason, TimeoutError):
            return _TestResult(False, "timeout")
        return _TestResult(False, format_connection_failure(exc))
    except socket.timeout:
        return _TestResult(False, "timeout")
    except TimeoutError:
        return _TestResult(False, "timeout")
    except Exception as exc:  # noqa: BLE001
        return _TestResult(False, format_connection_failure(exc))
    if status == 200:
        return _TestResult(True, "Test OK: local")
    return _TestResult(False, f"HTTP status {status}")


def run_cloud_connection_test(values: AIFormValues) -> _TestResult:
    """🔵 provider=cloud の同期テスト。

    create_ai_agent でクラウド agent を作り、agent.chat("ping") を
    ThreadPoolExecutor + future.result(timeout=30) で待つ二重ガード。
    """
    # 🔵 Intent: フォーム値から AIConfig を作り、provider="cloud" に切替えて
    # create_ai_agent に渡す。env API キー検出に従って None が返り得る。
    base_cfg = build_ai_config_for_runtime(values)
    temp_cfg = replace(base_cfg, provider="cloud")
    agent = create_ai_agent(temp_cfg, enabled=True)
    if agent is None:
        return _TestResult(False, "API key not set or hermes unavailable")
    try:
        with ThreadPoolExecutor(max_workers=1) as ex:
            future = ex.submit(agent.chat, "ping")
            try:
                future.result(timeout=CONNECTION_TIMEOUT_SECONDS)
            except FuturesTimeoutError:
                return _TestResult(False, "timeout")
    except AICallError as exc:
        return _TestResult(False, format_connection_failure(exc))
    except Exception as exc:  # noqa: BLE001
        return _TestResult(False, format_connection_failure(exc))
    return _TestResult(True, "Test OK: cloud")


def run_connection_test(values: AIFormValues) -> _TestResult:
    """🔵 provider に応じて local / cloud テストを実行するディスパッチ。"""
    if values.provider == "cloud":
        return run_cloud_connection_test(values)
    return run_local_connection_test(values)
