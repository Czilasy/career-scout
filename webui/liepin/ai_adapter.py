# -*- coding: utf-8 -*-
"""猎聘 AI 平台适配器（054 私有树枝）。

只覆写平台差异：字段读取、码表映射、薪资区间与硬筛口径；共享判定算法仍在
``webui/ai_filters.py``。
"""

from __future__ import annotations

import re

from webui import recruiter_activity
from webui.ai_platform_adapter import PlatformAiAdapter
from webui.core import salary_monthly_bounds
from webui.liepin import filters as lp_filters

_SALARY_RANGE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*[Kk]\s*-\s*(\d+(?:\.\d+)?)\s*[Kk]$")

_SALARY_OPEN_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*[Kk]\s*(以上|以下)$")


def parse_salary_label(label: str) -> tuple[float, float | None] | None:
    """官方薪资档位标签 → (低, 高) 千元；开区间用 None。"""
    text = str(label or "").strip()
    match = _SALARY_RANGE_RE.match(text)
    if match:
        return float(match.group(1)), float(match.group(2))
    match = _SALARY_OPEN_RE.match(text)
    if match:
        value = float(match.group(1))
        if match.group(2) == "以下":
            return (0.0, value)
        return (value, None)
    return None


def _salary_bounds_from_snapshot() -> dict[str, tuple[float, float | None]]:
    result: dict[str, tuple[float, float | None]] = {}
    for item in lp_filters.salary_options():
        code = str(item.get("code") or "")
        bound = parse_salary_label(str(item.get("label") or ""))
        if code and bound is not None:
            result[code] = bound
    return result


_SALARY_BOUNDS: dict[str, tuple[float, float | None]] = _salary_bounds_from_snapshot()

_FIELD_EXTRA_KEYS = {
    "experience": ("experience", "jobExperience"),
    "degree": ("degree", "jobDegree"),
    "scale": ("company_scale", "companySize", "company_size"),
    "industry": ("company_industry", "industry", "industryName"),
    "finance_stage": ("company_stage", "companyStage", "finance_stage"),
}


class LiepinAiAdapter(PlatformAiAdapter):
    """猎聘 AI 适配器。"""

    key = "liepin"

    filter_fields = ("experience", "degree", "scale", "industry")

    def option_maps(self, field: str) -> tuple[dict[str, str], dict[str, str]]:
        from webui.platforms import get_platform

        schema_field = get_platform(self.key).filter_schema.get_field(field)
        if schema_field is None:
            raise ValueError(f"platform schema missing field: {self.key}.{field}")
        code_to_label = {option.value: option.label for option in schema_field.options}
        return ({label: code for code, label in code_to_label.items()}, code_to_label)

    def job_field_text(self, job: dict, field: str) -> str:
        extra = job.get("extra") if isinstance(job.get("extra"), dict) else {}
        for key in _FIELD_EXTRA_KEYS.get(field, ()):
            value = job.get(key) or extra.get(key)
            if str(value or "").strip():
                return str(value).strip()
        return ""

    def is_unrestricted(self, field: str, code: object) -> bool:
        return False

    def screen_hard_fields_text(self, *, domain_active=False) -> str:
        return "薪资/经验/学历/规模" if domain_active else "薪资/经验/学历/规模/行业"

    def screen_fields(self, job: dict) -> tuple[str, ...]:
        return (
            self.job_field_text(job, "degree"),
            self.job_field_text(job, "experience"),
            self.job_field_text(job, "scale"),
            self.job_field_text(job, "industry"),
        )

    def detail_fields(self, job: dict, *, domain_active=False) -> dict[str, str]:
        degree, experience, scale, industry = self.screen_fields(job)
        fields = {
            "experience": experience,
            "degree": degree,
            "company_scale": scale,
            "industry": industry,
        }
        stage = self.job_field_text(job, "finance_stage")
        if stage:
            fields["company_stage"] = stage
        if domain_active:
            company = str(job.get("company") or "").strip()
            if company:
                fields["company"] = company
        return fields

    def job_codes(self, job: dict, field: str) -> set[str]:
        readers = {
            "experience": self.job_experience_codes,
            "degree": self.job_degree_codes,
            "scale": self.job_scale_codes,
            "industry": self.job_industry_codes,
            "finance_stage": self.job_stage_codes,
            "company_nature": self.job_company_nature_codes,
        }
        reader = readers.get(field)
        return reader(job) if reader is not None else set()

    def _codes_by_label(self, text: str, field: str) -> set[str]:
        if not text:
            return set()
        labels, _codes = self.option_maps(field)
        return {
            code for label, code in labels.items()
            if label and (label == text or label in text or text in label)
        }

    def job_experience_codes(self, job: dict) -> set[str]:
        return self._codes_by_label(self.job_field_text(job, "experience"), "experience")

    def job_degree_codes(self, job: dict) -> set[str]:
        return self._codes_by_label(self.job_field_text(job, "degree"), "degree")

    def job_scale_codes(self, job: dict) -> set[str]:
        return self._codes_by_label(self.job_field_text(job, "scale"), "scale")

    def job_industry_codes(self, job: dict) -> set[str]:
        text = self.job_field_text(job, "industry")
        if not text:
            return set()
        labels, _codes = self.option_maps("industry")
        matched = {
            code for label, code in labels.items()
            if label.endswith(" / " + text) or label == text or text in label
        }
        return matched

    def job_stage_codes(self, job: dict) -> set[str]:
        return self._codes_by_label(self.job_field_text(job, "finance_stage"), "finance_stage")

    def job_company_nature_codes(self, _job: dict) -> set[str]:
        return set()

    def job_value_label(self, job: dict, field: str) -> str:
        if field in ("experience", "degree"):
            return self.job_field_text(job, field)
        return str(job.get(f"company_{field}") or self.job_field_text(job, field) or "").strip()

    def salary_selected_bounds(self, selected_codes: object) -> list[tuple[float, float | None]]:
        bounds: list[tuple[float, float | None]] = []
        for code in selected_codes or []:
            bound = _SALARY_BOUNDS.get(str(code))
            if bound is not None and bound not in bounds:
                bounds.append(bound)
        return bounds

    def salary_hard_mismatch(self, salary_text: object, selected_codes: object) -> bool:
        if not selected_codes:
            return False
        job_bounds = salary_monthly_bounds(salary_text)
        if job_bounds is None:
            return False
        selected_bounds = self.salary_selected_bounds(selected_codes)
        if not selected_bounds:
            return False
        job_low, job_high = job_bounds
        return not any(
            job_low < (high if high is not None else float("inf"))
            and job_high >= low
            for low, high in selected_bounds
        )

    def domain_selection(self, criteria):
        from webui.ai_domain_policy import empty_selection

        del criteria
        return empty_selection()

    def build_criteria_description(self, criteria: dict) -> str:
        lines: list[str] = []
        summary = str(criteria.get("profile_summary") or "").strip()
        if summary:
            lines.append(f"候选人画像（仅用于放宽，不作为硬条件）：{summary}")
        if criteria.get("city"):
            lines.append(f"城市：{criteria.get('city')}")
        for key, label in (
            ("salary", "期望薪资（档位）"),
            ("experience", "经验要求"),
            ("degree", "学历要求"),
            ("industry", "行业"),
            ("scale", "公司规模"),
            ("finance_stage", "融资阶段"),
            ("publish_time", "发布时间"),
        ):
            codes = criteria.get(key) or []
            if codes:
                try:
                    code_to_label = self.option_maps(key)[1]
                except ValueError:
                    code_to_label = {}
                pieces: list[str] = []
                for code in codes:
                    raw_code = str(code)
                    mapped = str(code_to_label.get(raw_code) or "").strip()
                    pieces.append(
                        f"{raw_code}（{mapped}）" if mapped and mapped != raw_code else raw_code
                    )
                lines.append(f"{label}：" + "、".join(pieces))
        activity = criteria.get(recruiter_activity.FIELD_KEY) or []
        if activity:
            labels = [
                recruiter_activity.FIELD_LABELS.get(str(code), str(code))
                for code in activity
            ]
            lines.append("招聘者活跃：" + "、".join(labels))
        return "\n".join(lines) if lines else "（无明确标准，宽松判断）"
