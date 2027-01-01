# -*- coding: utf-8 -*-
"""智通 CDP Source 的常量、信号映射与默认依赖装配（051 私有树枝）。"""

from __future__ import annotations

from webui.logging_setup import get_logger
from webui.platforms import get_platform

logger = get_logger(__name__)

DEFAULT_PAGE_INTERVAL_SECONDS = 1.2
DETAIL_RETRY_INTERVAL_SECONDS = 1.0

_PREFLIGHT_SIGNAL_MAP = {
    "ok": None,
    "logged_in": None,
    "not_logged_in": "source_login_required",
    "login_wall": "source_login_required",
    "verification": "source_verification_required",
    "rate_limited": "source_rate_limited",
    "blocked": "source_blocked",
    "cdp_unreachable": "source_cdp_unavailable",
    "unreachable": "source_cdp_unavailable",
    "timeout": "source_timeout",
    "invalid_output": "source_invalid_output",
}

_LIST_SIGNAL_MAP = {
    "ok": None,
    "empty": None,
    "not_logged_in": "source_login_required",
    "login_wall": "source_login_required",
    "verification": "source_verification_required",
    "rate_limited": "source_rate_limited",
    "blocked": "source_blocked",
    "unreachable": "source_cdp_unavailable",
    "cdp_unreachable": "source_cdp_unavailable",
    "timeout": "source_timeout",
    "invalid_output": "source_invalid_output",
}

_DETAIL_SIGNAL_MAP = {
    "ok": None,
    "not_found": "source_not_found",
    "invalid_output": "source_invalid_output",
    "timeout": "source_timeout",
    "unreachable": "source_cdp_unavailable",
    "cdp_unreachable": "source_cdp_unavailable",
    "not_logged_in": "source_login_required",
    "login_wall": "source_login_required",
    "verification": "source_verification_required",
    "rate_limited": "source_rate_limited",
    "blocked": "source_blocked",
}

_FAILED_REASONS = {
    "source_login_required": "智通直聘登录态失效，请前往智通浏览器窗口登录后重试",
    "source_verification_required": "智通直聘触发人机验证，请手动完成验证后重试",
    "source_rate_limited": "智通直聘访问过于频繁，请稍后重试",
    "source_blocked": "智通直聘拒绝访问，请稍后重试",
    "source_cdp_unavailable": "智通浏览器未就绪或调试端口不可达",
    "source_timeout": "智通页面响应超时",
    "source_not_found": "岗位已停止招聘或已过期",
    "source_invalid_output": "智通详情状态未知或页面结构异常",
    "source_input_drift": "计划输入哈希不一致",
    "source_unknown_error": "智通抓取异常",
}


def failed_reason(code: str) -> str:
    return _FAILED_REASONS.get(code, _FAILED_REASONS["source_unknown_error"])


def safe_log(
    *, stage: str, failed_code: str | None = None,
    counts: dict | None = None,
) -> str:
    """安全日志行：只含阶段/失败码/计数，不含 Cookie、URL 全文或本地路径。"""
    parts = ["platform=zhitong", f"stage={stage}"]
    if failed_code:
        parts.append(f"failed_code={failed_code}")
    for key in sorted(counts or {}):
        parts.append(f"{key}={counts[key]}")
    return " ".join(parts)


def extract_platform_values(fields: object) -> dict:
    """从 V2 信封/扁平 dict 中取智通筛选值（只留智通 schema 键）。"""
    if not isinstance(fields, dict):
        return {}
    platform_values = fields.get("platformValues")
    if isinstance(platform_values, dict):
        candidate = platform_values.get("zhitong")
    else:
        nested = fields.get("zhitong")
        candidate = nested if isinstance(nested, dict) else fields
    if not isinstance(candidate, dict):
        return {}
    schema = get_platform("zhitong").filter_schema
    return {key: value for key, value in candidate.items() if schema.get_field(key)}


def default_coarse_filter_provider(store, run_id: str):
    """默认粗筛读取：screening run 的 auto_screen_fields，其次 Flow track 快照。"""

    def provider(_run_id: str) -> dict:
        del _run_id
        if store is None or not run_id:
            return {}
        try:
            run = store.get_screening_run(run_id) or {}
        except Exception:
            logger.debug("读取智通筛选运行参数失败（按无筛选处理）", exc_info=True)
            return {}
        params = run.get("execution_params") if isinstance(run, dict) else None
        auto_fields = (params or {}).get("auto_screen_fields") if isinstance(params, dict) else None
        values = extract_platform_values(auto_fields)
        if values:
            return values
        flow_id = str(run.get("flow_id") or "") if isinstance(run, dict) else ""
        if not flow_id:
            return {}
        for method_name in ("list_flow_tracks", "get_flow_tracks", "tracks_for_flow"):
            loader = getattr(store, method_name, None)
            if not callable(loader):
                continue
            try:
                tracks = loader(flow_id) or []
            except Exception:
                logger.debug("读取智通 Flow 轨道快照失败（按无筛选处理）", exc_info=True)
                return {}
            for track in tracks:
                if str(track.get("platform") or "") != "zhitong":
                    continue
                snapshot = track.get("confirmed_filters_snapshot")
                if isinstance(snapshot, str):
                    try:
                        import json

                        snapshot = json.loads(snapshot or "{}")
                    except ValueError:
                        snapshot = {}
                return extract_platform_values(snapshot)
            return {}
        return {}

    return provider


def default_detail_extra_writer(store):
    def writer(platform: str, platform_job_id: str, extra: dict) -> None:
        if store is None:
            return
        try:
            store.update_job_extra(platform, platform_job_id, extra)
        except Exception:
            logger.debug("写入智通岗位 extra 失败（不阻断抓取）", exc_info=True)

    return writer


def persist_login_state(browser_account: str, signal: str) -> None:
    """把预检结论写进账号 × 平台的登录态缓存（与 BOSS/智联同一口径）。

    只写有结论的三态；限流/封禁等受限信号不进缓存（016 契约）。
    """
    if not browser_account:
        return
    state = {
        "ok": "logged_in",
        "not_logged_in": "not_logged_in",
        "cdp_unreachable": "unknown",
        "invalid_output": "unknown",
    }.get(signal)
    if not state:
        return
    from scripts.login_state_cache import write_login_state

    write_login_state(browser_account, "zhitong", state)
