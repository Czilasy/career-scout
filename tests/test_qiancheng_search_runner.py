# -*- coding: utf-8 -*-
"""052 T022/T041：前程无忧分页 runner、平台上限与验证信号测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scripts.qiancheng.search import (
    build_list_url,
    classify_list_payload,
    classify_page_payload,
    run_search_plan,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "qiancheng"


def _load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _plan(**overrides):
    plan = {
        "platform": "qiancheng",
        "keyword": "Python",
        "city": {"name": "上海", "platform_code": "020000", "mapping_version": 1},
        "route_city_code": "020000",
        "target_pages": 2,
        "start_page": 1,
        "page_size": 20,
        "existing_jobs": [],
        "remote_params": {},
    }
    plan.update(overrides)
    return plan


def _evaluate_by_page(pages: dict[int, object]):
    def evaluate(expression: str):
        url = expression.split('var url = "', 1)[1].split('";', 1)[0]
        page = int(parse_qs(urlsplit(url).query)["pageNum"][0])
        return pages.get(page, _load("list_page_51_empty.json"))

    return evaluate


class QianchengSearchRunnerTests(unittest.TestCase):
    def test_build_list_url_uses_official_contract(self):
        url = build_list_url(_plan(), {"salary": "05", "companyType": "04"}, 3)
        query = parse_qs(urlsplit(url).query)
        self.assertTrue(url.startswith("https://we.51job.com/api/job/search-pc?"))
        self.assertEqual(query["api_key"], ["51job"])
        self.assertEqual(query["jobArea"], ["020000"])
        self.assertEqual(query["pageNum"], ["3"])
        self.assertEqual(query["pageSize"], ["20"])
        self.assertEqual(query["salary"], ["05"])
        self.assertEqual(query["companyType"], ["04"])
        self.assertNotIn("sign", query)

    def test_nationwide_omits_job_area(self):
        url = build_list_url(
            _plan(city={"name": "全国", "platform_code": "", "mapping_version": 1},
                  route_city_code=""),
            {}, 1,
        )
        self.assertNotIn("jobArea=", url)

    def test_status_must_be_string_one(self):
        self.assertEqual(classify_list_payload(_load("list_page_1.json")), "ok")
        self.assertEqual(classify_list_payload({"status": 1, "resultbody": {"job": {}}}), "invalid_output")
        self.assertEqual(classify_list_payload(_load("invalid_structure.json")), "invalid_output")
        self.assertEqual(classify_list_payload(_load("verification_waf.json")), "verification")

    def test_page_payload_classification(self):
        self.assertEqual(classify_page_payload(_load("verification_waf.json")), "verification")
        self.assertEqual(
            classify_page_payload({"url": "https://login.51job.com/x", "text": "请登录"}),
            "login_wall",
        )
        # 游客页正文里的登录引导文案不能把整轨判成登录墙。
        self.assertEqual(
            classify_page_payload({
                "url": "https://we.51job.com/pc/search",
                "text": "登录后查看更多岗位，游客也可以直接搜索。",
            }),
            "ok",
        )

    def test_target_pages_stops_cleanly(self):
        result = run_search_plan(
            _plan(target_pages=1),
            evaluate=_evaluate_by_page({1: _load("list_page_1.json")}),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["signal"], "ok")
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertEqual(len(result["page_evidence"]), 1)
        self.assertEqual(result["page_evidence"][0]["total_count"], 997)
        self.assertTrue(result["page_evidence"][0]["scope_complete"])

    def test_resume_from_page_2_fetches_only_remaining_pages(self):
        fetched: list[int] = []

        def evaluate(expression: str):
            url = expression.split('var url = "', 1)[1].split('";', 1)[0]
            page = int(parse_qs(urlsplit(url).query)["pageNum"][0])
            fetched.append(page)
            payload = json.loads(json.dumps(_load("list_page_1.json")))
            for index, item in enumerate(payload["resultbody"]["job"]["items"]):
                job_id = f"{page}{index:04d}"
                item["jobId"] = job_id
                item["jobHref"] = f"https://jobs.51job.com/shanghai/{job_id}.html"
            return payload

        result = run_search_plan(
            _plan(target_pages=3, start_page=2),
            evaluate=evaluate,
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(fetched, [2, 3])
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertEqual(len(result["page_evidence"]), 2)

    def test_resume_beyond_target_does_not_fetch(self):
        result = run_search_plan(
            _plan(target_pages=2, start_page=4),
            evaluate=lambda _expression: (_ for _ in ()).throw(
                AssertionError("超出目标页后不得再发请求")
            ),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertEqual(result["page_evidence"], [])

    def test_true_zero_is_empty_not_platform_cap(self):
        result = run_search_plan(
            _plan(target_pages=2),
            evaluate=_evaluate_by_page({1: _load("true_zero.json")}),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["signal"], "ok")
        self.assertEqual(result["stop_reason"], "empty_page")
        self.assertFalse(result["platform_cap"])

    def test_page_51_empty_is_platform_cap(self):
        result = run_search_plan(
            _plan(target_pages=51, start_page=51),
            evaluate=_evaluate_by_page({51: _load("list_page_51_empty.json")}),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["stop_reason"], "platform_limit")
        self.assertTrue(result["platform_cap"])

    def test_total_count_cap_keeps_paging_until_target(self):
        """totalCount 封顶 1000 只代表平台可检索总量上限，前 50 页仍可取。"""
        def page_with_unique_ids(page_no: int):
            page = json.loads(json.dumps(_load("list_page_1.json")))
            page["resultbody"]["job"]["totalCount"] = 1000
            for index, item in enumerate(page["resultbody"]["job"]["items"]):
                job_id = f"{page_no}{index:04d}"
                item["jobId"] = job_id
                item["jobHref"] = f"https://jobs.51job.com/shanghai/{job_id}.html"
            return page

        pages = {page_no: page_with_unique_ids(page_no) for page_no in (1, 2, 3)}
        result = run_search_plan(
            _plan(target_pages=3),
            evaluate=_evaluate_by_page(pages),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertFalse(result["platform_cap"])
        self.assertEqual(len(result["page_evidence"]), 3)
        self.assertEqual(len(result["jobs"]), 60)

    def test_page_50_stops_as_platform_limit(self):
        def page_with_unique_ids(page_no: int):
            page = json.loads(json.dumps(_load("list_page_1.json")))
            for index, item in enumerate(page["resultbody"]["job"]["items"]):
                job_id = f"{page_no}{index:04d}"
                item["jobId"] = job_id
                item["jobHref"] = f"https://jobs.51job.com/shanghai/{job_id}.html"
            return page

        pages = {page_no: page_with_unique_ids(page_no) for page_no in range(1, 51)}
        result = run_search_plan(
            _plan(target_pages=60),
            evaluate=_evaluate_by_page(pages),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["stop_reason"], "platform_limit")
        self.assertTrue(result["platform_cap"])
        self.assertEqual(len(result["page_evidence"]), 50)
        self.assertEqual(len(result["jobs"]), 1000)

    def test_all_duplicate_page_stops_without_loop(self):
        page = _load("all_duplicate_page.json")
        existing = [{"platform_job_id": str(item["jobId"])} for item in page["resultbody"]["job"]["items"]]
        result = run_search_plan(
            _plan(target_pages=5, existing_jobs=existing),
            evaluate=_evaluate_by_page({1: page}),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["stop_reason"], "all_seen_page")
        self.assertTrue(result["source_exhausted"])

    def test_verification_signal_stops_whole_track(self):
        result = run_search_plan(
            _plan(),
            evaluate=lambda _expr: _load("verification_waf.json"),
            sleeper=lambda *_a, **_k: None,
        )
        self.assertEqual(result["signal"], "verification")
        self.assertEqual(result["page_evidence"], [])

    def test_cancel_between_pages(self):
        result = run_search_plan(
            _plan(target_pages=5),
            evaluate=_evaluate_by_page({1: _load("list_page_1.json")}),
            sleeper=lambda *_a, **_k: None,
            cancel_check=lambda: True,
        )
        self.assertEqual(result["stop_reason"], "cancelled")
        self.assertEqual(result["jobs"], [])


if __name__ == "__main__":
    unittest.main()
