"""岗位反馈标记回填共享服务：按画像幂等回填 _marked / _applied。

最新结果、单流程结果与历史详情三入口共用。只接收传入的 store 公开方法，
不依赖任何路由层模块；先清理岗位行旧标记再按库内当前关系回填，保证取消后无残留。
"""

from __future__ import annotations

from webui.logging_setup import get_logger
from webui.workbench import normalize_job_link

_logger = get_logger(__name__)


def _url_keys(pj_rows, job_map: dict) -> tuple[set[str], set[str]]:
    """把 profile_jobs 行对应的已存岗位换算为规范化链接与末段 slug 集合。"""
    urls: set[str] = set()
    slugs: set[str] = set()
    for pj in pj_rows:
        stored = job_map.get(str(pj["job_id"]))
        if not stored:
            continue
        url = normalize_job_link(stored.get("canonical_url") or "")
        if not url:
            continue
        urls.add(url)
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        for suffix in (".html", ".htm"):
            slug = slug.removesuffix(suffix)
        if slug:
            slugs.add(slug)
    return urls, slugs


def _hit(item: dict, url: str, urls: set[str], slugs: set[str]) -> bool:
    # 落库行的内部 job_id 常为空：此时退回 platform_job_id 与 slug 对齐。
    slug_id = str(item.get("job_id") or item.get("platform_job_id") or "")
    return (bool(url) and url in urls) or (bool(slugs) and slug_id in slugs)


def apply_job_feedback_marks(store, profile_id: str | None, jobs: list) -> list:
    """原地回填 ``jobs`` 内岗位 dict 的 ``_marked`` / ``_applied`` 并返回原列表。

    命中收藏写 ``interested``，否则命中不感兴趣写 ``rejected``；已投递独立写
    ``_applied=True``。任何旧键先删除，未命中或画像无效时不保留错误标记。
    """
    if not isinstance(jobs, list):
        return jobs
    for item in jobs:
        if isinstance(item, dict):
            item.pop("_marked", None)
            item.pop("_applied", None)
    if not profile_id or not jobs:
        return jobs
    try:
        store.get_profile(profile_id)
    except KeyError:
        return jobs
    try:
        interested_pjs = store.list_screening_interested(profile_id)
        applied_pjs = [pj for pj in store.list_profile_jobs(profile_id) if pj.get("applied_at")]
        rejected_pjs = store.list_profile_jobs(profile_id, status="deleted")
        pj_rows = interested_pjs + applied_pjs + rejected_pjs
        job_map = store.list_jobs_by_ids(list({str(pj["job_id"]) for pj in pj_rows}))
        interested_urls, interested_slugs = _url_keys(interested_pjs, job_map)
        applied_urls, applied_slugs = _url_keys(applied_pjs, job_map)
        rejected_urls, rejected_slugs = _url_keys(rejected_pjs, job_map)
    except Exception as exc:  # noqa: BLE001 - 标记回填降级不得拖垮结果主数据读取
        _logger.warning("job feedback marks backfill degraded: %s", type(exc).__name__)
        return jobs

    for item in jobs:
        if not isinstance(item, dict):
            continue
        # 筛除行只带 canonical_url，作为 source_url/job_link 均缺省时的链接兜底。
        url = normalize_job_link(item.get("source_url") or item.get("job_link") or item.get("canonical_url") or "")
        if _hit(item, url, interested_urls, interested_slugs):
            item["_marked"] = "interested"
        elif _hit(item, url, rejected_urls, rejected_slugs):
            item["_marked"] = "rejected"
        if _hit(item, url, applied_urls, applied_slugs):
            item["_applied"] = True
    return jobs
