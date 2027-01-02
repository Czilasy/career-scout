# -*- coding: utf-8 -*-
"""猎聘平台注册：筛选 schema、城市目录、URL 归一与登录空间（054 树枝）。

模块加载时完成注册（与 ``platforms_qiancheng`` 同模式）。本模块不 import
``webui.platforms`` 门面，避免循环依赖。
"""

from __future__ import annotations

from webui import recruiter_activity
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
from webui.liepin import filters as lp_filters
from scripts.liepin.urls import (
    build_liepin_job_url,
    normalize_liepin_job_url,
)

LIEPIN_DEFAULT_CDP_PORT = 9226

LIEPIN_FILTER_SCHEMA_VERSION = lp_filters.LIEPIN_FILTER_SCHEMA_VERSION

LIEPIN_CITY_MAPPING_VERSION = lp_filters.LIEPIN_CITY_MAPPING_VERSION

LIEPIN_NATIONWIDE_CODE = lp_filters.LIEPIN_NATIONWIDE_CODE

LIEPIN_NATIONWIDE_NAME = lp_filters.LIEPIN_NATIONWIDE_NAME

#: 快照不完整时的可用性原因（只点名平台、只说中文）。
LIEPIN_AVAILABILITY_REASON = "猎聘 筛选选项 / 城市目录快照缺失或不完整"


def derive_liepin_profile_dir(boss_profile_dir: str) -> str:
    """派生猎聘 profile 目录 = boss_profile_dir + '.liepin'。"""
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return str(boss_profile_dir).rstrip("/\\") + ".liepin"


def resolve_liepin_login_space(
    browser_account: str, *, boss_profile_dir: str,
) -> LoginSpace:
    """猎聘登录空间：独立目录 .liepin，独立端口 9226。"""
    if not browser_account:
        raise ValueError(_MSG_BROWSER_ACCOUNT_REQUIRED)
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return LoginSpace(
        platform="liepin",
        browser_account=browser_account,
        profile_key=f"liepin:{browser_account}",
        cdp_port=LIEPIN_DEFAULT_CDP_PORT,
    )


def _option_pairs(rows: list[dict]) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in rows:
        code = str(item.get("code") or "").strip()
        label = str(item.get("label") or "").strip()
        if not code or not label or code in seen:
            continue
        seen.add(code)
        pairs.append((code, label))
    return tuple(pairs)


def _industry_pairs() -> tuple[tuple[str, str], ...]:
    """行业只暴露叶子码，标签采用「大类 / 叶子」形式。"""
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in lp_filters.industry_roots():
        root_label = str(root.get("label") or "").strip()
        for leaf in root.get("leaves") or []:
            code = str((leaf or {}).get("code") or "").strip()
            label = str((leaf or {}).get("label") or "").strip()
            if not code or not label or code in seen:
                continue
            seen.add(code)
            pairs.append((code, f"{root_label} / {label}" if root_label else label))
    return tuple(pairs)


def build_liepin_filter_schema() -> PlatformFilterSchema:
    """构建猎聘 8 字段筛选 schema；快照缺失时禁用新任务。"""
    options = lp_filters.load_filter_options()
    per_field = {
        "salary": _option_pairs(lp_filters.dictionary_options(options, "salary")),
        "experience": _option_pairs(lp_filters.dictionary_options(options, "experience")),
        "degree": _option_pairs(lp_filters.dictionary_options(options, "degree")),
        "industry": _industry_pairs(),
        "scale": _option_pairs(lp_filters.dictionary_options(options, "scale")),
        "finance_stage": _option_pairs(lp_filters.dictionary_options(options, "finance_stage")),
        "publish_time": _option_pairs(lp_filters.dictionary_options(options, "publish_time")),
        recruiter_activity.FIELD_KEY: tuple(recruiter_activity.filter_option_pairs()),
    }
    fields: list[FilterField] = []
    for key in lp_filters.LIEPIN_FILTER_FIELDS:
        pairs = per_field.get(key, ())
        fields.append(FilterField(
            key=key,
            label=lp_filters.FIELD_LABELS[key],
            multiple=False,
            options=tuple(FilterOption(value=value, label=label) for value, label in pairs),
            hidden=key == recruiter_activity.FIELD_KEY,
        ))
    enabled = bool(fields) and all(field.options for field in fields)
    return PlatformFilterSchema(
        platform="liepin",
        schema_version=LIEPIN_FILTER_SCHEMA_VERSION,
        enabled_for_new_tasks=enabled,
        fields=tuple(fields),
    )


class LiepinCityCatalog(PlatformCityCatalog):
    """猎聘城市目录：只支持城市，不提供区县。"""

    def find(self, name: str) -> CityEntry | None:
        entry = super().find(name)
        if entry is not None:
            return entry
        text = str(name or "").strip()
        if not text:
            return None
        if text in (LIEPIN_NATIONWIDE_NAME, LIEPIN_NATIONWIDE_CODE):
            # 全国是平台哨兵码 410，不进入 /api/options 的可选城市列表，但
            # 默认搜索与「全部」五轨在提交校验时必须能解析到它。
            return CityEntry(
                name=LIEPIN_NATIONWIDE_NAME,
                label=LIEPIN_NATIONWIDE_NAME,
                platform_code=LIEPIN_NATIONWIDE_CODE,
                mapping_version=LIEPIN_CITY_MAPPING_VERSION,
            )
        city = lp_filters.find_liepin_city(text)
        if city is None:
            return None
        for item in self.entries:
            if item.platform_code == str(city.get("code") or ""):
                return item
        return None


def build_liepin_city_catalog() -> LiepinCityCatalog:
    entries: list[CityEntry] = []
    for item in lp_filters.city_entries():
        name = str(item.get("name") or "").strip()
        code = str(item.get("code") or "").strip()
        if not name or not code:
            continue
        entries.append(CityEntry(
            name=name,
            label=str(item.get("label") or name),
            platform_code=code,
            mapping_version=LIEPIN_CITY_MAPPING_VERSION,
        ))
    return LiepinCityCatalog(
        platform="liepin",
        mapping_version=LIEPIN_CITY_MAPPING_VERSION,
        entries=tuple(entries),
    )


def _register_liepin() -> PlatformRegistry:
    """注册猎聘平台。"""
    schema = build_liepin_filter_schema()
    catalog = build_liepin_city_catalog()
    enabled = bool(schema.enabled_for_new_tasks and catalog.entries)
    registry = PlatformRegistry(
        key="liepin",
        display_name="猎聘",
        filter_schema=schema,
        city_catalog=catalog,
        enabled_for_new_tasks=enabled,
        availability_reason="" if enabled else LIEPIN_AVAILABILITY_REASON,
        default_cdp_port=LIEPIN_DEFAULT_CDP_PORT,
        normalize_job_url_fn=normalize_liepin_job_url,
        resolve_login_space_fn=resolve_liepin_login_space,
        source_factory=None,
        supports_business_area=False,
        districts_provider=lambda _city: [],
        district_finder=lambda _city, _code: None,
    )
    register_platform(registry)
    return registry


_register_liepin()
