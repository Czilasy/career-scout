# -*- coding: utf-8 -*-
"""前程无忧 CDP 原语（052 私有树枝）。

只依赖标准库与既有第三方 ``websocket`` 包；不 import 其他平台脚本。
"""

from __future__ import annotations

import json
import random
import time
import urllib.parse
import urllib.request
from typing import Any

from webui.logging_setup import get_logger

logger = get_logger(__name__)

DEFAULT_CDP_PORT = 9225

QIANCHENG_HOST_SUFFIX = ".51job.com"

QIANCHENG_HOME_URL = "https://we.51job.com/pc/search"


def is_qiancheng_page_url(url: str | None) -> bool:
    """URL 是否属于前程无忧域（51job.com 及子域）。"""
    host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower().rstrip(".")
    return host == "51job.com" or host.endswith(QIANCHENG_HOST_SUFFIX)


def _http_json(port: int, path: str, *, method: str = "GET") -> Any:
    url = f"http://127.0.0.1:{port}{path}"
    request = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def _http_close(port: int, path: str) -> None:
    url = f"http://127.0.0.1:{port}{path}"
    request = urllib.request.Request(url, method="PUT")
    with urllib.request.urlopen(request, timeout=8) as response:
        response.read()


def _send(ws: Any, method: str, params: dict | None = None) -> dict:
    message_id = int(time.time() * 1000) % 100000 + random.randint(1, 999)
    ws.send(json.dumps({"id": message_id, "method": method, "params": params or {}}))
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            raw = ws.recv()
        except Exception:
            continue
        message = json.loads(raw)
        if message.get("id") == message_id:
            if "error" in message:
                raise RuntimeError(str(message["error"]))
            return message.get("result", {})
    raise TimeoutError("cdp_command_timeout")


def evaluate(ws: Any, expression: str) -> Any:
    """执行页内表达式（等待 Promise、按值返回）。"""
    result = _send(ws, "Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": True,
    })
    exception = result.get("exceptionDetails")
    if exception:
        raise RuntimeError(str(exception.get("text") or "evaluate_error"))
    return result.get("result", {}).get("value")


class CdpPageSession:
    """一个页级 CDP 会话（页面查找/新建 + 求值 + 关闭）。"""

    def __init__(self, port: int, ws: Any, target_id: str = ""):
        self.port = int(port)
        self._ws = ws
        self.target_id = target_id

    def evaluate(self, expression: str) -> Any:
        return evaluate(self._ws, expression)

    def navigate(self, url: str) -> None:
        self.evaluate(f"location.href = {json.dumps(url, ensure_ascii=False)}; 'nav'")

    def close(self) -> None:
        try:
            self._ws.close()
        except Exception:
            logger.debug("前程无忧 CDP 会话关闭失败（best-effort 忽略）", exc_info=True)
        if self.target_id:
            try:
                _http_close(
                    self.port,
                    f"/json/close/{urllib.parse.quote(self.target_id, safe='')}",
                )
            except Exception:
                logger.debug("前程无忧后台标签关闭请求失败（best-effort 忽略）", exc_info=True)


def _find_page(port: int, *, create: bool = True) -> dict:
    pages = _http_json(port, "/json/list")
    if isinstance(pages, list):
        for page in pages:
            if page.get("type") == "page" and is_qiancheng_page_url(page.get("url")):
                return page
    if not create:
        raise RuntimeError("no_qiancheng_page")
    encoded = urllib.parse.quote(QIANCHENG_HOME_URL, safe="")
    page = _http_json(port, f"/json/new?{encoded}", method="PUT")
    if not isinstance(page, dict) or not is_qiancheng_page_url(page.get("url")):
        raise RuntimeError("no_qiancheng_page")
    return page


def open_page_session(port: int, *, create: bool = True) -> CdpPageSession:
    """连接（或新建）前程无忧页面并返回页级会话。"""
    import websocket  # type: ignore

    page = _find_page(port, create=create)
    ws_url = page.get("webSocketDebuggerUrl")
    if not ws_url:
        raise RuntimeError("no_ws_url")
    ws = websocket.create_connection(ws_url, timeout=30)
    ws.settimeout(1)
    return CdpPageSession(port, ws)


def open_background_tab(port: int) -> CdpPageSession:
    """后台新建标签并连接其页级会话（不占用用户当前标签）。"""
    import websocket  # type: ignore

    version = _http_json(port, "/json/version")
    browser_ws_url = version.get("webSocketDebuggerUrl")
    if not browser_ws_url:
        raise RuntimeError("no_browser_ws_url")
    browser_ws = websocket.create_connection(browser_ws_url, timeout=15)
    browser_ws.settimeout(1)
    try:
        target_id = _send(browser_ws, "Target.createTarget", {
            "url": "about:blank",
            "background": True,
        }).get("targetId")
    finally:
        try:
            browser_ws.close()
        except Exception:
            logger.debug("前程无忧浏览器级会话关闭失败（best-effort 忽略）", exc_info=True)
    if not target_id:
        raise RuntimeError("create_target_failed")
    page = None
    for entry in _http_json(port, "/json/list") or []:
        if entry.get("id") == target_id:
            page = entry
            break
    if page is None or not page.get("webSocketDebuggerUrl"):
        raise RuntimeError("no_tab_ws_url")
    ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30)
    ws.settimeout(1)
    return CdpPageSession(port, ws, str(target_id))
