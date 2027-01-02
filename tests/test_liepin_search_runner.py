# -*- coding: utf-8 -*-
"""054：猎聘列表预检、请求构造、分页 runner 与信号测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.liepin import search
from webui.liepin.input_adapter import build_liepin_plan_item

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "liepin"
FIXTURE = FIXTURE_DIR / "search_job_page_0.json"


def fixture_payload() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def make_response(*, cards=None, current_page=0, total_page=21, total_counts=807, flag=1, code=None):
    payload = fixture_payload()
    data = payload["data"]
    if cards is not None:
        data["data"]["jobCardList"] = cards
    data["pagination"] = {
        "currentPage": current_page, "pageSize": 40, "hasNext": False,
        "totalPage": total_page, "totalCounts": total_counts,
    }
    if flag != 1:
        payload = {"flag": flag, "data": data}
        if code:
            payload["code"] = code
    return payload


def distinct_cards(page_idx: int, limit: int | None = None) -> list[dict]:
    """为第 page_idx 页生成与首页不重复的卡片；page_idx=0 保持夹具原样。"""
    cards = json.loads(json.dumps(fixture_payload()["data"]["data"]["jobCardList"], ensure_ascii=False))
    if limit is not None:
        cards = cards[:limit]
    if page_idx == 0:
        return cards
    for idx, card in enumerate(cards):
        job_id = f"{page_idx + 1}{idx:07d}"
        card["job"]["jobId"] = job_id
        card["job"]["link"] = f"https://www.liepin.com/job/19{job_id}.shtml"
    return cards


def wrapper(payload: dict) -> dict:
    return {"httpStatus": 200, "url": search.LIST_API_URL, "text": json.dumps(payload, ensure_ascii=False)}


def plan(target_pages=1, start_page=1, city="全国"):
    return build_liepin_plan_item(
        keyword="Python", city=city, location={}, combo_key="",
        target_pages=target_pages, start_page=start_page,
        list_output_path=None, source_filters={},
    )


class LiepinSearchRunnerTests(unittest.TestCase):
    def test_classify_page_and_list_payloads(self):
        self.assertEqual(search.classify_page_payload({
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "岗位搜索结果", "html": "", "loggedIn": True,
        }), "ok")
        self.assertEqual(search.classify_page_payload({"url": "about:blank"}), "about_blank")
        self.assertEqual(search.classify_page_payload({
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "岗位搜索结果", "html": "", "loggedIn": False,
        }), "not_logged_in")
        self.assertEqual(search.classify_page_payload({
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "首页 | 登录 | 注册 岗位搜索结果", "html": "", "loggedIn": True,
        }), "ok")
        self.assertEqual(search.classify_page_payload({
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "登录/注册 查看职位", "html": "", "loggedIn": None,
        }), "login_wall")
        self.assertEqual(search.classify_list_payload(wrapper(make_response())), "ok")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("true_zero.json"))), "ok")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("list_page_20_last.json"))), "ok")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("list_page_21_overflow.json"))), "invalid_output")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("invalid_structure.json"))), "invalid_output")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("api_error_1400.json"))), "invalid_output")
        self.assertEqual(search.classify_list_payload(wrapper(load_fixture("api_risk_zero.json"))), "risk_control")
        self.assertEqual(search.classify_list_payload(wrapper({"flag": 0})), "risk_control")
        self.assertEqual(search.classify_list_payload({"url": "https://safe.liepin.com/captcha"}), "verification")
        self.assertEqual(search.classify_page_payload({**load_fixture("verification_captcha.json"), "readyState": "complete"}), "verification")
        self.assertEqual(search.classify_page_payload(load_fixture("login_wall.json")), "login_wall")
        self.assertEqual(search.classify_page_payload(load_fixture("rate_limit_text.json")), "rate_limited")
        self.assertEqual(search.classify_page_payload(load_fixture("about_blank.json")), "about_blank")
        self.assertEqual(search.classify_page_payload({
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "岗位搜索结果", "html": "<script src='/captcha.js'></script>", "loggedIn": True,
        }), "ok")

    def test_preflight_signals(self):
        ok_payload = {
            "url": "https://www.liepin.com/zhaopin/", "readyState": "complete",
            "text": "岗位搜索结果内容足够长", "html": "", "loggedIn": True,
        }
        self.assertEqual(search.preflight(9226, evaluate=lambda _expr: ok_payload, sleeper=lambda *_: None), "ok")
        self.assertEqual(
            search.preflight(9226, evaluate=lambda _expr: {**ok_payload, "loggedIn": False}, sleeper=lambda *_: None),
            "not_logged_in",
        )
        self.assertEqual(
            search.preflight(9226, evaluate=lambda _expr: {"url": "about:blank"}, sleeper=lambda *_: None),
            "about_blank",
        )

    def test_request_payload_fields_and_no_salary_code(self):
        body = search.build_request_payload(
            plan(city="上海"), {"workYearCode": "3$5", "salaryCode": "5$10", "pubTime": "1"}, 2,
            {"sfrom": "search_job_pc", "ckId": "ctx", "scene": "init", "skId": "ctx", "fkId": "ctx"},
        )
        form = body["data"]["mainSearchPcConditionForm"]
        self.assertEqual(form["currentPage"], 1)
        self.assertEqual(form["pageSize"], 40)
        self.assertEqual(form["dq"], "020")
        self.assertEqual(form["city"], "020")
        self.assertEqual(form["workYearCode"], "3$5")
        self.assertEqual(form["pubTime"], "1")
        self.assertEqual(form["salaryCode"], "")
        self.assertEqual(body["data"]["passThroughForm"]["scene"], "init")

    def test_run_search_plan_paginates_and_stops_at_target(self):
        calls = []
        responses = [wrapper(make_response(cards=distinct_cards(0), current_page=0, total_page=3)),
                     wrapper(make_response(cards=distinct_cards(1), current_page=1, total_page=3))]

        def fake_evaluate(expr):
            calls.append(expr)
            return responses[len(calls) - 1]

        result = search.run_search_plan(plan(target_pages=2), evaluate=fake_evaluate, sleeper=lambda *_: None)
        self.assertEqual(result["signal"], "ok")
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertTrue(result["scope_complete"])
        self.assertEqual(len(result["jobs"]), 84)
        self.assertEqual(len(result["page_evidence"]), 2)
        self.assertIn('"currentPage":1', calls[1].replace(" ", ""))

    def test_platform_limit_stops_without_out_of_range_request(self):
        calls = []

        def fake_evaluate(expr):
            calls.append(expr)
            page_no = len(calls) - 1
            cards = distinct_cards(page_no, 3 if page_no == 1 else None)
            return wrapper(make_response(cards=cards, current_page=page_no, total_page=2))

        result = search.run_search_plan(plan(target_pages=5), evaluate=fake_evaluate, sleeper=lambda *_: None)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["stop_reason"], "platform_limit")
        self.assertTrue(result["platform_cap"])
        self.assertTrue(result["source_exhausted"])
        self.assertEqual(len(result["jobs"]), 45)

    def test_empty_page_and_all_seen_page(self):
        empty = search.run_search_plan(
            plan(target_pages=2),
            evaluate=lambda _expr: wrapper(load_fixture("true_zero.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(empty["stop_reason"], "empty_page")
        self.assertEqual(empty["signal"], "ok")
        self.assertFalse(empty["platform_cap"])
        self.assertTrue(empty["source_exhausted"])
        same = search.run_search_plan(
            plan(target_pages=3),
            evaluate=lambda _expr: wrapper(make_response(cards=distinct_cards(0), current_page=0, total_page=5)),
            sleeper=lambda *_: None,
        )
        # 第一页接受 42，第二页与首页前两张重复 -> all_seen_page 在第二页提前停止。
        calls = 0

        def all_dup_eval(_expr):
            nonlocal calls
            calls += 1
            payload = fixture_payload() if calls == 1 else load_fixture("all_duplicate_page.json")
            return wrapper(payload)

        dup = search.run_search_plan(plan(target_pages=3), evaluate=all_dup_eval, sleeper=lambda *_: None)
        self.assertEqual(dup["stop_reason"], "all_seen_page")
        self.assertEqual(len(dup["jobs"]), 42)
        self.assertEqual(dup["quality_counts"]["duplicate_filtered"], 2)
        self.assertEqual(calls, 2)
        # 完全重复页（同一响应重复返回）同样停且不无限翻页。
        self.assertEqual(same["stop_reason"], "all_seen_page")
        self.assertEqual(len(same["jobs"]), 42)
        self.assertEqual(same["quality_counts"]["duplicate_filtered"], 42)

    def test_card_anomalies_page_is_invalid_output(self):
        result = search.run_search_plan(
            plan(target_pages=2),
            evaluate=lambda _expr: wrapper(load_fixture("card_anomalies.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(result["signal"], "invalid_output")
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["stop_reason"], "invalid_page")
        self.assertFalse(result["scope_complete"])

    def test_known_total_page_resume_never_requests_out_of_range(self):
        calls = []
        resume = {**plan(target_pages=30, start_page=22), "known_total_pages": 21}
        blocked = search.run_search_plan(
            resume,
            evaluate=lambda expr: calls.append(expr) or wrapper(load_fixture("list_page_21_overflow.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(calls, [])
        self.assertEqual(blocked["stop_reason"], "platform_limit")
        self.assertTrue(blocked["platform_cap"])
        self.assertTrue(blocked["source_exhausted"])
        self.assertEqual(blocked["jobs"], [])

    def test_last_valid_page_uses_total_page_and_never_requests_overflow(self):
        calls = []
        result = search.run_search_plan(
            {**plan(target_pages=30, start_page=21), "known_total_pages": 21},
            evaluate=lambda expr: calls.append(expr) or wrapper(load_fixture("list_page_20_last.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["stop_reason"], "platform_limit")
        self.assertTrue(result["platform_cap"])

    def test_signal_failures_stop_loop(self):
        risk = search.run_search_plan(
            plan(target_pages=2),
            evaluate=lambda _expr: wrapper(load_fixture("api_risk_zero.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(risk["signal"], "risk_control")
        self.assertEqual(risk["jobs"], [])
        bad_structure = search.run_search_plan(
            plan(target_pages=2),
            evaluate=lambda _expr: wrapper(load_fixture("invalid_structure.json")),
            sleeper=lambda *_: None,
        )
        self.assertEqual(bad_structure["signal"], "invalid_output")
        verify = search.run_search_plan(
            plan(target_pages=2),
            evaluate=lambda _expr: {"httpStatus": 200, "url": "https://safe.liepin.com/captcha", **load_fixture("verification_captcha.json")},
            sleeper=lambda *_: None,
        )
        self.assertEqual(verify["signal"], "verification")

    def test_cancel_before_first_page(self):
        result = search.run_search_plan(
            plan(), evaluate=lambda _expr: wrapper(make_response()), sleeper=lambda *_: None,
            cancel_check=lambda: True,
        )
        self.assertEqual(result["stop_reason"], "cancelled")
        self.assertEqual(result["jobs"], [])


if __name__ == "__main__":
    unittest.main()
