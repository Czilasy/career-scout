"""CDP source 工厂登记与装配（树干唯一扩展点）。

``app.py`` 不再按平台名写 if/elif：平台 source 工厂路径登记在
``platform_specs.PlatformSpec.source_factory``，本模块负责按注册项取工厂
并传入统一上下文。平台专属实现留在各自树枝，本模块只做装配。
"""

from __future__ import annotations

from typing import Any

from webui.platform_specs import get_platform_spec, load_factory
from webui.platforms_schema import UnknownPlatformError

__all__ = ["build_cdp_source", "make_boss_source", "make_zhilian_source"]


def make_boss_source(
    *,
    source_class,
    python_executable: str,
    artifact_root: str,
    cdp_port: int | None,
    browser_account: str | None,
    profile_key: str | None,
    run_id: str,
    in_process: bool,
    default_port: int,
    **_unused: Any,
):
    """BOSS source：显式接收冻结 cdp_port；缺省时退回默认端口。"""
    return source_class(
        python_executable=python_executable,
        artifact_root=artifact_root,
        cdp_port=int(cdp_port) if cdp_port else int(default_port),
        browser_account=str(browser_account or "").strip() or None,
        profile_key=str(profile_key or "").strip() or None,
        in_process=in_process,
        run_id=run_id,
    )


def make_zhilian_source(
    *,
    browser_account: str | None,
    cdp_port: int | None,
    profile_key: str | None,
    run_id: str,
    **_unused: Any,
):
    """智联 source：账号或端口缺失时不构造（与 001 合同一致）。"""
    if not browser_account or not cdp_port:
        return None
    from webui.source import ZhilianCdpSource

    return ZhilianCdpSource(
        browser_account=browser_account,
        cdp_port=int(cdp_port),
        profile_key=profile_key,
        run_id=run_id,
    )


def build_cdp_source(platform: str, **context: Any):
    """按平台注册项装配 source；未知平台显式报错，不落 BOSS 默认分支。"""
    spec = get_platform_spec(platform)
    if spec is None:
        raise UnknownPlatformError(f"未知平台键: {platform}")
    if spec.requires_frozen_identity:
        account = str(context.get("browser_account") or "").strip()
        if not account or not context.get("cdp_port"):
            # 恢复/重抓路径缺少冻结身份时拒绝构造，避免落到默认端口与当前窗口。
            return None
    factory = load_factory(spec.source_factory)
    if factory is None:
        raise UnknownPlatformError(f"平台 {platform} 未登记 source 工厂")
    return factory(**context)
