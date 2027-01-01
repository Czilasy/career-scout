# -*- coding: utf-8 -*-
"""智通详情解析与招聘者活跃归一（051 私有树枝）。

详情状态机只认 ``input#pcDetail`` 的 ``data-state``（正常招聘 / 停止招聘 / 已过期），
结构异常一律 ``invalid_output``，绝不把下架或未知状态赖成风控。
"""

from __future__ import annotations

import re

from webui import recruiter_activity
from webui.platforms_zhitong import normalize_zhitong_job_url

_ACTIVE_STATE = "正常招聘"

_CLOSED_STATES = ("停止招聘", "已过期")

_MINUTE_RE = re.compile(r"^(\d+)分钟前活跃$")

_HOUR_RE = re.compile(r"^(\d+)小时前活跃$")

_DAY_RE = re.compile(r"^(\d+)天前活跃$")

_ONLINE_TEXTS = ("当前在线", "在线", "刚刚活跃", "刚刚回复")

_TODAY_TEXTS = ("今日活跃", "今日回复10+", "今日回复")


def _activity_fact(text: str) -> dict:
    return {
        "source": "zhitong",
        "text": text if isinstance(text, str) else "",
        "last_online_ms": None,
        "age_lower_days": None,
        "age_upper_days": None,
        "known": False,
    }


def normalize_activity(active_label: object) -> dict:
    """智通活跃标签 → 统一活跃事实；表外文本 known=False（不拦截）。"""
    fact = _activity_fact(active_label if isinstance(active_label, str) else "")
    text = str(active_label or "").strip()
    if not text:
        return fact
    fact["text"] = text
    if text in _ONLINE_TEXTS:
        fact.update({"age_lower_days": 0.0, "age_upper_days": 0.0, "known": True})
        return fact
    if any(text.startswith(prefix) for prefix in _TODAY_TEXTS):
        fact.update({"age_lower_days": 0.0, "age_upper_days": 1.0, "known": True})
        return fact
    matched = _MINUTE_RE.match(text)
    if matched:
        fact.update({
            "age_lower_days": 0.0,
            "age_upper_days": float(matched.group(1)) / 1440.0,
            "known": True,
        })
        return fact
    matched = _HOUR_RE.match(text)
    if matched:
        fact.update({
            "age_lower_days": 0.0,
            "age_upper_days": float(matched.group(1)) / 24.0,
            "known": True,
        })
        return fact
    matched = _DAY_RE.match(text)
    if matched:
        days = float(matched.group(1))
        fact.update({"age_lower_days": days, "age_upper_days": days, "known": True})
        return fact
    return fact


def _page_signal(payload: dict) -> str:
    for key in ("verification", "rate_limited", "blocked", "login_wall"):
        if payload.get(key):
            return {
                "verification": "verification",
                "rate_limited": "rate_limited",
                "blocked": "blocked",
                "login_wall": "not_logged_in",
            }[key]
    return ""


def _string(payload: dict, key: str) -> str:
    return str(payload.get(key) or "").strip()


def _string_list(payload: dict, key: str) -> list[str]:
    raw = payload.get(key)
    if not isinstance(raw, list):
        return []
    return [str(item).strip() for item in raw if str(item or "").strip()]


def _detail_extra(payload: dict) -> dict:
    return {
        "numeric_id": _string(payload, "posId"),
        "company_industry": _string(payload, "companyIndustry"),
        "company_scale": _string(payload, "companyScale"),
        "company_property": _string(payload, "companyProperty"),
        "welfare_list": _string_list(payload, "welfareList"),
        "keyword_tags": _string_list(payload, "keywordTags"),
        "refresh_time_text": _string(payload, "refreshTimeText"),
        "city_name": _string(payload, "cityName"),
        "town_name": _string(payload, "townName"),
        "city_code": _string(payload, "cityCode"),
        "url_city_en": _string(payload, "urlCityEn"),
        recruiter_activity.FIELD_KEY: normalize_activity(payload.get("activeLabel")),
    }


def parse_detail_dom(payload: object) -> tuple[str, dict]:
    """详情页读取载荷 → ``(signal, detail)``；只认 data-state 状态机。"""
    if not isinstance(payload, dict):
        return "invalid_output", {"_failure_reason": "missing_pc_detail"}
    signal = _page_signal(payload)
    if signal:
        return signal, {}
    state = _string(payload, "state")
    if not state:
        reason = "missing_pc_detail" if payload.get("missingContainer") else "unknown_state"
        return "invalid_output", {"_failure_reason": reason}
    if state in _CLOSED_STATES:
        return "not_found", {"_failure_reason": "stopped_or_expired"}
    if state != _ACTIVE_STATE:
        return "invalid_output", {"_failure_reason": "unknown_state"}
    jd = str(payload.get("jd") or "").strip()
    if not jd:
        return "invalid_output", {"_failure_reason": "empty_jd_body"}
    canonical_url = normalize_zhitong_job_url(_string(payload, "url"))
    extra = _detail_extra(payload)
    detail = {
        "platform": "zhitong",
        "platform_job_id": _string(payload, "positionKey"),
        "title": _string(payload, "title"),
        "company": _string(payload, "company"),
        "salary": _string(payload, "salary"),
        "location": _string(payload, "location"),
        "experience": _string(payload, "experience"),
        "degree": _string(payload, "degree"),
        "jd": jd,
        "canonical_url": canonical_url,
        "source_url": canonical_url,
        "recruiter_activity_text": _string(payload, "activeLabel"),
        "extra": extra,
    }
    return "ok", detail


def merge_detail_into_job(job: dict, detail: dict) -> dict:
    """详情字段优先补齐列表岗位，并把合并结果写回 ``job``。"""
    merged = dict(job)
    for key in ("title", "company", "salary", "location", "experience", "degree"):
        if not str(merged.get(key) or "").strip():
            value = str(detail.get(key) or "").strip()
            if value:
                merged[key] = value
    for key in ("canonical_url", "source_url"):
        value = str(detail.get(key) or "").strip()
        if value and not str(merged.get(key) or "").strip():
            merged[key] = value
    merged["jd"] = str(detail.get("jd") or "").strip()
    list_extra = dict(merged.get("extra") or {}) if isinstance(merged.get("extra"), dict) else {}
    detail_extra = detail.get("extra") if isinstance(detail.get("extra"), dict) else {}
    merged_extra = dict(list_extra)
    for key, value in detail_extra.items():
        if value in (None, "", []):
            continue
        if key in ("welfare_list", "keyword_tags") and key in list_extra:
            combined = list(list_extra.get(key) or [])
            for item in value:
                if item not in combined:
                    combined.append(item)
            merged_extra[key] = combined
            continue
        merged_extra[key] = value
    activity_text = str(detail.get("recruiter_activity_text") or "").strip()
    if activity_text:
        merged_extra["recruiter_activity_text"] = activity_text
        merged["recruiter_activity_text"] = activity_text
    merged["extra"] = merged_extra
    job.update(merged)
    return merged
