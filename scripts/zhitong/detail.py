# -*- coding: utf-8 -*-
"""智通详情后台标签读取与批处理（051 私有树枝）。

每个详情在独立后台标签打开，读取 ``input#pcDetail`` 与 ``pre.pos-desc`` 后关闭；
页面级风控/登录墙信号优先于详情状态机。
"""

from __future__ import annotations

import random

from webui.logging_setup import get_logger
from webui.zhitong.detail_parser import parse_detail_dom

logger = get_logger(__name__)

DEFAULT_DETAIL_TIMEOUT_SECONDS = 25.0

DEFAULT_DETAIL_INTERVAL_SECONDS = 0.8

_READY_JS = """
(function () {
  try {
    var panel = document.querySelector('.geetest_panel, .geetest_holder');
    var detail = document.querySelector('input#pcDetail');
    var login = !!document.querySelector('form[action*="login"], .login-form');
    return !!panel || !!detail || login;
  } catch (e) { return false; }
})()
"""

_EXTRACT_JS = """
(function () {
  function text(sel) {
    var node = document.querySelector(sel);
    return node ? (node.innerText || node.textContent || '').trim() : '';
  }
  function attr(sel, name) {
    var node = document.querySelector(sel);
    return node ? (node.getAttribute(name) || '') : '';
  }
  function list(sel) {
    var nodes = document.querySelectorAll(sel);
    var out = [];
    for (var i = 0; i < nodes.length; i++) {
      var value = (nodes[i].innerText || nodes[i].textContent || '').trim();
      if (value) { out.push(value); }
    }
    return out;
  }
  var detail = document.querySelector('input#pcDetail');
  var bodyText = (document.body && document.body.innerText || '').slice(0, 4000);
  var geetest = !!document.querySelector('.geetest_panel, .geetest_holder');
  var payload = {
    url: location.href,
    text: bodyText,
    verification: geetest,
    rate_limited: location.pathname.indexOf('/limit/access/third') >= 0
      || bodyText.indexOf('访问过于频繁') >= 0,
    login_wall: !!document.querySelector('.login-form')
      || location.pathname.indexOf('/login') >= 0,
    blocked: bodyText.indexOf('访问被拒绝') >= 0 || bodyText.indexOf('已被封禁') >= 0,
    missingContainer: !detail,
    state: detail ? (detail.getAttribute('data-state') || '') : '',
    positionKey: attr('input#pcDetail', 'data-positionkey')
      || attr('input#pcDetail', 'data-poskey'),
    title: text('h1.pos-name') || attr('input#pcDetail', 'data-posname'),
    company: text('.company-name') || attr('input#pcDetail', 'data-comname'),
    salary: text('.pos-salary') || attr('input#pcDetail', 'data-salary'),
    location: text('.pos-location') || attr('input#pcDetail', 'data-location'),
    experience: text('.pos-exp') || attr('input#pcDetail', 'data-experience'),
    degree: text('.pos-degree') || attr('input#pcDetail', 'data-degree'),
    jd: text('pre.pos-desc'),
    activeLabel: attr('input#pcDetail', 'data-activelabel'),
    welfareList: list('ul.welfare-tags li'),
    keywordTags: list('ul.keyword-tags li'),
    companyIndustry: attr('input#pcDetail', 'data-comindustry'),
    companyScale: attr('input#pcDetail', 'data-comscale'),
    companyProperty: attr('input#pcDetail', 'data-comproperty'),
    refreshTimeText: attr('input#pcDetail', 'data-fredatestr'),
    posId: attr('input#pcDetail', 'data-posid'),
    cityName: attr('input#pcDetail', 'data-cityname'),
    townName: attr('input#pcDetail', 'data-townname'),
    cityCode: attr('input#pcDetail', 'data-citycode'),
    urlCityEn: attr('input#pcDetail', 'data-urlcityen')
  };
  return payload;
})()
"""


def _default_sleeper(seconds: float, cancel_event=None) -> None:
    import time

    deadline = time.time() + max(0.0, float(seconds))
    while time.time() < deadline:
        if cancel_event is not None and cancel_event.is_set():
            return
        time.sleep(min(0.2, max(0.0, deadline - time.time())))


def read_detail_payload(
    session, *, sleeper=None, timeout: float = DEFAULT_DETAIL_TIMEOUT_SECONDS,
    interval: float = DEFAULT_DETAIL_INTERVAL_SECONDS,
) -> dict:
    """等待详情容器/风控信号就绪后读取页面载荷。"""
    sleep_fn = sleeper or _default_sleeper
    waited = 0.0
    ready = False
    while waited < timeout:
        try:
            if bool(session.evaluate(_READY_JS)):
                ready = True
                break
        except Exception:
            logger.debug("智通详情就绪探测失败，按未就绪继续等待", exc_info=True)
        sleep_fn(interval)
        waited += interval
    if not ready:
        raise TimeoutError("detail_ready_timeout")
    payload = session.evaluate(_EXTRACT_JS)
    return payload if isinstance(payload, dict) else {}


def fetch_detail_via_cdp(
    job: dict, *, cdp_port: int | None = None, detail_output_path: str | None = None,
    session_factory=None, sleeper=None, timeout: float = DEFAULT_DETAIL_TIMEOUT_SECONDS,
) -> tuple[str, dict]:
    """后台标签读取单条详情；返回 ``(signal, detail)``。"""
    del detail_output_path
    url = str(job.get("canonical_url") or "").strip()
    if not url:
        return "invalid_output", {"_failure_reason": "missing_canonical_url"}
    if session_factory is None:
        from scripts.zhitong import cdp

        def session_factory(port):  # noqa: E306
            return cdp.open_background_tab(port)

    session = None
    try:
        session = session_factory(int(cdp_port or 0))
        session.navigate(url)
        payload = read_detail_payload(session, sleeper=sleeper, timeout=timeout)
        return parse_detail_dom(payload)
    except TimeoutError:
        logger.debug("智通详情读取超时", exc_info=True)
        return "timeout", {}
    except Exception:
        logger.exception("智通详情读取异常（已脱敏）")
        return "unreachable", {}
    finally:
        if session is not None:
            try:
                session.close()
            except Exception:
                logger.debug("智通详情标签关闭失败（best-effort 忽略）", exc_info=True)


def fetch_details_batch_via_cdp(
    jobs: list[dict], *, cdp_port: int | None = None,
    gap_min: float = 0.0, gap_max: float | None = None,
    reset_every: int = 1, session_factory=None, sleeper=None,
    cancel_event=None, on_item_done=None, event_callback=None,
    timeout: float = DEFAULT_DETAIL_TIMEOUT_SECONDS,
) -> list[tuple[str, dict]]:
    """逐条后台标签抓取；条间可中断间隔，取消后剩余项标记 ``skipped``。"""
    del reset_every  # 每条独立新建标签，天然重置导航状态
    sleep_fn = sleeper or _default_sleeper
    low = max(0.0, float(gap_min or 0.0))
    high = max(low, float(gap_max if gap_max is not None else low))
    results: list[tuple[str, dict]] = []
    for index, job in enumerate(jobs):
        if cancel_event is not None and cancel_event.is_set():
            results.extend(("skipped", {}) for _ in jobs[index:])
            break
        signal, detail = fetch_detail_via_cdp(
            job, cdp_port=cdp_port, session_factory=session_factory,
            sleeper=sleeper, timeout=timeout,
        )
        results.append((signal, detail))
        if on_item_done is not None:
            try:
                on_item_done(len(results))
            except Exception:
                logger.debug("智通详情进度回调失败（不阻断）", exc_info=True)
        if event_callback is not None:
            try:
                event_callback()
            except Exception:
                logger.debug("智通详情心跳回调失败（不阻断）", exc_info=True)
        if index + 1 < len(jobs) and high > 0:
            sleep_fn(random.uniform(low, high), cancel_event)
    return results
