# -*- coding: utf-8 -*-
"""智通 AI 平台适配器（051 私有树枝）。

只覆写平台差异：字段读取、码表映射、薪资区间与硬筛口径；共享判定算法仍在
``webui/ai_filters.py``。智通无融资阶段与公司性质码表，对应方法恒返回空集。
"""

from __future__ import annotations

from webui import recruiter_activity
from webui.ai_platform_adapter import PlatformAiAdapter
from webui.core import salary_monthly_bounds
from webui.zhitong import filters as zt_filters

def _salary_bounds_from_snapshot() -> dict[str, tuple[float, float | None]]:
    """薪资边界由官方快照派生（元 → 千元），避免与快照各存一份。"""
    result: dict[str, tuple[float, float | None]] = {}
    for band in zt_filters.salary_bands():
        value = str(band.get("value") or "")
        if not value:
            continue
        low = band.get("lo")
        high = band.get("hi")
        result[value] = (
            0.0 if low is None else float(low) / 1000.0,
            None if high is None else float(high) / 1000.0,
        )
    return result


_SALARY_BOUNDS: dict[str, tuple[float, float | None]] = _salary_bounds_from_snapshot()

_FIELD_EXTRA_KEYS = {
    "experience": ("experience", "jobExperience"),
    "degree": ("degree", "jobDegree"),
    "scale": ("company_scale", "companySize", "company_size"),
    "industry": ("company_industry", "industry", "industryName"),
}


class ZhitongAiAdapter(PlatformAiAdapter):
    """智通直聘 AI 适配器。"""

    key = "zhitong"

    filter_fields = ("experience", "degree", "scale", "industry")

    #: 智通「经验不限」（exp_any）是字段级不限制：远端不下发 workyearRangeList，
    #: 本地硬筛也必须放行，否则选了“不限”反而会把有经验值的岗位全部剔除。
    _UNRESTRICTED_CODES: dict[str, frozenset[str]] = {
        "experience": frozenset({"exp_any"}),
    }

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
        return str(code) in self._UNRESTRICTED_CODES.get(field, frozenset())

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
            "stage": self.job_stage_codes,
            "company_nature": self.job_company_nature_codes,
        }
        reader = readers.get(field)
        return reader(job) if reader is not None else set()

    def _codes_by_label(self, text: str, field: str) -> set[str]:
        if not text:
            return set()
        labels, _codes = self.option_maps(field)
        matched = {
            code for label, code in labels.items()
            if label and (label == text or label in text or text in label)
        }
        return matched

    def job_experience_codes(self, job: dict) -> set[str]:
        text = " | ".join(
            part for part in (
                self.job_field_text(job, "experience"),
                self._job_filter_tag_text(job),
            ) if part
        )
        return self._codes_by_label(text, "experience")

    def job_degree_codes(self, job: dict) -> set[str]:
        text = " | ".join(
            part for part in (
                self.job_field_text(job, "degree"),
                self._job_filter_tag_text(job),
            ) if part
        )
        return self._codes_by_label(text, "degree")

    def job_scale_codes(self, job: dict) -> set[str]:
        text = self.job_field_text(job, "scale")
        if not text:
            return set()
        labels, _codes = self.option_maps("scale")
        normalized = text.replace("人", "").replace("以上", "+")
        for label, code in labels.items():
            plain = label.replace("人", "").replace("以上", "+")
            if plain == normalized or plain in text or text in label:
                return {code}
        return set()

    def job_industry_codes(self, job: dict) -> set[str]:
        text = self.job_field_text(job, "industry")
        if not text:
            return set()
        for root in zt_filters.industry_roots():
            name = str(root.get("name") or "").strip()
            root_id = str(root.get("id"))
            if name and (name in text or text in name):
                return {root_id}
            for child in root.get("children") or []:
                child_name = str(child.get("name") or "").strip()
                if child_name and (child_name == text or child_name in text):
                    return {root_id}
        return set()

    def job_stage_codes(self, _job: dict) -> set[str]:
        return set()

    def job_company_nature_codes(self, _job: dict) -> set[str]:
        return set()

    def job_value_label(self, job: dict, field: str) -> str:
        if field in ("experience", "degree"):
            return self.job_field_text(job, field)
        return str(job.get(f"company_{field}") or "").strip()

    @staticmethod
    def _job_filter_tag_text(job: dict) -> str:
        extra = job.get("extra") if isinstance(job.get("extra"), dict) else {}
        parts: list[str] = []
        for key in ("welfare_list", "keyword_tags", "tags_list"):
            value = extra.get(key) if key in extra else job.get(key)
            if isinstance(value, list):
                parts.extend(str(item).strip() for item in value if str(item or "").strip())
            elif str(value or "").strip():
                parts.append(str(value).strip())
        return " | ".join(parts)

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
        # 树干调用方（screen_flow / ai_screening）统一读 ``.has_selection``
        # 与 ``.labels``；智通无领域语义时必须返回空选择对象而不是 None。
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
            ("company_property", "企业性质"),
        ):
            codes = criteria.get(key) or []
            if codes:
                lines.append(f"{label}：" + "、".join(str(code) for code in codes))
        activity = criteria.get(recruiter_activity.FIELD_KEY) or []
        if activity:
            labels = [
                recruiter_activity.FIELD_LABELS.get(str(code), str(code))
                for code in activity
            ]
            lines.append("招聘者活跃：" + "、".join(labels))
        return "\n".join(lines) if lines else "（无明确标准，宽松判断）"
