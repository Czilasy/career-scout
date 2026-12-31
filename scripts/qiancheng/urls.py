# -*- coding: utf-8 -*-
"""前程无忧 URL 归一与计划输入 hash（052 私有树枝）。

只接受官方域名 ``jobs.51job.com`` / ``we.51job.com``；详情链接统一归一到
``https://jobs.51job.com/<城市>/<id>.html``，剥离追踪 query/hash。
"""

from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import quote, urlsplit

QIANCHENG_ALLOWED_HOSTS = frozenset({"jobs.51job.com", "we.51job.com"})

_DETAIL_PATH_RE = re.compile(r"^/([A-Za-z0-9_-]+)/(\d+)\.html$")


def normalize_qiancheng_job_url(raw: str) -> str:
    """前程无忧岗位链接归一；非官方域名/非详情路径返回空串。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.startswith("//"):
        text = "https:" + text
    elif text.startswith("/"):
        text = "https://jobs.51job.com" + text
    try:
        parsed = urlsplit(text)
    except ValueError:
        return ""
    scheme = parsed.scheme.lower()
    if scheme == "http":
        scheme = "https"
    elif scheme != "https":
        return ""
    if parsed.username or parsed.password:
        return ""
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in QIANCHENG_ALLOWED_HOSTS:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port not in (None, 443):
        return ""
    match = _DETAIL_PATH_RE.match(parsed.path or "")
    if not match:
        return ""
    city_slug, job_id = match.group(1), match.group(2)
    return f"https://jobs.51job.com/{city_slug}/{job_id}.html"


def build_qiancheng_job_url(city_slug: str, job_id: str) -> str:
    """按官方详情路径构造链接；参数缺失返回空串。"""
    slug = str(city_slug or "").strip().strip("/")
    ident = str(job_id or "").strip()
    if not slug or not ident.isdigit():
        return ""
    return normalize_qiancheng_job_url(
        f"https://jobs.51job.com/{quote(slug, safe='')}/{ident}.html"
    )


def derive_city_slug_from_href(raw: str) -> str:
    """从官方详情链接里取城市 slug；非官方域名取不到返回空串。"""
    text = str(raw or "").strip()
    if text.startswith("//"):
        text = "https:" + text
    try:
        parsed = urlsplit(text)
    except ValueError:
        return ""
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in QIANCHENG_ALLOWED_HOSTS:
        return ""
    match = _DETAIL_PATH_RE.match(parsed.path or "")
    return match.group(1) if match else ""


def compute_qiancheng_plan_hash(plan_item: dict, target_pages: int) -> str:
    """计划输入 hash：不含续抓字段，只覆盖决定搜索范围的输入。"""
    payload = {
        "platform": "qiancheng",
        "keyword": str(plan_item.get("keyword") or "").strip(),
        "city": plan_item.get("city") or {},
        "route_city_code": str(plan_item.get("route_city_code") or ""),
        "target_pages": int(target_pages),
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
