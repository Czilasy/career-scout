# -*- coding: utf-8 -*-
"""智通 ``plan_item`` 构造、校验与输入 hash（051 私有树枝）。

上游只经 ``webui.platform_input_adapter.PlatformInputAdapter`` 调用本模块，
公共编排器不感知智通字段差异。
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from webui.platform_input_adapter import PlatformInputAdapter

#: 计划输入白名单（contracts/plan-item.md 13 键）。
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

#: 禁入键：即使未来白名单扩键也兜底拦截。
FORBIDDEN_PLAN_KEYS = frozenset({
    "source_filters",
    "filters",
    "screening_fields",
    "stage",
    "company_nature",
})

PAGE_SIZE = 20

_AREA_ID_RE = re.compile(r"^\d{4,}$")


def _resolve_city_entry(city: str):
    """解析城市名 → CityEntry；空/全国走智通目录的全国哨兵。"""
    from webui.platforms_checks import resolve_platform_city

    name = str(city or "").strip() or "全国"
    return resolve_platform_city("zhitong", name)


def compute_zhitong_plan_hash(plan_item: dict, target_pages: int) -> str:
    """按智联同语义计算智通计划输入 hash（不含续抓字段）。"""
    payload = {
        "platform": "zhitong",
        "keyword": str(plan_item.get("keyword") or "").strip(),
        "city": plan_item.get("city") or {},
        "route_city_code": str(plan_item.get("route_city_code") or ""),
        "area_id": str(plan_item.get("area_id") or ""),
        "target_pages": int(target_pages),
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def build_zhitong_plan_item(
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
    """构造智通计划输入；忽略 BOSS ``source_filters`` 结构。"""
    del source_filters
    text = str(keyword or "").strip()
    if not text:
        raise ValueError("missing_keyword")
    entry = _resolve_city_entry(city)
    location = location if isinstance(location, dict) else {}
    area_id = str(location.get("district_code") or "").strip()
    district_name = str(location.get("district_name") or "").strip()
    route_city_code = str(location.get("city_code") or "").strip() or entry.platform_code
    city_snapshot = {
        "name": entry.name,
        "label": entry.label,
        "platform_code": entry.platform_code,
        "mapping_version": entry.mapping_version,
    }
    plan: dict[str, Any] = {
        "platform": "zhitong",
        "keyword": text,
        "city": city_snapshot,
        "route_city_code": route_city_code,
        "area_id": area_id,
        "district_name": district_name,
        "combo_key": str(combo_key or f"{text}|{entry.name}"),
        "target_pages": max(1, int(target_pages)),
        "start_page": max(1, int(start_page)),
        "page_size": PAGE_SIZE,
        "list_output_path": list_output_path,
        "existing_jobs": list(existing_jobs or []),
    }
    plan["input_hash"] = compute_zhitong_plan_hash(plan, plan["target_pages"])
    return plan


def apply_zhitong_resume_fields(
    plan_item: dict[str, Any], start_page: int, existing_jobs: list[dict],
) -> None:
    """断点续抓：只更新起始页与已抓岗位，不重算无关键。"""
    plan_item["start_page"] = max(1, int(start_page))
    if existing_jobs:
        plan_item["existing_jobs"] = list(existing_jobs)


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def validate_zhitong_plan_item(plan_item: object) -> tuple[bool, str]:
    """校验 fetch_list 输入；返回 ``(ok, reason)``。"""
    if not isinstance(plan_item, dict):
        return False, "plan_item_not_dict"
    for key in sorted(FORBIDDEN_PLAN_KEYS):
        if key in plan_item:
            return False, f"forbidden_key:{key}"
    extra_keys = set(plan_item.keys()) - ALLOWED_PLAN_KEYS
    if extra_keys:
        return False, f"unexpected_key:{sorted(extra_keys)[0]}"
    if str(plan_item.get("platform") or "") != "zhitong":
        return False, "platform_mismatch"
    if not str(plan_item.get("keyword") or "").strip():
        return False, "missing_keyword"
    city = plan_item.get("city")
    if not isinstance(city, dict):
        return False, "city_snapshot_invalid"
    if not str(city.get("name") or "").strip():
        return False, "city_snapshot_invalid"
    if not str(city.get("platform_code") or "").strip():
        return False, "city_snapshot_invalid"
    if not _is_positive_int(city.get("mapping_version")):
        return False, "city_snapshot_invalid"
    if not str(plan_item.get("route_city_code") or "").strip():
        return False, "route_city_code_missing"
    area_id = plan_item.get("area_id")
    if not isinstance(area_id, str):
        return False, "area_id_invalid"
    if "," in area_id:
        return False, "area_id_invalid"
    if area_id and not _AREA_ID_RE.match(area_id):
        return False, "area_id_invalid"
    if not isinstance(plan_item.get("district_name"), str):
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
    expected = compute_zhitong_plan_hash(plan_item, int(plan_item["target_pages"]))
    if input_hash != expected:
        return False, "input_hash_mismatch"
    return True, "ok"


ZHITONG_INPUT_ADAPTER = PlatformInputAdapter(
    "zhitong",
    compute_zhitong_plan_hash,
    build_zhitong_plan_item,
    apply_zhitong_resume_fields,
)
