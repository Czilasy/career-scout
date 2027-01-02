"""平台装配规格：新增平台唯一允许改动的树干注册点。

本模块只放"装配元数据"：平台键、显示名、短标签、默认端口、profile 后缀、
树枝注册模块、适配器/source 工厂的延迟加载路径、迁移模块、去重对手与
配置包快照键。这里不放任何平台私有码值（城市码、薪资档位、字段枚举、
能力判定），那些必须留在各平台树枝与 ``data/`` 快照里。

依赖方向：本模块只依赖标准库，任何树干/树枝模块都可以 import 它，不会
形成循环导入。新增平台时在 ``PLATFORM_SPECS`` 追加一项，并在树枝模块
中完成注册；除此之外树干文件不应再出现该平台的名字。
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib
from typing import Any, Callable


@dataclass(frozen=True)
class PlatformSpec:
    """单个平台的装配规格（纯元数据，不含私有码值）。"""

    key: str
    display_name: str
    short_label: str
    default_cdp_port: int
    #: profile 目录后缀；BOSS 为空串（沿用账号原始目录）。
    profile_suffix: str
    #: 平台注册模块（import 后完成 register_platform）。
    registration_module: str
    #: 输入适配器延迟加载路径 ``<module>:<attr>``，为空表示无需加载器。
    input_adapter_factory: str = ""
    #: AI 适配器延迟加载路径 ``<module>:<attr>``。
    ai_adapter_factory: str = ""
    #: source 工厂延迟加载路径 ``<module>:<attr>``。
    source_factory: str = ""
    #: 迁移模块（懒加载；缺失时跳过并记录，不阻断启动）。
    migration_module: str = ""
    #: 迁移版本号；0 表示该平台没有独立迁移。
    migration_version: int = 0
    #: 单向去重对手（不遍历总名单，防总名单扩张污染）。
    dedupe_peers: tuple[str, ...] = ()
    #: 配置包/条件快照里的平台键。
    snapshot_key: str = ""
    #: 该平台的专属筛选键（条件快照 exclusiveValues 的结构权威）。
    exclusive_keys: tuple[str, ...] = ()
    #: source 工厂是否要求完整冻结身份（账号 + CDP 端口）；BOSS 兼容旧入口可为 False。
    requires_frozen_identity: bool = True

    def __post_init__(self) -> None:
        if not self.key or not self.display_name or not self.short_label:
            raise ValueError("PlatformSpec.key/display_name/short_label 不能为空")
        if self.default_cdp_port <= 0:
            raise ValueError("PlatformSpec.default_cdp_port 必须为正整数")
        if not self.registration_module:
            raise ValueError("PlatformSpec.registration_module 不能为空")


PLATFORM_SPECS: tuple[PlatformSpec, ...] = (
    PlatformSpec(
        key="boss",
        display_name="BOSS直聘",
        short_label="BOSS",
        default_cdp_port=9222,
        profile_suffix="",
        registration_module="webui.platforms_boss",
        source_factory="webui.source_factories:make_boss_source",
        dedupe_peers=("zhilian",),
        snapshot_key="boss",
        exclusive_keys=("stage",),
        requires_frozen_identity=False,
    ),
    PlatformSpec(
        key="zhilian",
        display_name="智联招聘",
        short_label="智联",
        default_cdp_port=9223,
        profile_suffix=".zhilian",
        registration_module="webui.platforms_zhilian",
        source_factory="webui.source_factories:make_zhilian_source",
        dedupe_peers=("boss",),
        snapshot_key="zhilian",
        exclusive_keys=("company_nature",),
    ),
    PlatformSpec(
        key="zhitong",
        display_name="智通直聘",
        short_label="智通",
        default_cdp_port=9224,
        profile_suffix=".zhitong",
        registration_module="webui.platforms_zhitong",
        input_adapter_factory="webui.zhitong.input_adapter:ZHITONG_INPUT_ADAPTER",
        ai_adapter_factory="webui.zhitong.ai_adapter:ZhitongAiAdapter",
        source_factory="webui.zhitong.source:make_zhitong_cdp_source",
        migration_module="webui.zhitong_migration",
        migration_version=41,
        dedupe_peers=("boss", "zhilian"),
        snapshot_key="zhitong",
        exclusive_keys=(
            "company_property", "welfare_tags", "job_category",
            "update_in", "urgent_only", "sort_by",
        ),
    ),
    PlatformSpec(
        key="qiancheng",
        display_name="前程无忧",
        short_label="前程",
        default_cdp_port=9225,
        profile_suffix=".qiancheng",
        registration_module="webui.platforms_qiancheng",
        input_adapter_factory="webui.qiancheng.input_adapter:QIANCHENG_INPUT_ADAPTER",
        ai_adapter_factory="webui.qiancheng.ai_adapter:QianchengAiAdapter",
        source_factory="webui.qiancheng.source:make_qiancheng_cdp_source",
        migration_module="webui.qiancheng_migration",
        migration_version=42,
        dedupe_peers=("boss", "zhilian", "zhitong"),
        snapshot_key="qiancheng",
        exclusive_keys=("company_type",),
    ),
    PlatformSpec(
        key="liepin",
        display_name="猎聘",
        short_label="猎聘",
        default_cdp_port=9226,
        profile_suffix=".liepin",
        registration_module="webui.platforms_liepin",
        input_adapter_factory="webui.liepin.input_adapter:LIEPIN_INPUT_ADAPTER",
        ai_adapter_factory="webui.liepin.ai_adapter:LiepinAiAdapter",
        source_factory="webui.liepin.source:make_liepin_cdp_source",
        migration_module="webui.liepin.migration",
        migration_version=43,
        dedupe_peers=("boss", "zhilian", "zhitong", "qiancheng"),
        snapshot_key="liepin",
        exclusive_keys=("finance_stage", "publish_time"),
    ),
)


PLATFORM_SPEC_BY_KEY: dict[str, PlatformSpec] = {
    spec.key: spec for spec in PLATFORM_SPECS
}

#: 已知（规格允许）的平台键，顺序即界面顺序。
PLATFORM_KEYS: tuple[str, ...] = tuple(spec.key for spec in PLATFORM_SPECS)

#: 旧快照/旧配置必须始终包含的平台键；其余平台按"存在才必填"处理。
REQUIRED_SNAPSHOT_KEYS: tuple[str, ...] = ("boss", "zhilian")


def platform_keys() -> tuple[str, ...]:
    """返回已知平台键（派生自唯一注册点）。"""
    return PLATFORM_KEYS


def get_platform_spec(key: str | None) -> PlatformSpec | None:
    """按平台键取装配规格；未知返回 None。"""
    return PLATFORM_SPEC_BY_KEY.get(str(key or ""))


def require_platform_spec(key: str | None) -> PlatformSpec:
    """按平台键取装配规格；未知抛 KeyError（由调用方转成平台异常）。"""
    spec = get_platform_spec(key)
    if spec is None:
        raise KeyError(str(key or ""))
    return spec


def derive_profile_dir(key: str | None, boss_profile_dir: str) -> str:
    """按装配规格派生平台 profile 目录；未知平台或空目录抛 ValueError。"""
    spec = get_platform_spec(key)
    if spec is None:
        raise ValueError(f"未知平台键: {key}")
    if not boss_profile_dir:
        raise ValueError("boss_profile_dir 不能为空")
    return str(boss_profile_dir).rstrip("/\\") + spec.profile_suffix


def load_factory(dotted: str) -> Callable[..., Any] | None:
    """加载 ``<module>:<attr>`` 工厂；空路径返回 None，模块缺失抛 ImportError。"""
    path = str(dotted or "").strip()
    if not path:
        return None
    module_path, _, attr = path.partition(":")
    if not module_path or not attr:
        raise ValueError(f"非法工厂路径: {path}")
    module = importlib.import_module(module_path)
    factory = getattr(module, attr, None)
    if factory is None:
        raise ImportError(f"工厂缺失: {path}")
    return factory


def latest_migration_version() -> int:
    """当前已知平台迁移的最高版本；无迁移时为 0。"""
    return max((spec.migration_version for spec in PLATFORM_SPECS), default=0)


def migration_specs() -> tuple[PlatformSpec, ...]:
    """已登记迁移的平台规格（按版本升序）。"""
    return tuple(
        sorted(
            (spec for spec in PLATFORM_SPECS if spec.migration_version > 0),
            key=lambda spec: spec.migration_version,
        )
    )
