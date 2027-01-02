# -*- coding: utf-8 -*-
"""猎聘筛选码表、远端参数映射与城市查询（054 私有树枝）。

数据来源为 ``data/liepin_filter_options.json`` 与 ``data/liepin_city_codes.json``
（2027-01-02 登录态真机核实，脱敏证据见 ``tests/fixtures/liepin/``）。
本模块只做纯查表与映射，不发网络请求、不 import 其他平台专属模块。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LIEPIN_FILTER_SCHEMA_VERSION = 1

LIEPIN_CITY_MAPPING_VERSION = 1

LIEPIN_NATIONWIDE_NAME = "全国"

LIEPIN_NATIONWIDE_CODE = "410"

LIEPIN_SUPPORTS_DISTRICTS = False

#: 私有筛选键（首版只纳入真机核验收窄有效的融资阶段与发布时间）。
LIEPIN_PRIVATE_FILTER_KEYS: tuple[str, ...] = ("finance_stage", "publish_time")

#: 8 字段固定顺序：公共 5 + 招聘者活跃占位 + 私有 2。
LIEPIN_FILTER_FIELDS: tuple[str, ...] = (
    "salary",
    "experience",
    "degree",
    "industry",
    "scale",
    "recruiter_activity",
) + LIEPIN_PRIVATE_FILTER_KEYS

FIELD_LABELS: dict[str, str] = {
    "salary": "薪资范围",
    "experience": "经验要求",
    "degree": "学历",
    "industry": "行业",
    "scale": "公司规模",
    "recruiter_activity": "招聘者活跃",
    "finance_stage": "融资阶段",
    "publish_time": "发布时间",
}

#: 远端请求字段白名单：只包含登录态实测有效的参数；salaryCode 不下发。
REMOTE_PARAM_KEYS = frozenset({
    "workYearCode",
    "eduLevel",
    "industry",
    "compScale",
    "compStage",
    "pubTime",
})

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

_FILTER_OPTIONS_FILE = "liepin_filter_options.json"

_CITY_CODES_FILE = "liepin_city_codes.json"


def _read_json(path: Path) -> dict:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


@lru_cache(maxsize=8)
def _load_cached(path_str: str) -> dict:
    return _read_json(Path(path_str))


def load_filter_options(path: str | Path | None = None) -> dict:
    """加载筛选字典快照；缺失或损坏返回空 dict（上层据此禁用新任务）。"""
    target = Path(path) if path is not None else _DATA_DIR / _FILTER_OPTIONS_FILE
    try:
        return _load_cached(str(target.resolve()))
    except (OSError, ValueError):
        return {}


def load_city_codes(path: str | Path | None = None) -> dict:
    """加载城市快照；缺失或损坏返回空 dict。"""
    target = Path(path) if path is not None else _DATA_DIR / _CITY_CODES_FILE
    try:
        return _load_cached(str(target.resolve()))
    except (OSError, ValueError):
        return {}


def clear_snapshot_cache() -> None:
    """清空快照缓存（测试替换快照路径后调用）。"""
    _load_cached.cache_clear()


def _dictionary(options: dict, key: str) -> dict:
    value = options.get("dictionaries", {}).get(key) if isinstance(options, dict) else None
    return value if isinstance(value, dict) else {}


def dictionary_options(options: dict, key: str) -> list[dict]:
    """字典项读取（code/label）。"""
    rows = _dictionary(options, key).get("options")
    if not isinstance(rows, list):
        return []
    result: list[dict] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        code = str(item.get("code") or "").strip()
        label = str(item.get("label") or "").strip()
        if code and label:
            result.append({"code": code, "label": label})
    return result


def salary_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "salary")


def experience_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "experience")


def degree_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "degree")


def scale_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "scale")


def finance_stage_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "finance_stage")


def publish_time_options() -> list[dict]:
    return dictionary_options(load_filter_options(), "publish_time")


def industry_roots() -> list[dict]:
    """行业根分类（code/label/leaves）。"""
    raw = load_filter_options().get("industry")
    rows = raw.get("roots") if isinstance(raw, dict) else None
    return [item for item in rows or [] if isinstance(item, dict)]


def industry_leaf_codes() -> set[str]:
    """全部叶子行业码；平台按叶子码过滤。"""
    result: set[str] = set()
    for root in industry_roots():
        for leaf in root.get("leaves") or []:
            code = str((leaf or {}).get("code") or "").strip()
            if code:
                result.add(code)
    return result


def industry_root_for_leaf(code: str) -> str:
    """叶子码 → 大类码；未命中返回空串。"""
    text = str(code or "").strip()
    for root in industry_roots():
        for leaf in root.get("leaves") or []:
            if str((leaf or {}).get("code") or "").strip() == text:
                return str(root.get("code") or "")
    return ""


def industry_root_label(code: str) -> str:
    """大类码 → 官方标签；未命中返回空串。"""
    text = str(code or "").strip()
    for root in industry_roots():
        if str(root.get("code") or "").strip() == text:
            return str(root.get("label") or "")
    return ""


def _flatten_values(values: object) -> list[str]:
    raw_items = values if isinstance(values, (list, tuple)) else [values]
    result: list[str] = []
    for item in raw_items:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _first_valid(values: object, allowed: set[str]) -> str:
    for value in _flatten_values(values):
        if value in allowed:
            return value
    return ""


def to_remote_params(values: object) -> dict[str, str]:
    """猎聘扁平筛选值 → 列表接口参数（仅白名单键，单值优先）。

    ``salary`` 首版不下发 ``salaryCode``（实测未观察到收窄）；``recruiter_activity``
    为纯本地判定；未知键与非法值忽略。
    """
    if not isinstance(values, dict) or not values:
        return {}
    options = load_filter_options()
    mapping = (
        ("experience", "workYearCode", {str(item["code"]) for item in dictionary_options(options, "experience")}),
        ("degree", "eduLevel", {str(item["code"]) for item in dictionary_options(options, "degree")}),
        ("industry", "industry", industry_leaf_codes()),
        ("scale", "compScale", {str(item["code"]) for item in dictionary_options(options, "scale")}),
        ("finance_stage", "compStage", {str(item["code"]) for item in dictionary_options(options, "finance_stage")}),
        ("publish_time", "pubTime", {str(item["code"]) for item in dictionary_options(options, "publish_time")}),
    )
    params: dict[str, str] = {}
    for field_key, param_key, allowed in mapping:
        value = _first_valid(values.get(field_key), allowed)
        if value:
            params[param_key] = value
    return {key: value for key, value in params.items() if key in REMOTE_PARAM_KEYS}


# ---------------------------------------------------------------------------
# 城市快照查询（只有城市级，没有区县）
# ---------------------------------------------------------------------------

def city_entries() -> list[dict]:
    """城市条目；快照缺失时返回空列表（平台据此禁用新任务）。"""
    cities = load_city_codes().get("cities")
    if not isinstance(cities, list):
        return []
    result: list[dict] = []
    for item in cities:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        code = str(item.get("code") or "").strip()
        if not name or not code or name == LIEPIN_NATIONWIDE_NAME:
            continue
        result.append(dict(item))
    return result


def find_liepin_city(name_or_code: str) -> dict | None:
    """城市名/标签/城市码查市，未命中返回 None。"""
    text = str(name_or_code or "").strip()
    if not text:
        return None
    if text in (LIEPIN_NATIONWIDE_NAME, LIEPIN_NATIONWIDE_CODE):
        payload = load_city_codes()
        nation = payload.get("nationwide") if isinstance(payload.get("nationwide"), dict) else {}
        code = str(nation.get("code") or LIEPIN_NATIONWIDE_CODE).strip()
        name = str(nation.get("name") or LIEPIN_NATIONWIDE_NAME).strip()
        return {"name": name, "label": name, "code": code}
    for item in city_entries():
        if text in (
            str(item.get("name") or ""),
            str(item.get("label") or ""),
            str(item.get("code") or ""),
        ):
            return item
    return None


def find_city_by_code(code: str) -> dict | None:
    text = str(code or "").strip()
    if not text:
        return None
    for item in city_entries():
        if str(item.get("code") or "") == text:
            return item
    return None
