# -*- coding: utf-8 -*-
"""智通直聘平台注册：筛选 schema、城市目录、URL 归一与登录空间（051 树枝）。

模块加载时调用 ``_register_zhitong()`` 完成注册（与 ``platforms_zhilian`` 同模式）。
本模块不 import ``webui.platforms`` 门面，避免循环依赖。
"""

from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

from webui import recruiter_activity
from webui.zhitong.activity import normalize_activity as normalize_zhitong_activity
from webui.platforms_registry import register_platform
from webui.platforms_schema import (
    CityEntry,
    FilterField,
    FilterOption,
    LoginSpace,
    PlatformCityCatalog,
    PlatformFilterSchema,
    PlatformRegistry,
    _MSG_BOSS_PROFILE_DIR_REQUIRED,
    _MSG_BROWSER_ACCOUNT_REQUIRED,
)

ZHITONG_DEFAULT_CDP_PORT = 9224
from webui.zhitong import filters as zt_filters

ZHITONG_FILTER_SCHEMA_VERSION = zt_filters.ZHITONG_FILTER_SCHEMA_VERSION

ZHITONG_CITY_MAPPING_VERSION = zt_filters.ZHITONG_CITY_MAPPING_VERSION

ZHITONG_NATIONWIDE_CODE = zt_filters.ZHITONG_NATIONWIDE_CODE

ZHITONG_NATIONWIDE_NAME = zt_filters.ZHITONG_NATIONWIDE_NAME

#: 快照不完整时的可用性原因（只点名平台、只说中文）。
ZHITONG_AVAILABILITY_REASON = "智通直聘 筛选选项 / 城市目录快照缺失或不完整"

_ZHITONG_HOST_SUFFIX = ".job5156.com"

_ZHITONG_DETAIL_PATH_RE = re.compile(r"^/[^/?#]+/job_[^/?#]+$")

#: 树叶单一来源：展示文案一律读官方快照，下方兜底仅在快照缺失时生效，
#: 两者由 tests/test_zhitong_platform.py 的一致性用例锁定，避免再抄出第二份。
_FALLBACK_EXPERIENCE_LABELS = {
    "exp_any": "不限",
    "exp_lt1": "1年以内",
    "exp_1_3": "1-3年",
    "exp_3_5": "3-5年",
    "exp_5_10": "5-10年",
    "exp_10_plus": "10年以上",
}

_FALLBACK_DEGREE_LABELS = {
    "1": "初中及以下",
    "2": "高中",
    "3": "中专",
    "4": "大专",
    "5": "本科",
    "6": "硕士及以上",
}

_FALLBACK_SCALE_LABELS = {
    "1": "1-100人",
    "2": "100-200人",
    "3": "200-500人",
    "4": "500-1000人",
    "5": "1000-2000人",
    "6": "2000人以上",
}


def _scale_label(text: str) -> str:
    """官方规模档位补“人”单位：“2000以上” → “2000人以上”。"""
    raw = str(text or "")
    if not raw:
        return ""
    if raw.endswith("以上") or raw.endswith("以下"):
        return raw[:-2] + "人" + raw[-2:]
    return raw + "人"


def _labels_from_snapshot(rows, fallback: dict[str, str], *, scale: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        value = str(row.get("value") or "")
        label = str(row.get("label") or "")
        if value and label:
            result[value] = _scale_label(label) if scale else label
    return result or dict(fallback)


_EXPERIENCE_LABELS = _labels_from_snapshot(
    zt_filters.experience_bands(), _FALLBACK_EXPERIENCE_LABELS,
)
_DEGREE_LABELS = _labels_from_snapshot(
    zt_filters.degree_options(), _FALLBACK_DEGREE_LABELS,
)
_SCALE_LABELS = _labels_from_snapshot(
    zt_filters.com_scale_options(), _FALLBACK_SCALE_LABELS, scale=True,
)


def normalize_zhitong_job_url(raw: str) -> str:
    """智通岗位链接归一：仅 job5156.com 及子域、仅 /<城市slug>/job_<key> 详情路径。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.startswith("//"):
        text = "https:" + text
    elif text.startswith("/"):
        text = "https://www.job5156.com" + text
    try:
        parsed = urlsplit(text)
    except ValueError:
        return ""
    scheme = parsed.scheme.lower()
    if scheme == "http":
        scheme = "https"
    elif scheme != "https":
        return ""
    if parsed.username or parsed.password:
        return ""
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return ""
    if host != "job5156.com" and not host.endswith(_ZHITONG_HOST_SUFFIX):
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port not in (None, 443):
        return ""
    path = parsed.path or ""
    if not _ZHITONG_DETAIL_PATH_RE.match(path):
        return ""
    return f"https://www.job5156.com{path}"


def build_zhitong_job_url(url_city_en: str, position_key: str) -> str:
    """按官方公式构造并归一智通详情链接；参数缺失返回空串。"""
    city_slug = str(url_city_en or "").strip().strip("/")
    key = str(position_key or "").strip()
    if not city_slug or not key:
        return ""
    raw = f"https://www.job5156.com/{city_slug}/job_{quote(key, safe='')}"
    return normalize_zhitong_job_url(raw)


def derive_zhitong_profile_dir(boss_profile_dir: str) -> str:
    """派生智通 profile 目录 = boss_profile_dir + '.zhitong'。"""
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return str(boss_profile_dir).rstrip("/\\") + ".zhitong"


def resolve_zhitong_login_space(
    browser_account: str, *, boss_profile_dir: str,
) -> LoginSpace:
    """智通登录空间：独立目录 .zhitong，独立端口 9224。"""
    if not browser_account:
        raise ValueError(_MSG_BROWSER_ACCOUNT_REQUIRED)
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return LoginSpace(
        platform="zhitong",
        browser_account=browser_account,
        profile_key=f"zhitong:{browser_account}",
        cdp_port=ZHITONG_DEFAULT_CDP_PORT,
    )


def _option_fields() -> dict[str, tuple[tuple[str, str], ...]]:
    """从静态快照组装 12 字段选项（缺失项返回空元组）。"""
    options = zt_filters.load_filter_options()
    fields: dict[str, tuple[tuple[str, str], ...]] = {}
    fields["salary"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.url_bands(options, "salary")
    )
    fields["experience"] = tuple(
        (
            str(item.get("value") or ""),
            _EXPERIENCE_LABELS.get(str(item.get("value") or ""), str(item.get("label") or "")),
        )
        for item in zt_filters.url_bands(options, "experience")
    )
    degree_items = zt_filters.dict_entries(options, "degree2")
    fields["degree"] = tuple(
        (str(item.get("value") or ""), _DEGREE_LABELS.get(str(item.get("value") or ""), ""))
        for item in degree_items
        if str(item.get("value") or "") in _DEGREE_LABELS
    )
    fields["industry"] = tuple(
        (str(item.get("id")), str(item.get("name") or ""))
        for item in zt_filters.dict_entries(options, "industryV2")
        if str(item.get("name") or "").strip()
    )
    fields["scale"] = tuple(
        (str(index + 1), _SCALE_LABELS[str(index + 1)])
        for index, _item in enumerate(zt_filters.dict_entries(options, "comScale"))
        if str(index + 1) in _SCALE_LABELS
    )
    fields["company_property"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.dict_entries(options, "comType")
    )
    fields["welfare_tags"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.dict_entries(options, "tagJobs")
    )
    fields["job_category"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.dict_entries(options, "jobNew")
    )
    fields["update_in"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.url_bands(options, "update_in")
    )
    fields["urgent_only"] = (("1", "只看急聘"),)
    fields["sort_by"] = tuple(
        (str(item.get("value") or ""), str(item.get("label") or ""))
        for item in zt_filters.url_bands(options, "sort_by")
    )
    return fields


def build_zhitong_filter_schema() -> PlatformFilterSchema:
    """构建智通 12 字段筛选 schema；快照缺失字段保持空 options 并禁用新任务。"""
    raw_fields = _option_fields()
    fields: list[FilterField] = []
    for key in zt_filters.ZHITONG_FILTER_FIELDS:
        multiple = key not in ("recruiter_activity", "update_in", "urgent_only", "sort_by")
        if key == recruiter_activity.FIELD_KEY:
            pairs = recruiter_activity.filter_option_pairs()
        else:
            pairs = raw_fields.get(key, ())
        seen: set[str] = set()
        options: list[FilterOption] = []
        for value, label in pairs:
            if not value or not label or value in seen:
                continue
            seen.add(value)
            options.append(FilterOption(value=value, label=label))
        fields.append(FilterField(
            key=key,
            label=zt_filters.FIELD_LABELS[key],
            multiple=multiple,
            options=tuple(options),
        ))
    enabled = bool(fields) and all(field.options for field in fields)
    return PlatformFilterSchema(
        platform="zhitong",
        schema_version=ZHITONG_FILTER_SCHEMA_VERSION,
        enabled_for_new_tasks=enabled,
        fields=tuple(fields),
    )


class ZhitongCityCatalog(PlatformCityCatalog):
    """智通城市目录：支持按名称/标签/城市码查找（不跨平台兜底）。"""

    def find(self, name: str) -> CityEntry | None:
        entry = super().find(name)
        if entry is not None:
            return entry
        text = str(name or "").strip()
        if not text:
            return None
        city = zt_filters.find_zhitong_city(text)
        if city is None:
            return None
        for item in self.entries:
            if item.platform_code == str(city.get("code") or ""):
                return item
        return None


def build_zhitong_city_catalog() -> ZhitongCityCatalog:
    """构建智通城市目录（全国哨兵 + 快照城市）。"""
    entries: list[CityEntry] = []
    for item in zt_filters.city_entries():
        name = str(item.get("name") or "").strip()
        code = str(item.get("code") or "").strip()
        if not name or not code:
            continue
        entries.append(CityEntry(
            name=name,
            label=str(item.get("label") or name),
            platform_code=code,
            mapping_version=ZHITONG_CITY_MAPPING_VERSION,
        ))
    return ZhitongCityCatalog(
        platform="zhitong",
        mapping_version=ZHITONG_CITY_MAPPING_VERSION,
        entries=tuple(entries),
    )


def _register_zhitong() -> PlatformRegistry:
    """注册智通直聘平台。"""
    schema = build_zhitong_filter_schema()
    catalog = build_zhitong_city_catalog()
    enabled = bool(schema.enabled_for_new_tasks and catalog.entries)
    registry = PlatformRegistry(
        key="zhitong",
        display_name="智通直聘",
        filter_schema=schema,
        city_catalog=catalog,
        enabled_for_new_tasks=enabled,
        availability_reason="" if enabled else ZHITONG_AVAILABILITY_REASON,
        default_cdp_port=ZHITONG_DEFAULT_CDP_PORT,
        normalize_job_url_fn=normalize_zhitong_job_url,
        resolve_login_space_fn=resolve_zhitong_login_space,
        source_factory=None,
        districts_provider=zt_filters.list_zhitong_districts,
        district_finder=zt_filters.find_zhitong_district,
        activity_normalizer=normalize_zhitong_activity,
        supports_business_area=False,
    )
    register_platform(registry)
    return registry


_register_zhitong()
