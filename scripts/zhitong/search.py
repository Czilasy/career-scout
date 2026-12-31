# -*- coding: utf-8 -*-
"""智通列表预检与分页 runner（051 私有树枝）。

只在已登录的智通页面内发同源 ``GET /s/result``，不读取搜索页 HTML，
不拼接 BOSS/智联参数；翻页终止基于原始 ``posItems`` 与页码，不基于过滤后剩余数。
"""

from __future__ import annotations

import json
import time
from urllib.parse import urlencode

from webui.logging_setup import get_logger
from webui.zhitong import filters as zt_filters
from webui.zhitong.list_parser import filter_page_items

logger = get_logger(__name__)

DEFAULT_PAGE_INTERVAL_SECONDS = 1.2

LIST_FIXTURE_VERSION = "zhitong-list-v1"

LIST_EMPTY_MARKER = "zhitong_pos_items_empty"

_RATE_MARKERS = ("访问过于频繁", "请求过于频繁", "操作频繁", "too many requests")

_VERIFY_MARKERS = ("geetest", "人机验证", "安全验证", "请完成验证", "拖动滑块", "captcha")

_BLOCK_MARKERS = ("访问被拒绝", "禁止访问", "已被封禁", "403 forbidden", "http 403")

_LOGIN_MARKERS = (
    "请登录", "登录后查看", "扫码登录", "账号登录", "立即登录",
    # 未登录首页头部/表单的稳定组合文案；已登录页不含这两段。
    "登录/注册 企业登录", "求职者登录/注册",
)

_PREFLIGHT_JS = """
(function () {
  try {
    var text = (document.body && document.body.innerText || '').slice(0, 4000);
    var loginFlag = document.body ? document.body.getAttribute('data-login') : null;
    return {url: location.href, text: text, loginFlag: loginFlag};
  } catch (e) { return {url: location.href, text: '', loginFlag: null}; }
})()
"""


def _json_literal(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _text_of(value: object) -> str:
    return value if isinstance(value, str) else ""


def classify_page_payload(payload: object) -> str:
    """页内响应 → 平台信号（登录/风控/限流/封禁/结构异常）。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    text = _text_of(payload.get("text")) + " " + _text_of(payload.get("msg"))
    url = _text_of(payload.get("url"))
    lowered = text.lower()
    if any(marker.lower() in lowered for marker in _BLOCK_MARKERS):
        return "blocked"
    if "/limit/access/third" in url or str(payload.get("code") or "") == "600":
        return "rate_limited"
    if any(marker in text for marker in _RATE_MARKERS):
        return "rate_limited"
    if any(marker.lower() in lowered for marker in _VERIFY_MARKERS):
        return "verification"
    if payload.get("loginFlag") not in (None, "true") or any(
        marker in text for marker in _LOGIN_MARKERS
    ):
        return "not_logged_in"
    if not isinstance(payload.get("posData"), dict):
        return "invalid_output"
    return "ok"


def _page_ready(payload: object) -> bool:
    """预检页已落到智通站点且正文加载完成；空白页/加载中不算可判定。"""
    if not isinstance(payload, dict):
        return False
    url = _text_of(payload.get("url"))
    text = _text_of(payload.get("text")).strip()
    return "job5156.com" in url and len(text) >= 20


def preflight(cdp_port: int, *, evaluate=None, sleeper=None, cancel_check=None) -> str:
    """检查智通页面可达与登录态；返回信号字符串。"""
    del cancel_check
    sleep = sleeper or time.sleep
    try:
        if evaluate is None:
            from scripts.zhitong import cdp

            session = cdp.open_page_session(int(cdp_port))
            try:
                payload = session.evaluate(_PREFLIGHT_JS)
                if not _page_ready(payload):
                    # 刚拉起的浏览器常停在 about:blank 或尚在加载；先导航到
                    # 智通首页并轮询到正文可用，避免把空白页误判成已登录。
                    session.navigate(cdp.ZHITONG_HOME_URL)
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
        logger.debug("智通预检页面不可达", exc_info=True)
        return "cdp_unreachable"
    signal = classify_page_payload(payload)
    if signal == "invalid_output":
        # 已加载的智通页面没有 posData 属正常；空白/加载中页面必须失败，
        # 不能当作已登录放行去抓游客结果。
        return "ok" if _page_ready(payload) else "invalid_output"
    if signal == "ok":
        return "ok" if _page_ready(payload) else "invalid_output"
    return signal


def _city_param(plan: dict) -> str:
    city = plan.get("city") if isinstance(plan.get("city"), dict) else {}
    code = str(city.get("platform_code") or "").strip()
    return "" if code == zt_filters.ZHITONG_NATIONWIDE_CODE else code


def build_result_url(
    plan: dict, remote_params: dict | None, pn: int,
) -> str:
    """构造 ``/s/result`` 相对 URL（基础参数 + 白名单筛选参数）。"""
    city = _city_param(plan)
    area_id = str(plan.get("area_id") or "").strip()
    params: list[tuple[str, str]] = [
        ("keyword", str(plan.get("keyword") or "")),
        ("searchKeywordFrom", "1"),
        ("dataVersion", ""),
        ("pn", str(max(1, int(pn)))),
        ("pageSize", str(int(plan.get("page_size") or 20))),
        ("city", city),
    ]
    if area_id:
        params.append(("areaIdList", area_id))
        params.append(("locationList", area_id))
    else:
        params.append(("locationList", city))
    for key, value in (remote_params or {}).items():
        if key in zt_filters.REMOTE_PARAM_KEYS and str(value or ""):
            params.append((key, str(value)))
    return "/s/result?" + urlencode(params)


def build_fetch_expression(url: str) -> str:
    """页内同源 GET 表达式（credentials include + isAsync 头，仅 GET）。"""
    return f"""
(function () {{
  var url = {_json_literal(url)};
  return fetch(url, {{
    method: "GET",
    credentials: "include",
    headers: {{"isAsync": "true"}}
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
    import time

    deadline = time.time() + max(0.0, float(seconds))
    while time.time() < deadline:
        if cancel_check is not None and cancel_check():
            return
        time.sleep(min(0.2, max(0.0, deadline - time.time())))


def _wait_page_ready(session, home_url: str, attempts: int = 10) -> None:
    """确保页面已落到智通站点且正文可用，否则先导航再轮询。"""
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
        "irrelevant_filtered": 0,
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
    """按 ``pn`` 逐页拉取并过滤；返回 signal/jobs/页证据/计数/终止原因。"""
    del cdp_port  # 端口由 source 注入的 evaluate/runner 负责，纯离线测试不需要
    remote_params = plan.get("remote_params")
    if not isinstance(remote_params, dict):
        remote_params = {}
    keyword = str(plan.get("keyword") or "")
    target_pages = max(1, int(plan.get("target_pages") or 1))
    start_page = max(1, int(plan.get("start_page") or 1))
    existing_jobs = plan.get("existing_jobs")
    sleep_fn = sleeper or _default_sleeper
    session = None
    try:
        if evaluate is None:
            from scripts.zhitong import cdp

            session = cdp.open_page_session(int(plan.get("cdp_port") or cdp.DEFAULT_CDP_PORT))
            # 新建标签刚拉起时常停在 about:blank；相对 /s/result 会直接
            # "Failed to parse URL"，必须先落到站点并等正文可用再发请求。
            _wait_page_ready(session, cdp.ZHITONG_HOME_URL)
            evaluate = session.evaluate
        return _run_pages(
            plan=plan, evaluate=evaluate, keyword=keyword,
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


def _run_pages(
    *, plan, evaluate, keyword, target_pages, start_page, existing_jobs,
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
    pn = start_page
    if pn > target_pages:
        return {
            "signal": "ok",
            "jobs": [],
            "page_evidence": [],
            "quality_counts": totals,
            "stop_reason": "target_pages_reached",
            "source_exhausted": False,
            "scope_complete": True,
        }
    while True:
        if cancel_check is not None and cancel_check():
            stop_reason = "cancelled"
            break
        url = build_result_url(plan, remote_params, pn)
        payload = evaluate(build_fetch_expression(url))
        signal = classify_page_payload(payload)
        if signal != "ok":
            break
        pos_data = payload.get("posData") if isinstance(payload, dict) else {}
        if not isinstance(pos_data, dict):
            signal = "invalid_output"
            break
        items = pos_data.get("posItems")
        items = items if isinstance(items, list) else []
        raw_keys = [
            str(item.get("positionKey") or "").strip()
            for item in items if isinstance(item, dict)
        ]
        prior_seen = set(seen)
        page_jobs, counts = filter_page_items(
            items, keyword, seen_position_keys=seen,
        )
        for key in counts:
            totals[key] = totals.get(key, 0) + counts[key]
        jobs.extend(page_jobs)
        page_count = 0
        try:
            page_count = int(pos_data.get("pageCount") or 0)
        except (TypeError, ValueError):
            page_count = 0
        all_seen = bool(raw_keys) and all(key and key in prior_seen for key in raw_keys)
        if pn >= target_pages:
            stop_reason = "target_pages_reached"
            scope_complete = True
        elif page_count and pn >= page_count:
            stop_reason = "page_count_reached"
            source_exhausted = True
            scope_complete = True
        elif not items:
            stop_reason = "empty_page"
            source_exhausted = True
            scope_complete = True
        elif all_seen:
            stop_reason = "all_seen_page"
            source_exhausted = True
            scope_complete = True
        event = {
            "page": pn,
            "resume_page": pn + 1,
            "target_pages": target_pages,
            "jobs_count": len(page_jobs),
            "jobs_snapshot": page_jobs,
            "has_more": not bool(stop_reason),
            "source_exhausted": source_exhausted,
            "scope_complete": scope_complete,
            "stop_reason": stop_reason or None,
            "counts": dict(counts),
        }
        page_evidence.append(event)
        if on_page_completed is not None:
            on_page_completed(event)
        if stop_reason:
            break
        pn += 1
        sleep_fn(page_interval)
    return {
        "signal": signal,
        "jobs": jobs,
        "page_evidence": page_evidence,
        "quality_counts": totals,
        "stop_reason": stop_reason or ("failed" if signal != "ok" else "cancelled"),
        "source_exhausted": source_exhausted,
        "scope_complete": scope_complete,
    }
