# -*- coding: utf-8 -*-
"""猎聘 CDP 原语（054 私有树枝）。

只依赖标准库与既有第三方 ``websocket`` 包；不 import 其他平台脚本。
猎聘页面存在反调试（脚本跳转会被置为 ``about:blank``），因此搜索页与详情页都
必须通过 ``/json/new?url=<encoded>`` 直接以目标 URL 新建标签，禁止脚本导航。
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

DEFAULT_CDP_PORT = 9226

LIEPIN_HOST_SUFFIX = ".liepin.com"

LIEPIN_HOME_URL = "https://www.liepin.com/zhaopin/"


def is_liepin_page_url(url: str | None) -> bool:
    """URL 是否属于猎聘官方域（liepin.com 及子域）。"""
    host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower().rstrip(".")
    return host == "liepin.com" or host.endswith(LIEPIN_HOST_SUFFIX)


def _http_json(port: int, path: str, *, method: str = "GET") -> Any:
    url = f"http://127.0.0.1:{port}{path}"
    request = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _http_close(port: int, path: str) -> None:
    url = f"http://127.0.0.1:{port}{path}"
    for method in ("GET", "PUT"):
        try:
            request = urllib.request.Request(url, method=method)
            with urllib.request.urlopen(request, timeout=8) as response:
                response.read()
            return
        except Exception:
            continue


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
    """一个页级 CDP 会话（求值与后台标签关闭）。"""

    def __init__(self, port: int, ws: Any, target_id: str = ""):
        self.port = int(port)
        self._ws = ws
        self.target_id = target_id

    def evaluate(self, expression: str) -> Any:
        return evaluate(self._ws, expression)

    def close(self) -> None:
        try:
            self._ws.close()
        except Exception:
            logger.debug("猎聘 CDP 会话关闭失败（best-effort 忽略）", exc_info=True)
        if self.target_id:
            try:
                _http_close(
                    self.port,
                    f"/json/close/{urllib.parse.quote(self.target_id, safe='')}",
                )
            except Exception:
                logger.debug("猎聘后台标签关闭请求失败（best-effort 忽略）", exc_info=True)


def _find_page(port: int, *, create: bool = True) -> dict:
    pages = _http_json(port, "/json/list")
    if isinstance(pages, list):
        candidates = [
            page for page in pages
            if page.get("type") == "page"
            and is_liepin_page_url(page.get("url"))
            and "/zhaopin" in str(page.get("url") or "")
        ]
        if candidates:
            return candidates[0]
    if not create:
        raise RuntimeError("no_liepin_page")
    # 直接以目标 URL 新建标签；脚本跳转会被反调试置为 about:blank。
    encoded = urllib.parse.quote(LIEPIN_HOME_URL, safe="")
    page = _http_json(port, f"/json/new?{encoded}", method="PUT")
    if not isinstance(page, dict) or not page.get("webSocketDebuggerUrl"):
        raise RuntimeError("no_liepin_page")
    return page


def open_page_session(port: int, *, create: bool = True) -> CdpPageSession:
    """连接（或直接新建）猎聘搜索页并返回页级会话。"""
    import websocket  # type: ignore

    page = _find_page(port, create=create)
    ws_url = page.get("webSocketDebuggerUrl")
    if not ws_url:
        raise RuntimeError("no_ws_url")
    ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True)
    ws.settimeout(1)
    return CdpPageSession(port, ws)


def open_background_tab(port: int, url: str = "") -> CdpPageSession:
    """直接以目标 URL 新建后台标签并连接（不占用用户当前标签）。"""
    import websocket  # type: ignore

    target = str(url or "").strip()
    if not target:
        raise ValueError("url_required")
    encoded = urllib.parse.quote(target, safe="")
    page = _http_json(port, f"/json/new?{encoded}", method="PUT")
    if not isinstance(page, dict) or not page.get("webSocketDebuggerUrl"):
        raise RuntimeError("create_target_failed")
    ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
    ws.settimeout(1)
    return CdpPageSession(port, ws, str(page.get("id") or ""))
