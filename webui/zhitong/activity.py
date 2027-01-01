# -*- coding: utf-8 -*-
"""智通招聘者活跃事实归一（051 私有树枝）。"""

from __future__ import annotations

from webui.recruiter_activity import FIELD_KEY, _unknown_fact


def normalize_activity(detail: dict) -> dict | None:
    extra = detail.get("extra")
    fact = extra.get(FIELD_KEY) if isinstance(extra, dict) else None
    if isinstance(fact, dict):
        return fact
    text = detail.get("recruiter_activity_text")
    if not text:
        # 与 BOSS/智联一致：详情里没有任何活跃线索时不写占位事实。
        return None
    return _unknown_fact("zhitong", text)
