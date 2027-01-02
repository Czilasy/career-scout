# -*- coding: utf-8 -*-
"""猎聘详情载荷解析与合并（054 私有树枝）。

详情页经 ``scripts/liepin/detail.py`` 在后台标签直接读取后返回结构化载荷：
- JD 正文：``.job-intro-container [data-selector="job-intro-content"]`` 文本
- 兜底：schema.org ``JobPosting`` JSON-LD 的 description
- 当前岗位字段只用 ``.job-apply-container`` 作用域，避免与底部推荐区串台
"""

from __future__ import annotations

import html
import re

from scripts.liepin.urls import normalize_liepin_job_url

PLATFORM_KEY = "liepin"

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"[ \t\u00a0]+")


def strip_html_text(raw: object) -> str:
    """把 JSON-LD description 中的 HTML 转为可读纯文本。"""
    text = str(raw or "")
    if not text:
        return ""
    text = re.sub(r"(?i)<\s*br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</\s*(p|div|li|h[1-6])\s*>", "\n", text)
    text = _TAG_RE.sub("", text)
    text = html.unescape(text)
    lines = [_SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def classify_detail_payload(payload: object) -> str:
    """详情页载荷 → 平台信号。"""
    if not isinstance(payload, dict):
        return "invalid_output"
    if payload.get("aboutBlank") or payload.get("about_blank"):
        return "about_blank"
    url = str(payload.get("url") or "")
    if str(payload.get("hasVerification") or payload.get("verification")).lower() in (
        "true", "1", "yes"
    ) or payload.get("hasVerification") is True:
        return "verification"
    if str(payload.get("hasLoginWall") or payload.get("loginWall")).lower() in (
        "true", "1", "yes"
    ) or payload.get("hasLoginWall") is True:
        return "login_wall"
    lowered = url.lower()
    if "about:blank" in lowered:
        return "about_blank"
    if "safe.liepin.com" in lowered or "captcha" in lowered:
        return "verification"
    if "wow.liepin.com" in lowered or "/login" in lowered:
        return "login_wall"
    if not url or "liepin.com" not in lowered:
        return "invalid_output"
    if payload.get("pageState") in ("verification", "login_wall", "rate_limited", "blocked"):
        return str(payload.get("pageState"))
    return "ok"


def parse_detail_payload(payload: dict) -> dict:
    """解析详情页载荷；结构异常时抛 ``ValueError``。"""
    if not isinstance(payload, dict):
        raise ValueError("detail_payload_not_dict")
    canonical = normalize_liepin_job_url(str(payload.get("url") or ""))
    if not canonical:
        raise ValueError("detail_url_invalid")
    dom_jd = str(payload.get("jdText") or "").strip()
    jsonld_jd = strip_html_text(payload.get("jsonLdDescription"))
    if dom_jd:
        jd = dom_jd
        source = "dom"
    elif jsonld_jd:
        jd = jsonld_jd
        source = "jsonld"
    else:
        jd = ""
        source = "missing"
    properties = str(payload.get("properties") or "").strip()
    return {
        "platform": PLATFORM_KEY,
        "canonical_url": canonical,
        "job_title": str(payload.get("title") or "").strip(),
        "salary_text": str(payload.get("salary") or "").strip(),
        "properties": properties,
        "jd": jd,
        "jd_excerpt": jd[:200],
        "detail_missing": not bool(jd),
        "detail_source": source,
    }


def merge_detail_into_job(job: dict, parsed_detail: dict) -> dict:
    """把详情解析结果合并进列表岗位副本，不修改输入对象。"""
    if not isinstance(job, dict):
        raise ValueError("job_not_dict")
    detail = dict(job)
    extra = dict(job.get("extra") or {}) if isinstance(job.get("extra"), dict) else {}
    canonical = normalize_liepin_job_url(
        str(job.get("canonical_url") or job.get("source_url") or parsed_detail.get("canonical_url") or "")
    )
    if canonical:
        detail["canonical_url"] = canonical
        detail["source_url"] = canonical
    jd = str(parsed_detail.get("jd") or "")
    detail["platform"] = PLATFORM_KEY
    detail["jd"] = jd
    detail["jd_excerpt"] = jd[:200]
    extra["detail_missing"] = bool(parsed_detail.get("detail_missing"))
    extra["detail_source"] = str(parsed_detail.get("detail_source") or "missing")
    extra["detail_salary_text"] = str(parsed_detail.get("salary_text") or "")
    extra["detail_properties"] = str(parsed_detail.get("properties") or "")
    detail["extra"] = extra
    return detail
