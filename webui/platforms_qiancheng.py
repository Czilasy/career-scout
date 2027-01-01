# -*- coding: utf-8 -*-
"""前程无忧平台注册：筛选 schema、城市目录、URL 归一与登录空间（052 树枝）。

模块加载时完成注册（与 ``platforms_zhitong`` 同模式）。本模块不 import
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
from webui.qiancheng import filters as qc_filters
from scripts.qiancheng.urls import (
    normalize_qiancheng_job_url,
    build_qiancheng_job_url,
)

QIANCHENG_DEFAULT_CDP_PORT = 9225

QIANCHENG_FILTER_SCHEMA_VERSION = qc_filters.QIANCHENG_FILTER_SCHEMA_VERSION

QIANCHENG_CITY_MAPPING_VERSION = qc_filters.QIANCHENG_CITY_MAPPING_VERSION

#: 快照不完整时的可用性原因（只点名平台、只说中文）。
QIANCHENG_AVAILABILITY_REASON = "前程无忧 筛选选项 / 城市目录快照缺失或不完整"


def derive_qiancheng_profile_dir(boss_profile_dir: str) -> str:
    """派生前程无忧 profile 目录 = boss_profile_dir + '.qiancheng'。"""
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return str(boss_profile_dir).rstrip("/\\") + ".qiancheng"


def resolve_qiancheng_login_space(
    browser_account: str, *, boss_profile_dir: str,
) -> LoginSpace:
    """前程无忧登录空间：独立目录 .qiancheng，独立端口 9225。"""
    if not browser_account:
        raise ValueError(_MSG_BROWSER_ACCOUNT_REQUIRED)
    if not boss_profile_dir:
        raise ValueError(_MSG_BOSS_PROFILE_DIR_REQUIRED)
    return LoginSpace(
        platform="qiancheng",
        browser_account=browser_account,
        profile_key=f"qiancheng:{browser_account}",
        cdp_port=QIANCHENG_DEFAULT_CDP_PORT,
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
    """行业只暴露叶子码（大类码实测返回 0 条）。"""
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in qc_filters.industry_roots():
        root_label = str(root.get("label") or "").strip()
        for leaf in root.get("leaves") or []:
            code = str((leaf or {}).get("code") or "").strip()
            label = str((leaf or {}).get("label") or "").strip()
            if not code or not label or code in seen:
                continue
            seen.add(code)
            pairs.append((code, f"{root_label} / {label}" if root_label else label))
    return tuple(pairs)


def build_qiancheng_filter_schema() -> PlatformFilterSchema:
    """构建前程无忧 7 字段筛选 schema；快照缺失时禁用新任务。"""
    options = qc_filters.load_filter_options()
    per_field = {
        "salary": _option_pairs(qc_filters.dictionary_options(options, "salary")),
        "experience": _option_pairs(qc_filters.dictionary_options(options, "experience")),
        "degree": _option_pairs(qc_filters.dictionary_options(options, "degree")),
        "industry": _industry_pairs(),
        "scale": _option_pairs(qc_filters.dictionary_options(options, "scale")),
        "company_type": _option_pairs(qc_filters.dictionary_options(options, "company_type")),
        recruiter_activity.FIELD_KEY: tuple(recruiter_activity.filter_option_pairs()),
    }
    fields: list[FilterField] = []
    for key in qc_filters.QIANCHENG_FILTER_FIELDS:
        pairs = per_field.get(key, ())
        fields.append(FilterField(
            key=key,
            label=qc_filters.FIELD_LABELS[key],
            multiple=False,
            options=tuple(FilterOption(value=value, label=label) for value, label in pairs),
            # 前程无忧不提供招聘者活跃时间：统一映射仍需该键占位，但不展示。
            hidden=key == recruiter_activity.FIELD_KEY,
        ))
    enabled = bool(fields) and all(field.options for field in fields)
    return PlatformFilterSchema(
        platform="qiancheng",
        schema_version=QIANCHENG_FILTER_SCHEMA_VERSION,
        enabled_for_new_tasks=enabled,
        fields=tuple(fields),
    )


class QianchengCityCatalog(PlatformCityCatalog):
    """前程无忧城市目录：只支持城市，不提供区县。"""

    def find(self, name: str) -> CityEntry | None:
        entry = super().find(name)
        if entry is not None:
            return entry
        text = str(name or "").strip()
        if not text:
            return None
        city = qc_filters.find_qiancheng_city(text)
        if city is None:
            return None
        for item in self.entries:
            if item.platform_code == str(city.get("code") or ""):
                return item
        return None


def build_qiancheng_city_catalog() -> QianchengCityCatalog:
    entries: list[CityEntry] = []
    for item in qc_filters.city_entries():
        name = str(item.get("name") or "").strip()
        code = str(item.get("code") or "").strip()
        if not name or not code:
            continue
        entries.append(CityEntry(
            name=name,
            label=str(item.get("label") or name),
            platform_code=code,
            mapping_version=QIANCHENG_CITY_MAPPING_VERSION,
        ))
    return QianchengCityCatalog(
        platform="qiancheng",
        mapping_version=QIANCHENG_CITY_MAPPING_VERSION,
        entries=tuple(entries),
    )


def _register_qiancheng() -> PlatformRegistry:
    """注册前程无忧平台。"""
    schema = build_qiancheng_filter_schema()
    catalog = build_qiancheng_city_catalog()
    enabled = bool(schema.enabled_for_new_tasks and catalog.entries)
    registry = PlatformRegistry(
        key="qiancheng",
        display_name="前程无忧",
        filter_schema=schema,
        city_catalog=catalog,
        enabled_for_new_tasks=enabled,
        availability_reason="" if enabled else QIANCHENG_AVAILABILITY_REASON,
        default_cdp_port=QIANCHENG_DEFAULT_CDP_PORT,
        normalize_job_url_fn=normalize_qiancheng_job_url,
        resolve_login_space_fn=resolve_qiancheng_login_space,
        source_factory=None,
        supports_business_area=False,
        # 前程无忧只有城市码，没有区县；返回空目录而不是让通用层报“未知平台”。
        districts_provider=lambda _city: [],
        district_finder=lambda _city, _code: None,
    )
    register_platform(registry)
    return registry


_register_qiancheng()
