# -*- coding: utf-8 -*-
"""智通详情状态机、活跃归一与合并测试（051 T009）。"""

from __future__ import annotations

import unittest

from webui import recruiter_activity
from webui.zhitong import detail_parser as dp


def _payload(**overrides):
    payload = {
        "state": "正常招聘",
        "positionKey": "abcKEY123",
        "url": "https://www.job5156.com/dongguan/job_abcKEY123?from=search",
        "title": "软件测试工程师",
        "company": "示例甲公司",
        "salary": "8-13K",
        "location": "东莞-南城街道",
        "experience": "经验3-5年",
        "degree": "本科",
        "jd": "岗位职责：负责测试。",
        "activeLabel": "30分钟前活跃",
        "welfareList": ["五险", "包吃"],
        "keywordTags": ["自动化测试"],
        "companyIndustry": "电气机械/器材",
        "companyScale": "100-499",
        "companyProperty": "民营",
        "refreshTimeText": "刚刚",
        "posId": "9000001",
        "cityName": "东莞",
        "townName": "南城街道",
        "cityCode": "14010000",
        "urlCityEn": "dongguan",
    }
    payload.update(overrides)
    return payload


class ZhitongDetailStateTest(unittest.TestCase):
    def test_active_with_body_is_ok(self) -> None:
        signal, detail = dp.parse_detail_dom(_payload())
        self.assertEqual(signal, "ok")
        self.assertEqual(detail["platform"], "zhitong")
        self.assertEqual(detail["platform_job_id"], "abcKEY123")
        self.assertEqual(detail["jd"], "岗位职责：负责测试。")
        self.assertEqual(
            detail["canonical_url"], "https://www.job5156.com/dongguan/job_abcKEY123",
        )
        self.assertEqual(detail["extra"]["welfare_list"], ["五险", "包吃"])
        self.assertEqual(detail["extra"]["keyword_tags"], ["自动化测试"])
        self.assertEqual(detail["extra"]["company_property"], "民营")

    def test_active_with_empty_body_is_invalid_output(self) -> None:
        signal, detail = dp.parse_detail_dom(_payload(jd="  "))
        self.assertEqual(signal, "invalid_output")
        self.assertEqual(detail["_failure_reason"], "empty_jd_body")

    def test_closed_states_are_not_found_even_with_jd(self) -> None:
        for state in ("停止招聘", "已过期"):
            signal, detail = dp.parse_detail_dom(_payload(state=state))
            self.assertEqual(signal, "not_found")
            self.assertNotIn("jd", detail)

    def test_unknown_or_missing_state_is_invalid_output(self) -> None:
        signal, detail = dp.parse_detail_dom(_payload(state="招聘中"))
        self.assertEqual((signal, detail["_failure_reason"]), ("invalid_output", "unknown_state"))
        signal, detail = dp.parse_detail_dom(_payload(state=""))
        self.assertEqual((signal, detail["_failure_reason"]), ("invalid_output", "unknown_state"))
        signal, detail = dp.parse_detail_dom(_payload(state="", missingContainer=True))
        self.assertEqual(
            (signal, detail["_failure_reason"]), ("invalid_output", "missing_pc_detail"),
        )
        self.assertEqual(dp.parse_detail_dom(None)[0], "invalid_output")

    def test_page_signals_take_priority(self) -> None:
        self.assertEqual(dp.parse_detail_dom(_payload(verification=True))[0], "verification")
        self.assertEqual(dp.parse_detail_dom(_payload(rate_limited=True))[0], "rate_limited")
        self.assertEqual(dp.parse_detail_dom(_payload(login_wall=True))[0], "not_logged_in")
        self.assertEqual(dp.parse_detail_dom(_payload(blocked=True))[0], "blocked")
        self.assertNotEqual(
            dp.parse_detail_dom(_payload(state="停止招聘", verification=True))[0],
            "not_found",
        )

    def test_never_returns_wall_signal_for_structure_errors(self) -> None:
        for payload in (_payload(state=""), _payload(state="未知"), None):
            self.assertNotIn(
                dp.parse_detail_dom(payload)[0],
                ("not_logged_in", "rate_limited", "blocked"),
            )


class ZhitongActivityTest(unittest.TestCase):
    def test_known_texts_lower_bound_zero(self) -> None:
        for text in ("当前在线", "30分钟前活跃", "今日活跃", "3小时前活跃", "刚刚活跃"):
            fact = dp.normalize_activity(text)
            self.assertTrue(fact["known"], text)
            self.assertEqual(fact["age_lower_days"], 0.0, text)
            self.assertEqual(fact["source"], "zhitong")

    def test_unknown_texts_not_known(self) -> None:
        for text in ("近期内活跃", "近期活跃", "", "乱码@@", None):
            fact = dp.normalize_activity(text)
            self.assertFalse(fact["known"], text)

    def test_fact_keys_match_recruiter_activity_contract(self) -> None:
        fact = dp.normalize_activity("3小时前活跃")
        self.assertEqual(
            set(fact),
            {"source", "text", "last_online_ms", "age_lower_days", "age_upper_days", "known"},
        )
        self.assertIsNone(recruiter_activity.evaluate(fact, 1))


class ZhitongMergeTest(unittest.TestCase):
    def _job(self):
        return {
            "platform": "zhitong",
            "platform_job_id": "abcKEY123",
            "title": "",
            "company": "示例甲公司",
            "salary": "",
            "location": "东莞-南城街道",
            "experience": "",
            "degree": "",
            "extra": {"welfare_list": ["五险", "包吃"], "numeric_id": "9000001"},
        }

    def test_merge_fills_missing_and_dedupes_lists(self) -> None:
        _signal, detail = dp.parse_detail_dom(_payload(welfareList=["包吃", "双休"]))
        job = dp.merge_detail_into_job(self._job(), detail)
        self.assertEqual(job["title"], "软件测试工程师")
        self.assertEqual(job["salary"], "8-13K")
        self.assertEqual(job["company"], "示例甲公司")
        self.assertEqual(job["extra"]["welfare_list"], ["五险", "包吃", "双休"])
        self.assertEqual(job["extra"]["numeric_id"], "9000001")
        self.assertEqual(job["extra"]["company_industry"], "电气机械/器材")
        self.assertEqual(job["extra"]["recruiter_activity_text"], "30分钟前活跃")
        self.assertEqual(job["jd"], "岗位职责：负责测试。")

    def test_merge_keeps_list_values_when_detail_blank(self) -> None:
        _signal, detail = dp.parse_detail_dom(_payload(companyIndustry=""))
        job = dp.merge_detail_into_job(
            {**self._job(), "extra": {"company_industry": "原行业"}}, detail,
        )
        self.assertEqual(job["extra"]["company_industry"], "原行业")


if __name__ == "__main__":
    unittest.main()
