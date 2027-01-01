# -*- coding: utf-8 -*-
"""智通分页列表 runner 测试（051 T017）。"""

from __future__ import annotations

import unittest
from unittest import mock

from scripts.zhitong import search as runner
from webui.source_breaker import PageEventPersistenceError


def _plan(**overrides):
    plan = {
        "keyword": "软件测试",
        "city": {"name": "东莞", "platform_code": "14010000", "mapping_version": 1},
        "route_city_code": "14010000",
        "area_id": "",
        "target_pages": 3,
        "start_page": 1,
        "page_size": 20,
        "remote_params": {"degreeList": "5", "recruiter_activity": "x"},
    }
    plan.update(overrides)
    return plan


def _row(key: str, name: str = "软件测试工程师") -> dict:
    return {
        "positionKey": key,
        "posName": name,
        "comName": "示例公司",
        "urlCityEn": "dongguan",
        "salaryStr": "8-13K",
        "complexLabelList": [],
        "enhancedExposure": 0,
        "bProductionFlagEvery": 0,
    }


def _payload(rows, *, pn=1, page_count=3, code=0):
    return {
        "code": code,
        "msg": "",
        "url": f"https://www.job5156.com/s/result?pn={pn}",
        "posData": {
            "posItems": rows,
            "pageCount": page_count,
            "pageSize": 20,
            "pn": pn,
        },
    }


class ZhitongResultUrlTest(unittest.TestCase):
    def test_basic_and_filter_params(self) -> None:
        url = runner.build_result_url(_plan(), {"degreeList": "5"}, 2)
        self.assertTrue(url.startswith("/s/result?"))
        for expected in (
            "keyword=%E8%BD%AF%E4%BB%B6%E6%B5%8B%E8%AF%95",
            "searchKeywordFrom=1", "dataVersion=", "pn=2", "pageSize=20",
            "city=14010000", "locationList=14010000", "degreeList=5",
        ):
            self.assertIn(expected, url)
        self.assertNotIn("recruiter_activity", url)

    def test_area_id_takes_priority_over_city(self) -> None:
        url = runner.build_result_url(_plan(area_id="14010100"), {}, 1)
        self.assertIn("areaIdList=14010100", url)
        self.assertIn("locationList=14010100", url)
        self.assertNotIn("locationList=14010000", url)

    def test_nationwide_sends_empty_city(self) -> None:
        plan = _plan(city={"name": "全国", "platform_code": "national", "mapping_version": 1})
        url = runner.build_result_url(plan, {}, 1)
        self.assertIn("city=&", url)

    def test_fetch_expression_is_get_with_credentials(self) -> None:
        expression = runner.build_fetch_expression("/s/result?pn=1")
        self.assertIn('method: "GET"', expression)
        self.assertIn('credentials: "include"', expression)
        self.assertIn('"isAsync": "true"', expression)
        self.assertNotIn("/s/search", expression)


class ZhitongRunnerPagingTest(unittest.TestCase):
    def test_request_sequence_and_page_event(self) -> None:
        pages = [_payload([_row("k1")], pn=1), _payload([_row("k2")], pn=2)]
        calls: list[str] = []
        events: list[dict] = []

        def evaluate(expression):
            calls.append(expression)
            return pages[len(calls) - 1]

        result = runner.run_search_plan(
            _plan(target_pages=2), evaluate=evaluate, sleeper=lambda *_: None,
            on_page_completed=events.append,
        )
        self.assertEqual(result["signal"], "ok")
        self.assertEqual([job["platform_job_id"] for job in result["jobs"]], ["k1", "k2"])
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertTrue(result["scope_complete"])
        self.assertIn("pn=1", calls[0])
        self.assertIn("pn=2", calls[1])
        self.assertEqual(events[0]["page"], 1)
        self.assertEqual(events[0]["resume_page"], 2)
        self.assertEqual(events[0]["target_pages"], 2)
        self.assertEqual(events[0]["jobs_count"], 1)
        self.assertEqual(events[0]["jobs_snapshot"][0]["platform_job_id"], "k1")

    def test_resume_start_page_uses_absolute_target_page(self) -> None:
        calls: list[str] = []

        def evaluate(expression):
            calls.append(expression)
            return _payload([_row(f"k{len(calls) + 5}")], pn=len(calls) + 5, page_count=50)

        result = runner.run_search_plan(
            _plan(start_page=6, target_pages=10),
            evaluate=evaluate, sleeper=lambda *_: None,
        )
        self.assertEqual(len(calls), 5)
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertTrue(result["scope_complete"])

    def test_start_page_beyond_target_does_not_fetch(self) -> None:
        calls: list[str] = []
        result = runner.run_search_plan(
            _plan(start_page=11, target_pages=10),
            evaluate=lambda expression: calls.append(expression) or _payload([_row("k1")]),
            sleeper=lambda *_: None,
        )
        self.assertEqual(calls, [])
        self.assertEqual(result["stop_reason"], "target_pages_reached")
        self.assertTrue(result["scope_complete"])

    def test_page_count_exhausted(self) -> None:
        result = runner.run_search_plan(
            _plan(target_pages=5),
            evaluate=lambda expr: _payload([_row("k1")], pn=1, page_count=1),
            sleeper=lambda *_: None,
        )
        self.assertEqual(result["stop_reason"], "page_count_reached")
        self.assertTrue(result["source_exhausted"])

    def test_empty_page_stops(self) -> None:
        result = runner.run_search_plan(
            _plan(), evaluate=lambda expr: _payload([], pn=1), sleeper=lambda *_: None,
        )
        self.assertEqual(result["stop_reason"], "empty_page")
        self.assertTrue(result["source_exhausted"])

    def test_all_seen_page_stops(self) -> None:
        result = runner.run_search_plan(
            _plan(existing_jobs=[{"platform_job_id": "k1"}], target_pages=5),
            evaluate=lambda expr: _payload([_row("k1")], page_count=9),
            sleeper=lambda *_: None,
        )
        self.assertEqual(result["stop_reason"], "all_seen_page")

    def test_filtered_to_zero_first_page_continues(self) -> None:
        promo = dict(_row("p1"), enhancedExposure=7, bProductionFlagEvery=7)
        pages = [_payload([promo], pn=1), _payload([_row("k2")], pn=2)]
        calls = {"n": 0}

        def evaluate(expression):
            page = pages[calls["n"]]
            calls["n"] += 1
            return page

        result = runner.run_search_plan(
            _plan(target_pages=2), evaluate=evaluate, sleeper=lambda *_: None,
        )
        self.assertEqual(calls["n"], 2)
        self.assertEqual([job["platform_job_id"] for job in result["jobs"]], ["k2"])
        self.assertEqual(result["quality_counts"]["promotion_filtered"], 1)

    def test_sleeper_cancel_stops_paging(self) -> None:
        calls = {"n": 0}
        cancelled = {"flag": False}

        def evaluate(expression):
            calls["n"] += 1
            return _payload([_row(f"k{calls['n']}")], page_count=9)

        def sleeper(seconds):
            cancelled["flag"] = True

        result = runner.run_search_plan(
            _plan(target_pages=9), evaluate=evaluate, sleeper=sleeper,
            cancel_check=lambda: cancelled["flag"],
        )
        self.assertEqual(calls["n"], 1)
        self.assertEqual(result["stop_reason"], "cancelled")

    def test_page_callback_error_propagates(self) -> None:
        def explode(event):
            raise PageEventPersistenceError("disk full")

        with self.assertRaises(PageEventPersistenceError):
            runner.run_search_plan(
                _plan(target_pages=1),
                evaluate=lambda expr: _payload([_row("k1")]),
                sleeper=lambda *_: None,
                on_page_completed=explode,
            )


class ZhitongRunnerPageReadinessTest(unittest.TestCase):
    def test_blank_page_is_navigated_before_first_fetch(self) -> None:
        """新建标签停在 about:blank 时，相对 /s/result 会解析失败，必须先导航。"""

        class FakeSession:
            def __init__(self) -> None:
                self.preflight_calls = 0
                self.navigated: list[str] = []
                self.fetch_calls = 0
                self.closed = False

            def evaluate(self, expression):
                if "fetch(" in expression:
                    self.fetch_calls += 1
                    return _payload([_row("k1")], pn=1)
                self.preflight_calls += 1
                if self.preflight_calls == 1:
                    return {"url": "about:blank", "text": ""}
                return {
                    "url": "https://www.job5156.com/",
                    "text": "智通直聘 首页 搜索 热门职位 切换城市 登录/注册 企业登录",
                }

            def navigate(self, url):
                self.navigated.append(url)

            def close(self):
                self.closed = True

        session = FakeSession()
        with mock.patch(
            "scripts.zhitong.cdp.open_page_session", return_value=session,
        ), mock.patch("time.sleep") as sleep_mock:
            result = runner.run_search_plan(_plan(target_pages=1))

        self.assertEqual([c.args[0] for c in sleep_mock.call_args_list], [0.5])
        self.assertEqual(session.navigated, ["https://www.job5156.com/"])
        self.assertEqual(session.fetch_calls, 1)
        self.assertEqual(result["signal"], "ok")
        self.assertEqual(
            [job["platform_job_id"] for job in result["jobs"]], ["k1"],
        )
        self.assertTrue(session.closed)


class ZhitongRunnerSignalTest(unittest.TestCase):
    def test_signal_classification(self) -> None:
        self.assertEqual(runner.classify_page_payload(_payload([], code=0)), "ok")
        self.assertEqual(
            runner.classify_page_payload({"code": 600, "posData": {}}), "rate_limited",
        )
        self.assertEqual(
            runner.classify_page_payload({
                "url": "https://www.job5156.com/limit/access/third", "posData": {},
            }),
            "rate_limited",
        )
        self.assertEqual(
            runner.classify_page_payload({"text": "请完成验证 geetest", "posData": {}}),
            "verification",
        )
        self.assertEqual(
            runner.classify_page_payload({"text": "访问被拒绝", "posData": {}}), "blocked",
        )
        self.assertEqual(
            runner.classify_page_payload({"text": "请登录后查看", "posData": {}}),
            "not_logged_in",
        )
        self.assertEqual(
            runner.classify_page_payload({"loginFlag": "false", "posData": {}}),
            "not_logged_in",
        )
        # 真机未登录首页：头部「登录/注册 企业登录」+ 表单「求职者登录/注册」，
        # 不含「请登录/立即登录」等词，且没有 posData，不能被当成 invalid_output 放行。
        guest_home = (
            "全国\n切换\n首页\n职位\n企业\n登录/注册 企业登录\n\n"
            "求职者登录/注册\n搜索\n热搜关键字：机械工程师"
        )
        self.assertEqual(
            runner.classify_page_payload({"url": "https://www.job5156.com/",
                                          "text": guest_home}),
            "not_logged_in",
        )
        self.assertEqual(
            runner.preflight(9224, evaluate=lambda expr: {
                "url": "https://www.job5156.com/", "text": guest_home,
            }),
            "not_logged_in",
        )
        self.assertEqual(runner.classify_page_payload({"code": 0}), "invalid_output")
        self.assertEqual(runner.classify_page_payload(None), "invalid_output")

    def test_block_beats_rate_limit(self) -> None:
        payload = {
            "url": "https://www.job5156.com/limit/access/third",
            "text": "已被封禁",
            "posData": {},
        }
        self.assertEqual(runner.classify_page_payload(payload), "blocked")

    def test_preflight_signals(self) -> None:
        self.assertEqual(
            runner.preflight(9224, evaluate=lambda expr: {
                "url": "https://www.job5156.com/",
                "text": "首页 推荐职位 企业列表 搜索 全国 切换城市 热门行业",
                "posData": {},
            }),
            "ok",
        )
        self.assertEqual(
            runner.preflight(9224, evaluate=lambda expr: {"text": "首页", "posData": {}}),
            "invalid_output",
        )
        self.assertEqual(
            runner.preflight(9224, evaluate=lambda expr: {"text": "请登录"}), "not_logged_in",
        )

        def boom(expr):
            raise RuntimeError("cdp down")

        self.assertEqual(runner.preflight(9224, evaluate=boom), "cdp_unreachable")


if __name__ == "__main__":
    unittest.main()
