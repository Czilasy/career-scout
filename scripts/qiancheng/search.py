# -*- coding: utf-8 -*-
"""前程无忧列表预检与分页 runner（052 私有树枝）。

只在已打开的 ``we.51job.com`` 页面内发同源 GET，不伪造签名参数；
分页靠接口 ``pageNum`` 推进；平台封顶 1000 条 / 50 页。
"""

from __future__ import annotations

import json
import time
import urllib.parse

from webui.logging_setup import get_logger
from webui.qiancheng.list_parser import filter_page_items

logger = get_logger(__name__)

DEFAULT_PAGE_INTERVAL_SECONDS = 1.2

PLATFORM_CAP_PAGES = 50

LIST_FIXTURE_VERSION = "qiancheng-list-v1"

LIST_EMPTY_MARKER = "qiancheng_job_items_empty"

_RATE_MARKERS = ("访问过于频繁", "请求过于频繁", "操作频繁", "too many requests")

_VERIFY_MARKERS = (
    "acw_sc__v2", "访问验证", "人机验证", "安全验证", "请完成验证",
    "拖动滑块", "滑动验证", "captcha", "geetest",
)

_BLOCK_MARKERS = ("访问被拒绝", "禁止访问", "已被封禁", "403 forbidden", "http 403")

_LOGIN_WALL_MARKERS = ("请登录后查看", "登录后查看更多", "登录查看完整", "请先登录")

_PREFLIGHT_JS = """
(function () {
  try {
    var text = (document.body && document.body.innerText || '').slice(0, 4000);
    var html = (document.documentElement && document.documentElement.innerHTML || '').slice(0, 8000);
    return {url: location.href, text: text, html: html};
  } catch (e) { return {url: location.href, text: '', html: ''}; }
})()
"""


def _text_of(value: object) -> str:
    return value if isinstance(value, str) else ""


def _json_literal(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _page_ready(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    url = _text_of(payload.get("url"))
    text = _text_of(payload.get("text")).strip()
    return "51job.com" in url and len(text) >= 20


def classify_page_payload(payload: object) -> str:
    """页面正文 → 平台信号（验证/限流/封禁/登录墙）。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    text = _text_of(payload.get("text"))
    html = _text_of(payload.get("html"))
    combined = text + " " + html
    lowered = combined.lower()
    url = _text_of(payload.get("url")).lower()
    if any(marker.lower() in lowered for marker in _BLOCK_MARKERS):
        return "blocked"
    if any(marker in combined for marker in _RATE_MARKERS):
        return "rate_limited"
    if any(marker.lower() in lowered for marker in _VERIFY_MARKERS):
        return "verification"
    if "login.51job.com" in url:
        # 游客搜索页本身可能带「登录后查看更多」引导文案；页面级预检只认
        # 真正跳到登录域的 URL，避免把游客态误判成登录墙。列表响应仍按
        # 正文文案识别登录墙。
        return "login_wall"
    return "ok"


def classify_list_payload(payload: object) -> str:
    """列表响应 → 平台信号；``status`` 必须为字符串 ``"1"``。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    text = _text_of(payload.get("text"))
    url = _text_of(payload.get("url"))
    lowered = (text + " " + url).lower()
    if any(marker.lower() in lowered for marker in _BLOCK_MARKERS):
        return "blocked"
    if any(marker in text for marker in _RATE_MARKERS):
        return "rate_limited"
    if any(marker.lower() in lowered for marker in _VERIFY_MARKERS):
        return "verification"
    if "login.51job.com" in lowered or any(marker in text for marker in _LOGIN_WALL_MARKERS):
        return "login_wall"
    if "resultbody" not in payload:
        if text.strip():
            return "invalid_output"
        return "invalid_output"
    status = payload.get("status")
    if status != "1":
        return "invalid_output"
    resultbody = payload.get("resultbody")
    job = resultbody.get("job") if isinstance(resultbody, dict) else None
    if not isinstance(job, dict) or not isinstance(job.get("items"), list):
        return "invalid_output"
    return "ok"


def preflight(cdp_port: int, *, evaluate=None, sleeper=None, cancel_check=None) -> str:
    """检查前程无忧页面可达与验证状态；游客态通过。"""
    del cancel_check
    sleep = sleeper or time.sleep
    try:
        if evaluate is None:
            from scripts.qiancheng import cdp

            session = cdp.open_page_session(int(cdp_port))
            try:
                payload = session.evaluate(_PREFLIGHT_JS)
                if not _page_ready(payload):
                    session.navigate(cdp.QIANCHENG_HOME_URL)
                    for _ in range(10):
                        sleep(0.5)
                        payload = session.evaluate(_PREFLIGHT_JS)
                        if _page_ready(payload):
                            break
            finally:
                session.close()
        else:
            payload = evaluate(_PREFLIGHT_JS)
    except (OSError, RuntimeError, TimeoutError):
        logger.debug("前程无忧预检页面不可达", exc_info=True)
        return "cdp_unreachable"
    signal = classify_page_payload(payload)
    if signal == "ok":
        return "ok" if _page_ready(payload) else "invalid_output"
    return signal


def _city_param(plan: dict) -> str:
    city = plan.get("city") if isinstance(plan.get("city"), dict) else {}
    return str(city.get("platform_code") or "").strip()


def build_list_url(
    plan: dict, remote_params: dict | None, page_num: int,
) -> str:
    """构造列表接口绝对 URL（页内同源请求用）。"""
    params: list[tuple[str, str]] = [
        ("api_key", "51job"),
        ("timestamp", str(int(time.time() * 1000))),
        ("keyword", str(plan.get("keyword") or "")),
        ("searchType", "2"),
        ("function", ""),
        ("industry", ""),
        ("jobArea", _city_param(plan)),
        ("jobArea2", ""),
        ("landmark", ""),
        ("metro", ""),
        ("salary", ""),
        ("workYear", ""),
        ("degree", ""),
        ("companyType", ""),
        ("companySize", ""),
        ("jobType", ""),
        ("jobTerm", ""),
        ("issueDate", ""),
        ("sortType", "0"),
        ("pageNum", str(max(1, int(page_num)))),
        ("pageSize", str(int(plan.get("page_size") or 20))),
        ("requestId", ""),
        ("keywordType", "2"),
        ("source", "1"),
        ("pageCode", "sou"),
        ("scene", "7"),
    ]
    base_keys = {key for key, _value in params}
    merged = dict(params)
    for key, value in (remote_params or {}).items():
        text = str(value or "")
        if not text:
            continue
        if str(key) in base_keys:
            merged[str(key)] = text
    extra = [
        (str(key), str(value))
        for key, value in (remote_params or {}).items()
        if str(value or "") and str(key) not in base_keys
    ]
    ordered = [(key, value) for key, value in merged.items() if value != ""] + extra
    return "https://we.51job.com/api/job/search-pc?" + urllib.parse.urlencode(ordered)


def build_fetch_expression(url: str) -> str:
    """页内同源 GET 表达式（credentials include，仅 GET）。"""
    return f"""
(function () {{
  var url = {_json_literal(url)};
  return fetch(url, {{
    method: "GET",
    credentials: "include",
    headers: {{"Accept": "application/json, text/plain, */*"}}
  }}).then(function (resp) {{
    return resp.text().then(function (body) {{
      var data = null;
      try {{ data = JSON.parse(body); }} catch (e) {{ data = null; }}
      if (data && typeof data === "object") {{
        data.url = resp.url || url;
        return data;
      }}
      return {{url: resp.url || url, text: String(body || "").slice(0, 4000)}};
    }});
  }});
}})()
"""


def _default_sleeper(seconds: float, cancel_check=None) -> None:
    deadline = time.time() + max(0.0, float(seconds))
    while time.time() < deadline:
        if cancel_check is not None and cancel_check():
            return
        time.sleep(min(0.2, max(0.0, deadline - time.time())))


def _wait_page_ready(session, home_url: str, attempts: int = 10) -> None:
    if _page_ready(session.evaluate(_PREFLIGHT_JS)):
        return
    session.navigate(home_url)
    for _ in range(attempts):
        time.sleep(0.5)
        if _page_ready(session.evaluate(_PREFLIGHT_JS)):
            return


def _page_counts() -> dict:
    return {
        "page_raw": 0,
        "promotion_filtered": 0,
        "expired_filtered": 0,
        "duplicate_filtered": 0,
        "invalid_row_skipped": 0,
        "page_accepted": 0,
    }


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
    """按 ``pageNum`` 逐页拉取并过滤；返回 signal/jobs/页证据/计数/终止原因。"""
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
            from scripts.qiancheng import cdp

            session = cdp.open_page_session(int(plan.get("cdp_port") or cdp.DEFAULT_CDP_PORT))
            _wait_page_ready(session, cdp.QIANCHENG_HOME_URL)
            evaluate = session.evaluate
        return _run_pages(
            plan=plan, evaluate=evaluate,
            target_pages=target_pages, start_page=start_page,
            existing_jobs=existing_jobs if isinstance(existing_jobs, list) else [],
            remote_params=remote_params, sleep_fn=sleep_fn,
            on_page_completed=on_page_completed, cancel_check=cancel_check,
            page_interval=page_interval,
        )
    finally:
        if session is not None:
            session.close()


def build_plan_runner(*, cancel_check, sleeper, min_page_interval):
    """把 source 的取消/睡眠钩子绑进 ``run_search_plan`` 的关键字参数。

    ``run_search_plan`` 的页回调、取消探针和页间隔都是关键字参数，plan 里
    的同名键只是 source 内部中转，不能指望 runner 自己读取。
    """
    def _runner(plan_item):
        return run_search_plan(
            plan_item,
            on_page_completed=plan_item.get("on_page_completed"),
            cancel_check=cancel_check,
            sleeper=sleeper,
            page_interval=float(plan_item.get("page_interval") or min_page_interval),
        )

    return _runner


def _extract_items(payload: dict) -> tuple[list, int]:
    resultbody = payload.get("resultbody")
    job = (resultbody or {}).get("job") if isinstance(resultbody, dict) else None
    if not isinstance(job, dict):
        return [], 0
    items = job.get("items")
    total = job.get("totalCount")
    try:
        total_count = int(total or 0)
    except (TypeError, ValueError):
        total_count = 0
    return items if isinstance(items, list) else [], total_count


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
    page_num = start_page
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
        url = build_list_url(plan, remote_params, page_num)
        payload = evaluate(build_fetch_expression(url))
        signal = classify_list_payload(payload)
        if signal != "ok":
            break
        items, total_count = _extract_items(payload)
        raw_keys = [
            str(item.get("jobId") or "").strip()
            for item in items if isinstance(item, dict)
        ]
        prior_seen = set(seen)
        page_jobs, counts = filter_page_items(items, seen_job_ids=seen)
        for key in counts:
            totals[key] = totals.get(key, 0) + counts[key]
        jobs.extend(page_jobs)
        all_seen = bool(raw_keys) and all(key and key in prior_seen for key in raw_keys)
        if page_num >= target_pages and items:
            stop_reason = "target_pages_reached"
            scope_complete = True
        elif not items:
            if page_num > PLATFORM_CAP_PAGES:
                stop_reason = "platform_limit"
                platform_cap = True
            else:
                stop_reason = "empty_page"
            source_exhausted = True
            scope_complete = True
        elif all_seen:
            stop_reason = "all_seen_page"
            source_exhausted = True
            scope_complete = True
        elif page_num >= PLATFORM_CAP_PAGES:
            # totalCount 封顶 1000 只说明平台可检索总量上限，前 50 页仍可取；
            # 只有真正翻到第 50 页才停止，不能在第 1 页就放弃后续页。
            stop_reason = "platform_limit"
            platform_cap = True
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
            "status": str(payload.get("status") or ""),
            "total_count": total_count,
            "platform_cap": platform_cap,
        }
        page_evidence.append(event)
        if on_page_completed is not None:
            on_page_completed(event)
        if stop_reason:
            break
        page_num += 1
        sleep_fn(page_interval)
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
