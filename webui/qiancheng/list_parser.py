# -*- coding: utf-8 -*-
"""前程无忧列表行解析、JD 直取与推广/过期剔除（052 私有树枝）。

字段名/码值全部按 ``contracts/platform-parameters.md`` 前程无忧列；不 import
其他平台专属模块。列表项自带完整 JD，不打开详情页。
"""

from __future__ import annotations

from scripts.qiancheng.urls import build_qiancheng_job_url, derive_city_slug_from_href, normalize_qiancheng_job_url

PLATFORM_KEY = "qiancheng"

#: 推广/过期字段口径：仅按布尔真值剔除并计数；未观察到真样本前不扩大范围。
PROMOTION_FIELD = "isPromotion"

EXPIRE_FIELD = "isExpire"


def _truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return int(value) != 0
    text = str(value or "").strip().lower()
    return text in {"1", "true", "yes"}


def _text(value: object) -> str:
    return str(value or "").strip()


def _labels_of(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    labels: list[str] = []
    for item in value:
        if isinstance(item, dict):
            text = _text(item.get("tagName") or item.get("name") or item.get("value"))
        else:
            text = _text(item)
        if text:
            labels.append(text)
    return labels


def _area_detail(row: dict) -> dict:
    detail = row.get("jobAreaLevelDetail")
    return detail if isinstance(detail, dict) else {}


def _location_text(row: dict) -> str:
    text = _text(row.get("jobAreaString"))
    if text:
        return text
    detail = _area_detail(row)
    parts = [
        _text(detail.get("provinceString")),
        _text(detail.get("cityString")),
        _text(detail.get("districtString")),
    ]
    return "·".join(part for part in dict.fromkeys(parts) if part)


def _int_or_none(value: object) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_list_row(row: dict) -> dict | None:
    """列表行 → 统一 job dict；缺少稳定 ID/合法官方链接时返回 None。"""
    if not isinstance(row, dict):
        return None
    job_id = _text(row.get("jobId"))
    if not job_id:
        return None
    raw_href = _text(row.get("jobHref"))
    canonical = normalize_qiancheng_job_url(raw_href)
    if not canonical:
        detail = _area_detail(row)
        city_slug = derive_city_slug_from_href(raw_href)
        canonical = build_qiancheng_job_url(city_slug, job_id)
    if not canonical:
        return None
    detail = _area_detail(row)
    jd = _text(row.get("jobDescribe"))
    extra = {
        "numeric_id": job_id,
        "salary_min": _int_or_none(row.get("jobSalaryMin")),
        "salary_max": _int_or_none(row.get("jobSalaryMax")),
        "city_name": _text(detail.get("cityString")) or _text(row.get("jobAreaString")),
        "city_code": _text(detail.get("cityCode")) or _text(detail.get("provinceCode")),
        "province_name": _text(detail.get("provinceString")),
        "district_name": _text(detail.get("districtString")),
        "company_scale": _text(row.get("companySizeString")),
        "company_type_label": _text(row.get("companyTypeString")),
        "company_industry": _text(row.get("industryType1Str")),
        "welfare_list": _labels_of(row.get("jobWelfareCodeDataList")),
        "keyword_tags": _labels_of(row.get("jobTagsList")),
        "hr_name": _text(row.get("hrName")),
        "hr_position": _text(row.get("hrPosition")),
        "issue_date": _text(row.get("issueDateString")),
        "is_promotion": _truthy(row.get(PROMOTION_FIELD)),
        "is_expire": _truthy(row.get(EXPIRE_FIELD)),
        "jd_length": len(jd),
    }
    return {
        "platform": PLATFORM_KEY,
        "platform_job_id": job_id,
        "job_id": job_id,
        "canonical_url": canonical,
        "source_url": canonical,
        "title": _text(row.get("jobName")),
        "company": _text(row.get("fullCompanyName")),
        "salary": _text(row.get("provideSalaryString")),
        "location": _location_text(row),
        "experience": _text(row.get("workYearString")),
        "degree": _text(row.get("degreeString")),
        "jd": jd,
        "jd_excerpt": jd[:200],
        "extra": extra,
    }


def filter_page_items(
    items: list,
    *,
    seen_job_ids: set[str] | None = None,
    existing_jobs: list[dict] | None = None,
) -> tuple[list[dict], dict]:
    """逐页过滤：推广剔除 → 过期（不招聘）剔除 → 解析校验 → 跨页去重。"""
    seen = seen_job_ids if seen_job_ids is not None else set()
    if seen_job_ids is None:
        for job in existing_jobs or []:
            if isinstance(job, dict):
                key = _text(job.get("platform_job_id") or job.get("job_id"))
                if key:
                    seen.add(key)
    counts = {
        "page_raw": len(items or []),
        "promotion_filtered": 0,
        "expired_filtered": 0,
        "duplicate_filtered": 0,
        "invalid_row_skipped": 0,
    }
    jobs: list[dict] = []
    for row in items or []:
        if not isinstance(row, dict):
            counts["invalid_row_skipped"] += 1
            continue
        if _truthy(row.get(PROMOTION_FIELD)):
            counts["promotion_filtered"] += 1
            continue
        if _truthy(row.get(EXPIRE_FIELD)):
            counts["expired_filtered"] += 1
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
        jobs.append(job)
    counts["page_accepted"] = len(jobs)
    return jobs, counts
