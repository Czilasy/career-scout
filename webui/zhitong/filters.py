# -*- coding: utf-8 -*-
"""智通直聘筛选码表、远端参数映射与城市/区镇查询（051 私有树枝）。

数据来源为 ``data/zhitong_filter_options.json`` 与 ``data/zhitong_city_codes.json``
（T005 静态快照）。本模块只做纯查表与映射，不发网络请求、不 import 任何
BOSS/智联专属模块。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ZHITONG_FILTER_SCHEMA_VERSION = 1

ZHITONG_CITY_MAPPING_VERSION = 1

#: 全国哨兵码（官方无全国码，搜索时 city 参数传空串）。
ZHITONG_NATIONWIDE_CODE = "national"

ZHITONG_NATIONWIDE_NAME = "全国"

#: 智通私有第 7~12 类筛选键（BOSS/智联 schema 不得出现）。
ZHITONG_PRIVATE_FILTER_KEYS: tuple[str, ...] = (
    "company_property",
    "welfare_tags",
    "job_category",
    "update_in",
    "urgent_only",
    "sort_by",
)

#: 12 字段固定顺序（contracts/filters-and-urls.md 第 3 节）。
ZHITONG_FILTER_FIELDS: tuple[str, ...] = (
    "salary",
    "experience",
    "degree",
    "industry",
    "scale",
    "recruiter_activity",
) + ZHITONG_PRIVATE_FILTER_KEYS

FIELD_LABELS: dict[str, str] = {
    "salary": "薪资范围",
    "experience": "经验要求",
    "degree": "学历",
    "industry": "行业",
    "scale": "公司规模",
    "recruiter_activity": "招聘者活跃",
    "company_property": "企业性质",
    "welfare_tags": "福利标签",
    "job_category": "职位类别",
    "update_in": "更新时间",
    "urgent_only": "只看急聘",
    "sort_by": "排序方式",
}

#: ``/s/result`` 允许的筛选参数白名单（不含分页/城市/关键词基础参数）。
REMOTE_PARAM_KEYS = frozenset({
    "salary",
    "maxSalary",
    "workyearRangeList",
    "degreeList",
    "industryList",
    "employeeNumberList",
    "comPropertyList",
    "taoLabelList",
    "posTypeList",
    "updateIn",
    "urgentFlag",
    "sortBy",
})

#: 多选值序列化分隔符（官网搜索脚本对参数值 split(',') 解析）。
LIST_SEPARATOR = ","

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

_FILTER_OPTIONS_FILE = "zhitong_filter_options.json"

_CITY_CODES_FILE = "zhitong_city_codes.json"


def _read_json(path: Path) -> dict:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


@lru_cache(maxsize=8)
def _load_cached(path_str: str) -> dict:
    return _read_json(Path(path_str))


def load_filter_options(path: str | Path | None = None) -> dict:
    """加载字典快照；文件缺失或损坏时返回空 dict（上层据此禁用新任务）。"""
    target = Path(path) if path is not None else _DATA_DIR / _FILTER_OPTIONS_FILE
    try:
        return _load_cached(str(target.resolve()))
    except (OSError, ValueError):
        return {}


def load_city_codes(path: str | Path | None = None) -> dict:
    """加载城市快照；文件缺失或损坏时返回空 dict。"""
    target = Path(path) if path is not None else _DATA_DIR / _CITY_CODES_FILE
    try:
        return _load_cached(str(target.resolve()))
    except (OSError, ValueError):
        return {}


def clear_snapshot_cache() -> None:
    """清空快照缓存（测试替换快照路径后调用）。"""
    _load_cached.cache_clear()


def _dict_entries(options: dict, key: str) -> list[dict]:
    value = options.get("dictionaries", {}).get(key) if isinstance(options, dict) else None
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _url_bands(options: dict, key: str) -> list[dict]:
    value = options.get("url_bands", {}).get(key) if isinstance(options, dict) else None
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def dict_entries(options: dict, key: str) -> list[dict]:
    """公开字典项读取（供 schema 构建复用）。"""
    return _dict_entries(options, key)


def url_bands(options: dict, key: str) -> list[dict]:
    """公开 URL 档位读取（供 schema 构建复用）。"""
    return _url_bands(options, key)


def salary_bands() -> list[dict]:
    """薪资档位（value/label/lo/hi）。"""
    return _url_bands(load_filter_options(), "salary")


def experience_bands() -> list[dict]:
    """经验档位（value/label/tokens）。"""
    return _url_bands(load_filter_options(), "experience")


def update_in_options() -> list[dict]:
    return _url_bands(load_filter_options(), "update_in")


def sort_by_options() -> list[dict]:
    return _url_bands(load_filter_options(), "sort_by")


def com_type_options() -> list[dict]:
    return _dict_entries(load_filter_options(), "comType")


def com_scale_options() -> list[dict]:
    return _dict_entries(load_filter_options(), "comScale")


def degree_options() -> list[dict]:
    return _dict_entries(load_filter_options(), "degree2")


def welfare_options() -> list[dict]:
    return _dict_entries(load_filter_options(), "tagJobs")


def job_category_options() -> list[dict]:
    return _dict_entries(load_filter_options(), "jobNew")


def industry_roots() -> list[dict]:
    """行业根分类（id/name/children）。"""
    return _dict_entries(load_filter_options(), "industryV2")


def _flatten_values(values: object) -> list[str]:
    """筛选值统一成去重保序字符串列表；支持逗号串展开。"""
    raw_items = values if isinstance(values, (list, tuple)) else [values]
    result: list[str] = []
    for item in raw_items:
        text = str(item or "").strip()
        if not text:
            continue
        for part in text.split(LIST_SEPARATOR):
            token = part.strip()
            if token and token not in result:
                result.append(token)
    return result


def _join_param(values: list[str]) -> str:
    return LIST_SEPARATOR.join(values)


def _salary_params(values: object, bands: list[dict]) -> dict[str, str]:
    lookup = {
        str(band.get("value") or ""): band
        for band in bands
        if str(band.get("value") or "")
    }
    selected = [
        lookup[value] for value in _flatten_values(values) if value in lookup
    ]
    if not selected:
        return {}
    lows = [band.get("lo") for band in selected]
    highs = [band.get("hi") for band in selected]
    open_low = any(low is None for low in lows)
    open_high = any(high is None for high in highs)
    params: dict[str, str] = {}
    if not open_low:
        low = min(int(low) for low in lows)
        if low > 0:
            params["salary"] = str(low)
    if not open_high:
        params["maxSalary"] = str(max(int(high) for high in highs))
    return params


def _experience_params(values: object, bands: list[dict]) -> dict[str, str]:
    lookup = {
        str(band.get("value") or ""): band
        for band in bands
        if str(band.get("value") or "")
    }
    tokens: list[str] = []
    for value in _flatten_values(values):
        band = lookup.get(value)
        if band is None:
            continue
        for token in band.get("tokens") or []:
            text = str(token or "").strip()
            if text and text not in tokens:
                tokens.append(text)
    return {"workyearRangeList": _join_param(tokens)} if tokens else {}


def _first_option_value(values: object, allowed: list[str]) -> str:
    for value in _flatten_values(values):
        if value in allowed:
            return value
    return ""


def to_remote_params(values: object) -> dict[str, str]:
    """智通扁平筛选值 → ``/s/result`` 筛选参数（仅白名单键）。

    ``recruiter_activity`` 为纯本地判定，绝不映射；未知键与非法值直接忽略，
    由上游 ``validate_filter_values`` 负责拦截报错。
    """
    if not isinstance(values, dict) or not values:
        return {}
    options = load_filter_options()
    params: dict[str, str] = {}
    params.update(_salary_params(values.get("salary"), _url_bands(options, "salary")))
    params.update(_experience_params(
        values.get("experience"), _url_bands(options, "experience"),
    ))
    comma_fields = (
        ("degree", "degreeList"),
        ("scale", "employeeNumberList"),
        ("industry", "industryList"),
        ("company_property", "comPropertyList"),
        ("welfare_tags", "taoLabelList"),
        ("job_category", "posTypeList"),
    )
    for field_key, param_key in comma_fields:
        tokens = _flatten_values(values.get(field_key))
        if tokens:
            params[param_key] = _join_param(tokens)
    update_values = [
        str(item.get("value") or "")
        for item in _url_bands(options, "update_in")
        if str(item.get("value") or "")
    ]
    update_in = _first_option_value(values.get("update_in"), update_values)
    if update_in:
        params["updateIn"] = update_in
    if "1" in _flatten_values(values.get("urgent_only")):
        params["urgentFlag"] = "1"
    sort_values = [
        str(item.get("value") or "")
        for item in _url_bands(options, "sort_by")
        if str(item.get("value") or "")
    ]
    sort_by = _first_option_value(values.get("sort_by"), sort_values)
    if sort_by:
        params["sortBy"] = sort_by
    return {key: value for key, value in params.items() if key in REMOTE_PARAM_KEYS}


# ---------------------------------------------------------------------------
# 城市 / 区镇快照查询
# ---------------------------------------------------------------------------

def _nationwide_entry() -> dict:
    return {
        "code": ZHITONG_NATIONWIDE_CODE,
        "name": ZHITONG_NATIONWIDE_NAME,
        "label": ZHITONG_NATIONWIDE_NAME,
        "url_city_en": "",
        "districts": [],
    }


def city_entries() -> list[dict]:
    """城市条目（全国固定首项）；快照缺失时只返回全国。"""
    cities = load_city_codes().get("cities")
    result = [_nationwide_entry()]
    if isinstance(cities, list):
        for item in cities:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            code = str(item.get("code") or "").strip()
            if not name or not code or name == ZHITONG_NATIONWIDE_NAME:
                continue
            result.append(dict(item))
    return result


def find_zhitong_city(name_or_code: str) -> dict | None:
    """按名称/标签/城市码查城市条目；未命中返回 None。"""
    text = str(name_or_code or "").strip()
    if not text:
        return None
    for item in city_entries():
        if text in (
            str(item.get("name") or ""),
            str(item.get("label") or ""),
            str(item.get("code") or ""),
        ):
            return item
    return None


def list_zhitong_districts(city_name_or_code: str) -> list[dict]:
    """城市下的区/县/镇列表；未知城市返回空列表（智通无商圈）。"""
    city = find_zhitong_city(city_name_or_code)
    if city is None:
        return []
    districts = city.get("districts")
    if not isinstance(districts, list):
        return []
    return [dict(item) for item in districts if isinstance(item, dict)]


def find_zhitong_district(
    city_name_or_code: str, district_name_or_code: str,
) -> dict | None:
    """在指定城市下按名称或码查区/县/镇；未命中返回 None（绝不跨城市兜底）。"""
    text = str(district_name_or_code or "").strip()
    if not text:
        return None
    for item in list_zhitong_districts(city_name_or_code):
        if text in (
            str(item.get("name") or ""),
            str(item.get("code") or ""),
        ):
            return item
    return None


def find_city_by_code(code: str) -> dict | None:
    """按城市码精确查城市（含全国哨兵）。"""
    text = str(code or "").strip()
    if not text:
        return None
    for item in city_entries():
        if str(item.get("code") or "") == text:
            return item
    return None
