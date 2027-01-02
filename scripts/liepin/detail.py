# -*- coding: utf-8 -*-
"""猎聘详情页后台标签读取（054 私有树枝）。

直接以详情 URL 新建后台标签（``/json/new?url=``），读取当前岗位字段与 JD 后关闭；
不脚本跳转，不提交任何写操作。当前岗位字段只用 ``.job-apply-container`` 作用域，
避免取到页面底部推荐岗位区字段。
"""

from __future__ import annotations

import time

from scripts.liepin.urls import normalize_liepin_job_url

DETAIL_JS = r"""
(function () {
  try {
    var root = document.querySelector('.job-apply-container');
    var intro = document.querySelector('.job-intro-container');
    var jdEl = intro ? intro.querySelector('[data-selector="job-intro-content"]') : null;
    var txt = function (scope, sel) {
      if (!scope) return '';
      var el = scope.querySelector(sel);
      return el ? (el.innerText || '').trim() : '';
    };
    var ld = null;
    try {
      var nodes = document.querySelectorAll('script[type="application/ld+json"]');
      for (var i = 0; i < nodes.length; i++) {
        try {
          var parsed = JSON.parse(nodes[i].textContent || 'null');
          if (parsed && parsed['@type'] === 'JobPosting') { ld = parsed; break; }
        } catch (e) {}
      }
    } catch (e) { ld = null; }
    var bodyText = (document.body && document.body.innerText || '');
    var href = location.href || '';
    var aboutBlank = !href || href === 'about:blank';
    return {
      url: href,
      readyState: document.readyState,
      title: txt(root, '.job-title'),
      salary: txt(root, '.salary'),
      properties: txt(root, '.job-properties'),
      jdText: jdEl ? (jdEl.innerText || '').trim() : '',
      jsonLdDescription: ld && ld.description ? String(ld.description) : '',
      hasLoginWall: /登录后查看|请先登录|扫码登录/.test(bodyText) || href.indexOf('wow.liepin.com') >= 0 || href.indexOf('/login') >= 0,
      hasVerification: /请完成验证|安全验证|人机验证|滑动验证|访问验证|验证码|captcha/i.test(bodyText) || href.indexOf('safe.liepin.com') >= 0 || href.indexOf('captcha') >= 0,
      aboutBlank: aboutBlank
    };
  } catch (e) {
    return {url: '', readyState: '', title: '', salary: '', properties: '', jdText: '', jsonLdDescription: '',
            hasLoginWall: false, hasVerification: false, aboutBlank: true, error: String(e)};
  }
})()
"""


def _detail_ready(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    url = str(payload.get("url") or "")
    ready = str(payload.get("readyState") or "")
    if "about:blank" in url or not url:
        return True
    return ready == "complete" and "liepin.com" in url


def fetch_detail_payload(
    cdp_port: int,
    url: str,
    *,
    sleeper=None,
    cancel_check=None,
    attempts: int = 20,
) -> tuple[str, dict]:
    """直接新建后台标签读取详情；返回 ``(signal, payload)``。"""
    from webui.liepin.detail_parser import classify_detail_payload
    from scripts.liepin import cdp

    sleep = sleeper or time.sleep
    session = None
    payload: dict | None = None
    blank_streak = 0
    try:
        session = cdp.open_background_tab(int(cdp_port), url)
        for _ in range(max(1, attempts)):
            if cancel_check is not None and cancel_check():
                return "cancelled", {}
            try:
                payload = session.evaluate(DETAIL_JS)
            except (RuntimeError, TimeoutError, OSError):
                payload = None
            if isinstance(payload, dict):
                state = classify_detail_payload(payload)
                if state in ("verification", "login_wall", "rate_limited", "blocked"):
                    return state, payload
                if state == "about_blank":
                    # 新建后台标签最初可能短暂处于 about:blank，随后才完成目标 URL 的导航；
                    # 连续多次仍是空白才判定为反调试/空白页信号。
                    blank_streak += 1
                    if blank_streak >= 4:
                        return state, payload
                    sleep(0.5)
                    continue
                blank_streak = 0
                if _detail_ready(payload) and (payload.get("jdText") or payload.get("jsonLdDescription") or payload.get("title")):
                    return "ok", payload
            sleep(0.5)
    except (OSError, RuntimeError, TimeoutError, ValueError):
        return "cdp_unreachable", {}
    finally:
        if session is not None:
            session.close()
    if isinstance(payload, dict):
        state = classify_detail_payload(payload)
        return (state, payload) if state != "ok" else ("timeout", payload)
    return "timeout", {}


def build_detail_runner(*, sleeper=None, cancel_check=None):
    """构造 source 使用的详情读取 runner：输入 job，返回 ``(signal, payload)``。"""

    def _runner(job: dict, *, cdp_port: int):
        url = normalize_liepin_job_url(
            str((job or {}).get("canonical_url") or (job or {}).get("source_url") or "")
        )
        if not url:
            return "invalid_output", {}
        return fetch_detail_payload(
            int(cdp_port), url, sleeper=sleeper, cancel_check=cancel_check,
        )

    return _runner
