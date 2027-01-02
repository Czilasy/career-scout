# -*- coding: utf-8 -*-
"""猎聘列表卡片解析与页内过滤（054 私有树枝）。

字段名按 ``contracts/platform-parameters.md`` 猎聘列；不 import 其他平台专属
模块。列表卡片不含 JD，详情由 ``webui/liepin/detail_parser.py`` 与
``scripts/liepin/detail.py`` 读取。
"""

from __future__ import annotations

from scripts.liepin.urls import build_liepin_job_url, normalize_liepin_job_url

PLATFORM_KEY = "liepin"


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


def parse_list_card(card: dict) -> dict | None:
    """列表卡片 → 统一 job dict；缺少稳定 ID/合法官方链接时返回 None。"""
    if not isinstance(card, dict):
        return None
    job = card.get("job") if isinstance(card.get("job"), dict) else {}
    comp = card.get("comp") if isinstance(card.get("comp"), dict) else {}
    recruiter = card.get("recruiter") if isinstance(card.get("recruiter"), dict) else {}
    job_id = _text(job.get("jobId"))
    title = _text(job.get("title"))
    company = _text(comp.get("compName"))
    if not job_id or not title or not company:
        return None
    job_kind = _text(job.get("jobKind") or "2")
    raw_href = _text(job.get("link"))
    if raw_href and not normalize_liepin_job_url(raw_href):
        return None
    # 链接形状必须服从 jobKind：企业职位 /job/19<jobId>.shtml，猎头职位
    # /a/<jobId>.shtml；不信任与实际职位类型矛盾的 link 模板。
    canonical = build_liepin_job_url(job_id, job_kind) or normalize_liepin_job_url(raw_href)
    if not canonical:
        return None
    extra = {
        "numeric_id": job_id,
        "job_kind": job_kind,
        "top_job": _truthy(job.get("topJob")),
        "adv_view_flag": _truthy(job.get("advViewFlag")),
        "refresh_time": _text(job.get("refreshTime")),
        "labels": _labels_of(job.get("labels")),
        "data_prom_id": _text(job.get("dataPromId")),
        "company_id": _text(comp.get("compId")),
        "company_scale": _text(comp.get("compScale")),
        "company_stage": _text(comp.get("compStage")),
        "company_industry": _text(comp.get("compIndustry")),
        "company_nature": _text(comp.get("compNature")),
        "company_link": _text(comp.get("link")),
        "recruiter_name": _text(recruiter.get("recruiterName")),
        "recruiter_title": _text(recruiter.get("recruiterTitle")),
        "recruiter_id": _text(recruiter.get("recruiterId")),
        "im_status": _text(recruiter.get("imStatus")),
        "last_active_days": recruiter.get("inDay"),
    }
    return {
        "platform": PLATFORM_KEY,
        "platform_job_id": job_id,
        "job_id": job_id,
        "canonical_url": canonical,
        "source_url": canonical,
        "title": title,
        "company": company,
        "salary": _text(job.get("salary")),
        "location": _text(job.get("dq")),
        "experience": _text(job.get("requireWorkYears")),
        "degree": _text(job.get("requireEduLevel")),
        "company_scale": extra["company_scale"],
        "company_stage": extra["company_stage"],
        "company_industry": extra["company_industry"],
        "company_nature": extra["company_nature"],
        "jd": "",
        "jd_excerpt": "",
        "extra": extra,
    }


def filter_page_items(
    cards: list,
    *,
    seen_job_ids: set[str] | None = None,
    existing_jobs: list[dict] | None = None,
) -> tuple[list[dict], dict]:
    """逐页过滤：解析校验 → 跨页去重；置顶/广告字段只计数不剔除。"""
    seen = seen_job_ids if seen_job_ids is not None else set()
    if seen_job_ids is None:
        for existing in existing_jobs or []:
            if isinstance(existing, dict):
                key = _text(existing.get("platform_job_id") or existing.get("job_id"))
                if key:
                    seen.add(key)
    counts = {
        "page_raw": len(cards or []),
        "top_job_count": 0,
        "adv_flag_count": 0,
        "invalid_row_skipped": 0,
        "duplicate_filtered": 0,
        "page_accepted": 0,
    }
    jobs: list[dict] = []
    for card in cards or []:
        if not isinstance(card, dict):
            counts["invalid_row_skipped"] += 1
            continue
        job = parse_list_card(card)
        if job is None:
            counts["invalid_row_skipped"] += 1
            continue
        extra = job.get("extra") or {}
        if extra.get("top_job"):
            counts["top_job_count"] += 1
        if extra.get("adv_view_flag"):
            counts["adv_flag_count"] += 1
        key = job["platform_job_id"]
        if key in seen:
            counts["duplicate_filtered"] += 1
            continue
        seen.add(key)
        jobs.append(job)
    counts["page_accepted"] = len(jobs)
    return jobs, counts
