# -*- coding: utf-8 -*-
"""猎聘 URL 归一与计划输入 hash（054 私有树枝）。

只接受官方域名 ``www.liepin.com`` / ``liepin.com``；详情链接形态：
- 企业职位（jobKind=2）：``https://www.liepin.com/job/19<jobId>.shtml``
- 猎头职位（jobKind=1）：``https://www.liepin.com/a/<jobId>.shtml``
"""

from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import quote, urlsplit

LIEPIN_ALLOWED_HOSTS = frozenset({"www.liepin.com", "liepin.com"})

_JOB_PATH_RE = re.compile(r"^/job/19\d+\.shtml$")
_HEADHUNTER_PATH_RE = re.compile(r"^/a/\d+\.shtml$")


def _canonical_path(path: str) -> str:
    if _JOB_PATH_RE.match(path) or _HEADHUNTER_PATH_RE.match(path):
        return path
    return ""


def normalize_liepin_job_url(raw: str) -> str:
    """猎聘岗位链接归一；非官方域名/非详情路径返回空串。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.startswith("//"):
        text = "https:" + text
    elif text.startswith("/"):
        text = "https://www.liepin.com" + text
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
    if host not in LIEPIN_ALLOWED_HOSTS:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port not in (None, 443):
        return ""
    path = _canonical_path(parsed.path or "")
    if not path:
        return ""
    return f"https://www.liepin.com{path}"


def build_liepin_job_url(job_id: str, job_kind: str = "2") -> str:
    """按官方详情路径构造链接；参数缺失返回空串。"""
    ident = str(job_id or "").strip()
    if not ident.isdigit():
        return ""
    if str(job_kind or "2").strip() == "1":
        return normalize_liepin_job_url(f"https://www.liepin.com/a/{ident}.shtml")
    return normalize_liepin_job_url(
        f"https://www.liepin.com/job/{quote('19' + ident, safe='')}.shtml"
    )


def compute_liepin_plan_hash(plan_item: dict, target_pages: int) -> str:
    """计划输入 hash：不含续抓字段，只覆盖决定搜索范围的输入。"""
    payload = {
        "platform": "liepin",
        "keyword": str(plan_item.get("keyword") or "").strip(),
        "city": plan_item.get("city") or {},
        "route_city_code": str(plan_item.get("route_city_code") or ""),
        "target_pages": int(target_pages),
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
