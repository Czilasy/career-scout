# -*- coding: utf-8 -*-
"""前程无忧 ``plan_item`` 构造、校验与输入 hash（052 私有树枝）。

上游只经 ``webui.platform_input_adapter.PlatformInputAdapter`` 调用本模块，
公共编排器不感知前程无忧字段差异。首版只支持「全国 / 城市」，不产生区县。
"""

from __future__ import annotations

from typing import Any

from webui.platform_input_adapter import PlatformInputAdapter
from scripts.qiancheng.urls import compute_qiancheng_plan_hash

PLATFORM_KEY = "qiancheng"

PAGE_SIZE = 20

NATIONWIDE_NAME = "全国"

#: 计划输入白名单（与编排器合同保持一致）。
ALLOWED_PLAN_KEYS = frozenset({
    "platform",
    "keyword",
    "city",
    "route_city_code",
    "area_id",
    "district_name",
    "combo_key",
    "target_pages",
    "start_page",
    "page_size",
    "list_output_path",
    "existing_jobs",
    "input_hash",
})

#: 禁入键：平台私有筛选不得进入计划输入。
FORBIDDEN_PLAN_KEYS = frozenset({
    "source_filters",
    "filters",
    "screening_fields",
    "stage",
    "company_nature",
    "company_type",
})


def _nationwide_snapshot() -> dict:
    return {
        "name": NATIONWIDE_NAME,
        "label": NATIONWIDE_NAME,
        "platform_code": "",
        "mapping_version": 1,
    }


def _resolve_city(city: str) -> dict:
    """城市名 → 计划城市快照；「全国 / 空」不产生平台码。"""
    name = str(city or "").strip()
    if not name or name == NATIONWIDE_NAME:
        return _nationwide_snapshot()
    from webui.platforms_checks import resolve_platform_city

    entry = resolve_platform_city(PLATFORM_KEY, name)
    return {
        "name": entry.name,
        "label": entry.label,
        "platform_code": entry.platform_code,
        "mapping_version": entry.mapping_version,
    }


def compute_qiancheng_input_hash(plan_item: dict, target_pages: int) -> str:
    return compute_qiancheng_plan_hash(plan_item, target_pages)


def build_qiancheng_plan_item(
    *,
    keyword: str,
    city: str,
    location: dict,
    combo_key: str,
    target_pages: int,
    start_page: int,
    list_output_path: str | None,
    source_filters: dict,
    existing_jobs: list[dict] | None = None,
) -> dict[str, Any]:
    """构造前程无忧计划输入；忽略 BOSS ``source_filters`` 结构。"""
    del source_filters
    text = str(keyword or "").strip()
    if not text:
        raise ValueError("missing_keyword")
    snapshot = _resolve_city(city)
    plan: dict[str, Any] = {
        "platform": PLATFORM_KEY,
        "keyword": text,
        "city": snapshot,
        "route_city_code": snapshot["platform_code"],
        "area_id": "",
        "district_name": "",
        "combo_key": str(combo_key or f"{text}|{snapshot['name']}"),
        "target_pages": max(1, int(target_pages)),
        "start_page": max(1, int(start_page)),
        "page_size": PAGE_SIZE,
        "list_output_path": list_output_path,
        "existing_jobs": list(existing_jobs or []),
    }
    plan["input_hash"] = compute_qiancheng_plan_hash(plan, plan["target_pages"])
    return plan


def apply_qiancheng_resume_fields(
    plan_item: dict[str, Any], start_page: int, existing_jobs: list[dict],
) -> None:
    """断点续抓：只更新起始页与已抓岗位，不重算无关键。"""
    plan_item["start_page"] = max(1, int(start_page))
    if existing_jobs:
        plan_item["existing_jobs"] = list(existing_jobs)


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def validate_qiancheng_plan_item(plan_item: object) -> tuple[bool, str]:
    """校验 fetch_list 输入；返回 ``(ok, reason)``。"""
    if not isinstance(plan_item, dict):
        return False, "plan_item_not_dict"
    for key in sorted(FORBIDDEN_PLAN_KEYS):
        if key in plan_item:
            return False, f"forbidden_key:{key}"
    extra_keys = set(plan_item.keys()) - ALLOWED_PLAN_KEYS
    if extra_keys:
        return False, f"unexpected_key:{sorted(extra_keys)[0]}"
    if str(plan_item.get("platform") or "") != PLATFORM_KEY:
        return False, "platform_mismatch"
    if not str(plan_item.get("keyword") or "").strip():
        return False, "missing_keyword"
    city = plan_item.get("city")
    if not isinstance(city, dict):
        return False, "city_snapshot_invalid"
    city_name = str(city.get("name") or "").strip()
    if not city_name:
        return False, "city_snapshot_invalid"
    code = str(city.get("platform_code") or "").strip()
    if city_name != NATIONWIDE_NAME and not code:
        return False, "city_snapshot_invalid"
    if city_name == NATIONWIDE_NAME and code:
        return False, "city_snapshot_invalid"
    if not _is_positive_int(city.get("mapping_version")):
        return False, "city_snapshot_invalid"
    route_city_code = plan_item.get("route_city_code")
    if not isinstance(route_city_code, str):
        return False, "route_city_code_missing"
    if city_name == NATIONWIDE_NAME and route_city_code:
        return False, "route_city_code_missing"
    if city_name != NATIONWIDE_NAME and not route_city_code:
        return False, "route_city_code_missing"
    if str(plan_item.get("area_id") or ""):
        return False, "area_id_invalid"
    if str(plan_item.get("district_name") or ""):
        return False, "district_name_invalid"
    list_output_path = plan_item.get("list_output_path")
    if list_output_path is not None and not isinstance(list_output_path, str):
        return False, "list_output_path_invalid"
    if not _is_positive_int(plan_item.get("target_pages")):
        return False, "target_pages_invalid"
    if not _is_positive_int(plan_item.get("start_page")):
        return False, "start_page_invalid"
    if plan_item.get("page_size") != PAGE_SIZE:
        return False, "page_size_invalid"
    if not isinstance(plan_item.get("existing_jobs"), list):
        return False, "existing_jobs_invalid"
    input_hash = str(plan_item.get("input_hash") or "").strip()
    if not input_hash:
        return False, "missing_input_hash"
    expected = compute_qiancheng_plan_hash(plan_item, int(plan_item["target_pages"]))
    if input_hash != expected:
        return False, "input_hash_mismatch"
    return True, "ok"


QIANCHENG_INPUT_ADAPTER = PlatformInputAdapter(
    PLATFORM_KEY,
    compute_qiancheng_input_hash,
    build_qiancheng_plan_item,
    apply_qiancheng_resume_fields,
)
