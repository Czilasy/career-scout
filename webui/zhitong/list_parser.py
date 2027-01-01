# -*- coding: utf-8 -*-
"""智通列表行解析、推广剔除与保守词根过滤（051 私有树枝）。

字段名/码值全部按 ``contracts/platform-parameters.md`` 智通列；不 import
BOSS/智联专属模块。推广规则来自已登录样本核实记录
``tests/fixtures/zhitong/promotion_verification.json``。
"""

from __future__ import annotations

import re

from webui import recruiter_activity
from webui.platforms_zhitong import build_zhitong_job_url
from webui.zhitong import filters as zt_filters
from webui.zhitong.detail_parser import normalize_activity

#: 推广标记规则（2026-12-30 登录样本核实：720 行自然岗 0 命中，两字段交集）。
PROMOTION_RULES: tuple[tuple[str, int], ...] = (
    ("enhancedExposure", 7),
    ("bProductionFlagEvery", 7),
)

#: 相关性判断使用的文本字段（标题 / 职位类别 / 标签）。
RELEVANCE_TEXT_FIELDS: tuple[str, ...] = (
    "posName",
    "posTypeFirstStr",
    "posTypeSecondStr",
    "posTypeThirdStr",
)

_GENERIC_SUFFIXES = (
    "工程师", "设计师", "专员", "经理", "主管", "助理", "文员",
    "顾问", "岗位", "人员",
)

_ASCII_ROOT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+#. ]*$")

_PROMOTED_RULE: tuple[tuple[str, int], ...] = PROMOTION_RULES


def is_promotion_item(
    row: dict, rules: tuple[tuple[str, int], ...] | None = None,
) -> bool:
    """推广/广告行判定：所有规则字段都等于期望值才剔除（宁可漏剔不误杀）。"""
    active_rules = _PROMOTED_RULE if rules is None else rules
    if not active_rules:
        return False
    for field, expected in active_rules:
        value = row.get(field)
        try:
            actual = int(value) if value is not None else 0
        except (TypeError, ValueError):
            return False
        if actual != expected:
            return False
    return True


def extract_core_roots(keyword: str) -> list[str]:
    """关键词 → 核心词根（中文剥离岗位通名后缀，英文保留原词）。"""
    text = str(keyword or "").strip()
    if not text:
        return []
    roots: list[str] = []
    for raw_token in re.split(r"[\s,，、/|·]+", text):
        token = raw_token.strip()
        if not token:
            continue
        candidates = [token]
        for suffix in _GENERIC_SUFFIXES:
            if token.endswith(suffix) and len(token) > len(suffix) + 1:
                candidates.append(token[: -len(suffix)])
                break
        for candidate in candidates:
            if candidate and candidate not in roots:
                roots.append(candidate)
    return roots


def _root_matches(text: str, root: str) -> bool:
    if not root:
        return False
    if _ASCII_ROOT_RE.match(root):
        pattern = re.compile(
            r"(?<![A-Za-z0-9])" + re.escape(root) + r"(?![A-Za-z0-9])",
            re.IGNORECASE,
        )
        return pattern.search(text) is not None
    return root in text


def _relevance_text(row: dict) -> str:
    parts: list[str] = []
    for field in RELEVANCE_TEXT_FIELDS:
        value = str(row.get(field) or "").strip()
        if value:
            parts.append(value)
    labels = row.get("complexLabelList")
    if isinstance(labels, list):
        parts.extend(str(item).strip() for item in labels if str(item or "").strip())
    return " | ".join(parts)


def row_matches_roots(row: dict, roots: list[str]) -> bool:
    """标题/类别/标签是否命中任一核心词根；无词根或字段全缺时放行。"""
    if not roots:
        return True
    text = _relevance_text(row)
    if not text:
        return True
    return any(_root_matches(text, root) for root in roots)


def _resolve_url_city_en(row: dict) -> str:
    value = str(row.get("urlCityEn") or "").strip()
    if value:
        return value
    city = zt_filters.find_zhitong_city(str(row.get("cityName") or ""))
    return str(city.get("url_city_en") or "") if city else ""


def _build_location_text(row: dict) -> str:
    text = str(row.get("workLocationStr") or "").strip()
    if text:
        return text
    city = str(row.get("cityName") or "").strip()
    town = str(row.get("townName") or "").strip()
    if city and town:
        return f"{city}-{town}"
    return city


def _labels_of(row: dict, key: str) -> list[str]:
    raw = row.get(key)
    if not isinstance(raw, list):
        return []
    return [str(item).strip() for item in raw if str(item or "").strip()]


def _company_name(row: dict) -> str:
    return (
        str(row.get("comName") or "").strip()
        or str(row.get("comShortName") or "").strip()
    )


def parse_list_row(row: dict) -> dict | None:
    """列表行 → 统一 job dict；缺少稳定 ID/合法链接时返回 None。"""
    if not isinstance(row, dict):
        return None
    position_key = str(row.get("positionKey") or "").strip()
    if not position_key:
        return None
    canonical_url = build_zhitong_job_url(_resolve_url_city_en(row), position_key)
    if not canonical_url:
        return None
    city_name = str(row.get("cityName") or "").strip()
    city = zt_filters.find_zhitong_city(city_name)
    welfare = _labels_of(row, "taolabels") or _labels_of(row, "welfareList")
    keyword_tags = _labels_of(row, "complexLabelList")
    job_category_path = " / ".join(
        part for part in (
            str(row.get("posTypeFirstStr") or "").strip(),
            str(row.get("posTypeSecondStr") or "").strip(),
            str(row.get("posTypeThirdStr") or "").strip(),
        ) if part
    )
    activity_text = str(row.get("activeLabel") or "").strip()
    extra = {
        "numeric_id": str(row.get("posId") or "").strip(),
        "company_short_name": str(row.get("comShortName") or "").strip(),
        "company_scale": str(row.get("employeeNumberStr") or "").strip(),
        "company_property": str(row.get("comPropertyStr") or "").strip(),
        "company_industry": str(row.get("comIndustryStr") or "").strip(),
        "welfare_list": welfare,
        "keyword_tags": keyword_tags,
        "job_category_path": job_category_path,
        "recruiter_activity_text": activity_text,
        recruiter_activity.FIELD_KEY: normalize_activity(activity_text),
        "refresh_time_text": str(row.get("freDateStr") or "").strip(),
        "city_name": city_name,
        "town_name": str(row.get("townName") or "").strip(),
        "url_city_en": _resolve_url_city_en(row),
        "city_code": str(city.get("code") or "") if city else "",
    }
    return {
        "platform": "zhitong",
        "platform_job_id": position_key,
        "job_id": position_key,
        "canonical_url": canonical_url,
        "source_url": canonical_url,
        "title": str(row.get("posName") or "").strip(),
        "company": _company_name(row),
        "salary": str(row.get("salaryStr") or "").strip(),
        "location": _build_location_text(row),
        "experience": str(row.get("reqWorkYearStr") or "").strip(),
        "degree": str(row.get("reqDegreeStr") or "").strip(),
        "extra": extra,
    }


def filter_page_items(
    items: list,
    keyword: str = "",
    *,
    seen_position_keys: set[str] | None = None,
    existing_jobs: list[dict] | None = None,
    promotion_rules: tuple[tuple[str, int], ...] | None = None,
    enforce_relevance: bool = True,
) -> tuple[list[dict], dict]:
    """逐页过滤：推广剔除 → 解析校验 → 跨页/存量去重 → 保守词根过滤。"""
    seen = seen_position_keys if seen_position_keys is not None else set()
    if seen_position_keys is None:
        for job in existing_jobs or []:
            if isinstance(job, dict):
                key = str(job.get("platform_job_id") or job.get("job_id") or "").strip()
                if key:
                    seen.add(key)
    rules = _PROMOTED_RULE if promotion_rules is None else promotion_rules
    roots = extract_core_roots(keyword)
    counts = {
        "page_raw": len(items or []),
        "promotion_filtered": 0,
        "irrelevant_filtered": 0,
        "duplicate_filtered": 0,
        "invalid_row_skipped": 0,
    }
    jobs: list[dict] = []
    for row in items or []:
        if not isinstance(row, dict):
            counts["invalid_row_skipped"] += 1
            continue
        if is_promotion_item(row, rules):
            counts["promotion_filtered"] += 1
            continue
        job = parse_list_row(row)
        if job is None:
            counts["invalid_row_skipped"] += 1
            continue
        key = job["platform_job_id"]
        if key in seen:
            counts["duplicate_filtered"] += 1
            continue
        seen.add(key)
        if enforce_relevance and not row_matches_roots(row, roots):
            counts["irrelevant_filtered"] += 1
            continue
        jobs.append(job)
    counts["page_accepted"] = len(jobs)
    return jobs, counts
