"""迁移前一致性备份判定（通用，无平台名）。

051 的备份阈值曾写死在智通迁移模块里，052 起统一由本模块按"当前已知
最高迁移版本"计算：源库版本低于目标版本就需要备份；文件名中的目标版本
在旧库（<28）仍写历史目标 28，避免改变既有备份命名口径。
"""

from __future__ import annotations

from webui.platform_specs import latest_migration_version

#: 历史备份文件名沿用目标版本 28（早于 28 的库）。
LEGACY_BACKUP_TARGET_VERSION = 28


def _target_version(target_version: int | None) -> int:
    if target_version is not None:
        return int(target_version)
    return int(latest_migration_version())


def should_backup_before_migration(
    source_version: int, *, target_version: int | None = None,
) -> bool:
    """升级前是否需要一致性备份：空库/未建库跳过，低于目标版本需要。"""
    try:
        version = int(source_version)
    except (TypeError, ValueError):
        return False
    target = _target_version(target_version)
    if target <= 0:
        return False
    return 1 <= version < target


def migration_backup_target_version(
    source_version: int, *, target_version: int | None = None,
) -> int:
    """备份文件名中的目标版本：28 之前写 28，其余写当前目标版本。"""
    target = _target_version(target_version)
    try:
        version = int(source_version)
    except (TypeError, ValueError):
        return LEGACY_BACKUP_TARGET_VERSION
    if version >= LEGACY_BACKUP_TARGET_VERSION:
        return target
    return LEGACY_BACKUP_TARGET_VERSION
