"""平台迁移登记表：按版本懒加载迁移模块，树枝缺失时跳过并记录。

树干不再直接 import 任何平台迁移模块。每个平台在
``platform_specs.PlatformSpec.migration_module`` 登记模块路径，模块需提供
``rebuild_flow_tables(conn)``。模块缺失（树枝被删除）时本模块返回
``False``，调用方记录"已跳过"，不阻断服务启动与迁移执行。
"""

from __future__ import annotations

import importlib
from collections.abc import Callable

from webui.platform_specs import migration_specs


Runner = Callable[[object], None]

#: 平台迁移模块统一入口函数名。
MIGRATION_ENTRY = "rebuild_flow_tables"


def migration_module_for(version: int) -> str:
    """按迁移版本返回模块路径；未登记返回空串。"""
    for spec in migration_specs():
        if int(spec.migration_version) == int(version):
            return spec.migration_module
    return ""


def load_migration_runner(version: int) -> Runner | None:
    """懒加载迁移入口；模块缺失返回 None（树枝被删除时的可运行路径）。"""
    module_path = migration_module_for(version)
    if not module_path:
        return None
    try:
        module = importlib.import_module(module_path)
    except ImportError:
        return None
    runner = getattr(module, MIGRATION_ENTRY, None)
    return runner if callable(runner) else None


def run_platform_migration(version: int, conn) -> bool:
    """执行指定版本平台迁移；返回是否真正执行。"""
    runner = load_migration_runner(version)
    if runner is None:
        return False
    runner(conn)
    return True


def registered_versions() -> tuple[int, ...]:
    """已登记的平台迁移版本（升序）。"""
    return tuple(int(spec.migration_version) for spec in migration_specs())
