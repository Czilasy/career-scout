# -*- coding: utf-8 -*-
"""猎聘列表预检与分页 runner（054 私有树枝）。

只在已登录的 ``www.liepin.com`` 页面上下文内 POST 猎聘列表接口，携带页面 Cookie
与公开客户端标识头，不逆向或伪造签名；分页从当前页响应的 ``pagination.totalPage``
截断，禁止请求越界页。
"""

from __future__ import annotations

import json
import time
import uuid

from webui.logging_setup import get_logger
from webui.liepin.list_parser import filter_page_items

logger = get_logger(__name__)

DEFAULT_PAGE_INTERVAL_SECONDS = 1.2

PAGE_SIZE = 40

LIST_FIXTURE_VERSION = "liepin-list-v1"

LIST_EMPTY_MARKER = "liepin_job_items_empty"

LIST_API_URL = "https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job"

COND_INIT_URL = "https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job-cond-init"

_RATE_MARKERS = ("访问过于频繁", "请求过于频繁", "操作频繁", "too many requests")
_BLOCK_MARKERS = ("访问被拒绝", "禁止访问", "已被封禁", "403 forbidden", "http 403")
_VERIFY_MARKERS = ("请完成验证", "安全验证", "人机验证", "滑动验证", "拖动滑块", "访问验证", "验证码", "captcha")
_LOGIN_WALL_MARKERS = ("请登录后查看", "登录后查看", "登录查看完整", "请先登录", "扫码登录", "登录/注册")

_PREFLIGHT_JS = """
(function () {
  try {
    var text = (document.body && document.body.innerText || '').slice(0, 4000);
    var html = (document.documentElement && document.documentElement.innerHTML || '').slice(0, 8000);
    var loggedIn = false;
    try {
      loggedIn = (document.cookie || '').split(';').some(function (c) {
        return c.trim().indexOf('liepin_login_valid=') === 0;
      });
    } catch (e) { loggedIn = false; }
    return {url: location.href, readyState: document.readyState, text: text, html: html, loggedIn: loggedIn};
  } catch (e) {
    return {url: '', readyState: '', text: '', html: '', loggedIn: false};
  }
})()
"""


def _text_of(value: object) -> str:
    return value if isinstance(value, str) else ""


def _json_literal(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _host_of(url: str) -> str:
    try:
        from urllib.parse import urlsplit

        return (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def _page_ready(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    url = _text_of(payload.get("url"))
    ready = _text_of(payload.get("readyState"))
    text = _text_of(payload.get("text")).strip()
    host = _host_of(url)
    return (
        (host == "liepin.com" or host.endswith(".liepin.com"))
        and "about:blank" not in url
        and ready in ("interactive", "complete")
        and len(text) >= 10
    )


def classify_page_payload(payload: object) -> str:
    """页面快照 → 平台信号。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    url = _text_of(payload.get("url"))
    text = _text_of(payload.get("text"))
    lower_url = url.lower()
    if not url or "about:blank" in lower_url:
        return "about_blank"
    if "safe.liepin.com" in lower_url or "captcha" in lower_url:
        return "verification"
    if "wow.liepin.com" in lower_url or "/login" in lower_url:
        return "login_wall"
    host = _host_of(url)
    if host != "liepin.com" and not host.endswith(".liepin.com"):
        return "invalid_output"
    lowered = text.lower()
    if any(marker.lower() in lowered for marker in _BLOCK_MARKERS):
        return "blocked"
    if any(marker in text for marker in _RATE_MARKERS):
        return "rate_limited"
    # 只对可见文本做验证关键词判断；原始 HTML 的 head/脚本里出现
    # captcha 等字样不代表当前页面被验证拦截。
    if any(marker.lower() in lowered for marker in _VERIFY_MARKERS):
        return "verification"
    if payload.get("loggedIn") is False:
        return "not_logged_in"
    # 登录导航可能在页面水合完成前短暂出现「登录/注册」占位；已拿到登录
    # Cookie 时不能据此误判成登录墙（登录墙 URL 已在前面拦截）。
    if payload.get("loggedIn") is not True and any(marker in text for marker in _LOGIN_WALL_MARKERS):
        return "login_wall"
    return "ok"


def preflight(cdp_port: int, *, evaluate=None, sleeper=None, cancel_check=None) -> str:
    """检查猎聘页面可达、登录态与验证状态。"""
    del cancel_check
    sleep = sleeper or time.sleep
    session = None
    try:
        if evaluate is None:
            from scripts.liepin import cdp

            session = cdp.open_page_session(int(cdp_port))
            evaluate = session.evaluate
            payload = None
            for _ in range(24):
                payload = evaluate(_PREFLIGHT_JS)
                if _page_ready(payload):
                    break
                sleep(0.5)
        else:
            payload = evaluate(_PREFLIGHT_JS)
    except (OSError, RuntimeError, TimeoutError):
        logger.debug("猎聘预检页面不可达", exc_info=True)
        return "cdp_unreachable"
    finally:
        if session is not None:
            session.close()
    signal = classify_page_payload(payload)
    if signal == "ok":
        return "ok" if _page_ready(payload) else ("invalid_output" if not isinstance(payload, dict) else "timeout")
    return signal


def _city_code(plan: dict) -> str:
    city = plan.get("city") if isinstance(plan.get("city"), dict) else {}
    code = str(city.get("platform_code") or "").strip()
    return code or "410"


def _base_form(plan: dict, remote_params: dict, page_num: int) -> dict:
    page_size = int(plan.get("page_size") or PAGE_SIZE)
    form = {
        "key": str(plan.get("keyword") or ""),
        "dq": _city_code(plan),
        "city": _city_code(plan),
        "salaryCode": "",
        "workYearCode": "",
        "industry": "",
        "jobKind": "",
        "compScale": "",
        "compKind": "",
        "compStage": "",
        "eduLevel": "",
        "salaryLow": "",
        "salaryHigh": "",
        "currentPage": max(0, int(page_num) - 1),
        "pageSize": page_size,
        "hrActiveTimeCode": "",
        "suggestTag": "",
    }
    for key in (
        "workYearCode", "eduLevel", "industry", "compScale", "compStage", "pubTime",
    ):
        value = str((remote_params or {}).get(key) or "")
        if value:
            form[key] = value
    return form


def build_request_payload(
    plan: dict, remote_params: dict | None, page_num: int, pass_through: dict | None = None,
) -> dict:
    """构造列表请求体；``salaryCode`` 首版不下发。"""
    pt = {
        "sfrom": "search_job_pc",
        "ckId": "",
        "scene": "init",
        "skId": "",
        "fkId": "",
    }
    if isinstance(pass_through, dict):
        for key in ("sfrom", "ckId", "scene", "skId", "fkId"):
            if key in pass_through and pass_through.get(key) is not None:
                pt[key] = str(pass_through.get(key) or "")
    return {
        "data": {
            "mainSearchPcConditionForm": _base_form(plan, remote_params or {}, page_num),
            "passThroughForm": pt,
        }
    }


def build_fetch_expression(payload: dict) -> str:
    """页内 POST 表达式（credentials include，仅公开客户端标识头）。"""
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "X-Client-Type": "web",
        "X-Requested-With": "XMLHttpRequest",
        "X-Fscp-Version": "1.1",
        "X-Fscp-Std-Info": _json_literal({"client_id": "40108"}),
        "X-Fscp-Trace-Id": str(uuid.uuid4()),
    }
    return f"""
(function () {{
  var url = {_json_literal(LIST_API_URL)};
  var payload = {_json_literal(payload)};
  var headers = {_json_literal(headers)};
  return fetch(url, {{
    method: "POST",
    credentials: "include",
    headers: headers,
    body: JSON.stringify(payload)
  }}).then(function (resp) {{
    return resp.text().then(function (body) {{
      return {{httpStatus: resp.status, url: resp.url || url, text: String(body || "")}};
    }});
  }}).catch(function (err) {{
    return {{error: String(err)}};
  }});
}})()
"""


def _api_body(payload: dict) -> dict | None:
    body = payload.get("body")
    if isinstance(body, dict):
        return body
    if "flag" in payload and "data" in payload:
        return payload
    text = _text_of(payload.get("text")).strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def classify_list_payload(payload: object) -> str:
    """列表响应 → 平台信号；成功判据 ``flag === 1``。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    text = _text_of(payload.get("text"))
    url = _text_of(payload.get("url")).lower()
    combined = (text + " " + url).lower()
    if any(marker.lower() in combined for marker in _BLOCK_MARKERS):
        return "blocked"
    if any(marker in text for marker in _RATE_MARKERS):
        return "rate_limited"
    if "safe.liepin.com" in url or "captcha" in url or any(
        marker.lower() in text.lower() for marker in _VERIFY_MARKERS
    ):
        return "verification"
    if "wow.liepin.com" in url or "/login" in url or any(
        marker in text for marker in _LOGIN_WALL_MARKERS
    ):
        return "login_wall"
    body = _api_body(payload)
    if body is None:
        return "invalid_output"
    flag = body.get("flag")
    if flag == 0 or flag == "0":
        code = str(body.get("code") or "").strip()
        if code:
            return "invalid_output"
        msg = str(body.get("msg") or "")
        if any(marker in msg for marker in ("登录", "login", "未登录")):
            return "login_wall"
        return "risk_control"
    if flag != 1 and flag != "1":
        return "invalid_output"
    data = body.get("data")
    if not isinstance(data, dict):
        return "invalid_output"
    inner = data.get("data")
    if not isinstance(inner, dict) or not isinstance(inner.get("jobCardList"), list):
        return "invalid_output"
    pagination = data.get("pagination")
    if not isinstance(pagination, dict):
        return "invalid_output"
    for key in ("currentPage", "pageSize", "hasNext", "totalPage", "totalCounts"):
        if key not in pagination:
            return "invalid_output"
    if not isinstance(pagination.get("hasNext"), bool):
        return "invalid_output"
    for key in ("currentPage", "pageSize", "totalPage", "totalCounts"):
        value = pagination.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            return "invalid_output"
    if int(pagination["pageSize"]) <= 0:
        return "invalid_output"
    if (
        isinstance(inner.get("jobCardList"), list)
        and inner["jobCardList"]
        and int(pagination["currentPage"]) >= int(pagination["totalPage"])
    ):
        return "invalid_output"
    return "ok"


def _extract_response(payload: dict) -> tuple[list, dict]:
    body = _api_body(payload) or {}
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    inner = data.get("data") if isinstance(data.get("data"), dict) else {}
    cards = inner.get("jobCardList")
    pagination = data.get("pagination")
    return (
        cards if isinstance(cards, list) else [],
        pagination if isinstance(pagination, dict) else {},
    )


def _int_of(value: object, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _page_counts() -> dict:
    return {
        "page_raw": 0,
        "top_job_count": 0,
        "adv_flag_count": 0,
        "invalid_row_skipped": 0,
        "duplicate_filtered": 0,
        "page_accepted": 0,
    }


def _default_sleeper(seconds: float, cancel_check=None) -> None:
    deadline = time.time() + max(0.0, float(seconds))
    while time.time() < deadline:
        if cancel_check is not None and cancel_check():
            return
        time.sleep(min(0.2, max(0.0, deadline - time.time())))


def run_search_plan(
    plan: dict,
    *,
    evaluate=None,
    sleeper=None,
    on_page_completed=None,
    cancel_check=None,
    cdp_port: int | None = None,
    page_interval: float = DEFAULT_PAGE_INTERVAL_SECONDS,
) -> dict:
    """按 ``currentPage`` 逐页拉取并过滤；以 ``pagination.totalPage`` 截断。"""
    del cdp_port
    remote_params = plan.get("remote_params")
    if not isinstance(remote_params, dict):
        remote_params = {}
    target_pages = max(1, int(plan.get("target_pages") or 1))
    start_page = max(1, int(plan.get("start_page") or 1))
    existing_jobs = plan.get("existing_jobs")
    sleep_fn = sleeper or _default_sleeper
    session = None
    try:
        if evaluate is None:
            from scripts.liepin import cdp

            session = cdp.open_page_session(int(plan.get("cdp_port") or cdp.DEFAULT_CDP_PORT))
            evaluate = session.evaluate
            ready_payload = None
            for _ in range(24):
                ready_payload = evaluate(_PREFLIGHT_JS)
                if _page_ready(ready_payload):
                    break
                sleep_fn(0.5, cancel_check)
            page_signal = classify_page_payload(ready_payload)
            if page_signal != "ok":
                return {
                    "signal": page_signal if page_signal != "about_blank" else "about_blank",
                    "jobs": [],
                    "page_evidence": [],
                    "quality_counts": _page_counts(),
                    "stop_reason": "preflight_blocked",
                    "source_exhausted": False,
                    "scope_complete": False,
                    "platform_cap": False,
                }
        return _run_pages(
            plan=plan,
            evaluate=evaluate,
            target_pages=target_pages,
            start_page=start_page,
            existing_jobs=existing_jobs if isinstance(existing_jobs, list) else [],
            remote_params=remote_params,
            sleep_fn=sleep_fn,
            on_page_completed=on_page_completed,
            cancel_check=cancel_check,
            page_interval=page_interval,
        )
    finally:
        if session is not None:
            session.close()


def build_plan_runner(*, cancel_check, sleeper, min_page_interval):
    """把 source 的取消/睡眠钩子绑进 ``run_search_plan`` 的关键字参数。"""

    def _runner(plan_item):
        return run_search_plan(
            plan_item,
            on_page_completed=plan_item.get("on_page_completed"),
            cancel_check=cancel_check,
            sleeper=sleeper,
            page_interval=float(plan_item.get("page_interval") or min_page_interval),
        )

    return _runner


def _run_pages(
    *, plan, evaluate, target_pages, start_page, existing_jobs,
    remote_params, sleep_fn, on_page_completed, cancel_check, page_interval,
) -> dict:
    seen: set[str] = set()
    for job in existing_jobs:
        if isinstance(job, dict):
            key = str(job.get("platform_job_id") or job.get("job_id") or "").strip()
            if key:
                seen.add(key)
    jobs: list[dict] = []
    page_evidence: list[dict] = []
    totals = _page_counts()
    signal = "ok"
    stop_reason = ""
    source_exhausted = False
    scope_complete = False
    platform_cap = False
    known_total = plan.get("known_total_pages")
    total_pages: int | None = (
        int(known_total)
        if isinstance(known_total, int) and not isinstance(known_total, bool) and known_total >= 0
        else None
    )
    pass_through = None
    page_num = start_page
    if total_pages is not None and page_num - 1 >= total_pages:
        return {
            "signal": "ok",
            "jobs": [],
            "page_evidence": [],
            "quality_counts": totals,
            "stop_reason": "platform_limit",
            "source_exhausted": True,
            "scope_complete": True,
            "platform_cap": True,
        }
    if page_num > target_pages:
        return {
            "signal": "ok",
            "jobs": [],
            "page_evidence": [],
            "quality_counts": totals,
            "stop_reason": "target_pages_reached",
            "source_exhausted": False,
            "scope_complete": True,
            "platform_cap": False,
        }
    while True:
        if cancel_check is not None and cancel_check():
            stop_reason = "cancelled"
            break
        page_index = page_num - 1
        if total_pages is not None and page_index >= total_pages:
            stop_reason = "platform_limit"
            platform_cap = True
            source_exhausted = True
            scope_complete = True
            break
        payload = build_request_payload(plan, remote_params, page_num, pass_through)
        raw = evaluate(build_fetch_expression(payload))
        signal = classify_list_payload(raw)
        if signal != "ok":
            break
        cards, pagination = _extract_response(raw if isinstance(raw, dict) else {})
        body = _api_body(raw if isinstance(raw, dict) else {}) or {}
        data = body.get("data") if isinstance(body.get("data"), dict) else {}
        total_pages = _int_of(pagination.get("totalPage"), 0) or total_pages
        total_count = _int_of(pagination.get("totalCounts"), 0)
        raw_keys = [
            str((card.get("job") or {}).get("jobId") or "").strip()
            for card in cards if isinstance(card, dict)
        ]
        prior_seen = set(seen)
        page_jobs, counts = filter_page_items(cards, seen_job_ids=seen)
        for key in counts:
            totals[key] = totals.get(key, 0) + counts[key]
        jobs.extend(page_jobs)
        if (
            cards
            and counts["page_accepted"] == 0
            and counts["duplicate_filtered"] == 0
            and counts["invalid_row_skipped"] > 0
        ):
            signal = "invalid_output"
            stop_reason = "invalid_page"
            scope_complete = False
            source_exhausted = False
            break
        all_seen = bool(raw_keys) and all(key and key in prior_seen for key in raw_keys)
        if not cards:
            if total_count == 0 or (total_pages is not None and total_pages == 0):
                stop_reason = "empty_page"
                platform_cap = False
            elif total_pages is not None and page_num >= total_pages:
                stop_reason = "platform_limit"
                platform_cap = True
            else:
                stop_reason = "empty_page"
            source_exhausted = True
            scope_complete = True
        elif page_num >= target_pages:
            stop_reason = "target_pages_reached"
            scope_complete = True
        elif total_pages is not None and page_num >= total_pages:
            stop_reason = "platform_limit"
            platform_cap = True
            source_exhausted = True
            scope_complete = True
        elif all_seen:
            stop_reason = "all_seen_page"
            source_exhausted = True
            scope_complete = True
        event = {
            "page": page_num,
            "resume_page": page_num + 1,
            "target_pages": target_pages,
            "jobs_count": len(page_jobs),
            "jobs_snapshot": page_jobs,
            "has_more": not bool(stop_reason),
            "source_exhausted": source_exhausted,
            "scope_complete": scope_complete,
            "stop_reason": stop_reason or None,
            "counts": dict(counts),
            "status": str(body.get("flag") or ""),
            "total_count": total_count,
            "total_page": total_pages,
            "platform_cap": platform_cap,
        }
        page_evidence.append(event)
        if on_page_completed is not None:
            on_page_completed(event)
        if stop_reason:
            break
        next_pass = data.get("passThroughData")
        if isinstance(next_pass, dict):
            pass_through = {
                "sfrom": str(next_pass.get("sfrom") or "search_job_pc"),
                "ckId": str(next_pass.get("ckId") or ""),
                "scene": "search",
                "skId": str(next_pass.get("skId") or ""),
                "fkId": str(next_pass.get("fkId") or ""),
            }
        page_num += 1
        sleep_fn(page_interval, cancel_check)
    return {
        "signal": signal,
        "jobs": jobs,
        "page_evidence": page_evidence,
        "quality_counts": totals,
        "stop_reason": stop_reason or ("failed" if signal != "ok" else "cancelled"),
        "source_exhausted": source_exhausted,
        "scope_complete": scope_complete,
        "platform_cap": platform_cap,
    }
