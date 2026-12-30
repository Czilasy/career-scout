"""051 T032：智通周边血管（历史 / 导出 / 反馈 / 配置包 / 续筛上下文）。"""

from __future__ import annotations

import csv
import io
import pathlib
import tempfile
import unittest

from flask import Flask
from types import SimpleNamespace

from webui.job_feedback_api import register_job_feedback_routes
from webui.result_export import build_export_csv
from webui.result_history import ResultHistoryService
from webui.result_history_api import register_result_history_routes
from webui.scrape_only import merge_round_script_params
from webui.search_packages import SearchPackageService
from webui.store import TaskStore

ZHITONG_URL = "https://www.job5156.com/dongguan/job_abc"


def _save_round(store, platform: str, keyword: str = "Python") -> str:
    job_key = f"{platform}-{keyword}"
    return store.save_pipeline_result(
        {
            "ok": True,
            "jobs": [{
                "platform": platform,
                "platform_job_id": job_key,
                "job_id": job_key,
                "title": "后端工程师",
                "company": "测试公司",
                "salary": "20-30K",
                "location": "东莞",
                "verdict": "match",
                "canonical_url": ZHITONG_URL if platform == "zhitong"
                else f"https://example.com/{job_key}",
            }],
            "dropped": [],
            "total_scraped": 1,
            "total_kept": 1,
            "total_matched": 1,
            "total_dropped": 0,
            "profile_summary": "3年Python后端经验",
        },
        {"platform": platform, "keyword": keyword, "city": ["东莞"]},
        status="done",
    )


def _snapshot(*, with_zhitong: bool) -> dict:
    snapshot = {
        "snapshotVersion": 2,
        "mappingVersion": "b096-v2-2026-09-27",
        "unifiedValues": {
            "salary": [], "experience": [], "degree": [],
            "industry": [], "scale": [], "recruiter_activity": [],
        },
        "platformValues": {
            "boss": {"salary": ["406"], "stage": ["804"]},
            "zhilian": {"salary": ["407"], "company_nature": []},
        },
        "overrides": {"boss": {}, "zhilian": {}},
        "exclusiveValues": {
            "boss": {"stage": ["804"]},
            "zhilian": {"company_nature": []},
        },
    }
    if with_zhitong:
        snapshot["platformValues"]["zhitong"] = {
            "salary": ["s_10000_20000"],
            "company_property": ["1"],
            "welfare_tags": ["双休"],
            "job_category": ["1001"],
            "update_in": ["7"],
            "urgent_only": ["1"],
            "sort_by": ["8"],
        }
        snapshot["overrides"]["zhitong"] = {}
        snapshot["exclusiveValues"]["zhitong"] = {
            "company_property": ["1"], "welfare_tags": ["双休"],
            "job_category": ["1001"], "update_in": ["7"],
            "urgent_only": ["1"], "sort_by": ["8"],
        }
    return snapshot


def _package_payload(conditions: dict) -> dict:
    return {
        "name": "",
        "payloadVersion": 2,
        "keywords": {"candidates": [], "selected": [], "custom": ""},
        "city": {"text": "东莞", "custom": ""},
        "profile": {"summary": "", "facts": {}},
        "conditions": conditions,
    }


class ZhitongPeripheralBackendTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="cs-zhitong-peripheral-", ignore_cleanup_errors=True,
        )
        self.store = TaskStore(pathlib.Path(self.temp.name) / "webui.db")
        self.profile = self.store.create_profile("智通画像")
        self.app = Flask(__name__)
        register_result_history_routes(self.app, self.store)
        register_job_feedback_routes(self.app, SimpleNamespace(store=self.store))
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def test_history_returns_zhitong_rounds_without_falling_into_zhilian(self):
        _save_round(self.store, "boss", "Python")
        _save_round(self.store, "zhilian", "Java")
        _save_round(self.store, "zhitong", "Go")

        all_items = self.client.get("/api/result-history").get_json()["items"]
        self.assertEqual({item["platform"] for item in all_items},
                         {"boss", "zhilian", "zhitong"})
        zhitong_items = self.client.get("/api/result-history?platform=zhitong").get_json()["items"]
        self.assertEqual(len(zhitong_items), 1)
        self.assertEqual(zhitong_items[0]["platform"], "zhitong")
        self.assertEqual(zhitong_items[0]["keyword_summary"], "Go / 东莞")
        self.assertEqual(ResultHistoryService(self.store).list_history("zhitong")[0]["platform"],
                         "zhitong")

    def test_csv_export_contains_zhitong_job_row(self):
        payload = {
            "status": "completed",
            "result": {"jobs": [{
                "title": "智通后端", "company": "测试公司", "salary": "20-30K",
                "location": "东莞", "verdict": "match", "verdict_reason": "匹配",
                "canonical_url": ZHITONG_URL,
            }], "dropped": []},
        }
        rows = list(csv.reader(io.StringIO(
            build_export_csv([payload], all_scraped_only=False, safe_cell=str),
        )))
        row = next(item for item in rows if item and item[0] == "智通后端")
        self.assertEqual(row[-1], ZHITONG_URL)

    def test_feedback_accepts_zhitong_identity_and_rejects_unknown_platform(self):
        created = self.store.upsert_job(
            platform="zhitong",
            platform_job_id="job_abc",
            canonical_url=ZHITONG_URL,
            title="智通后端",
            company="测试公司",
            salary="20-30K",
            location="东莞",
        )
        self.assertTrue(created["ok"], created)
        response = self.client.post("/api/profile-jobs/actions", json={
            "request_id": "req-zhitong-1",
            "profile_id": self.profile["id"],
            "job": {
                "platform": "zhitong",
                "platform_job_id": "job_abc",
                "canonical_url": ZHITONG_URL,
            },
            "action": "mark_read",
            "applied_at": None,
            "target_status": None,
        })
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["state"]["status"], "read")

        rejected = self.client.get("/api/profile-jobs/state", query_string={
            "profile_id": self.profile["id"],
            "platform": "future_platform",
            "platform_job_id": "job_abc",
            "canonical_url": ZHITONG_URL,
        })
        self.assertNotEqual(rejected.status_code, 200)
        self.assertEqual(rejected.get_json()["error_code"], "platform_url_mismatch")

    def test_search_package_keeps_old_two_platform_shape_and_restores_zhitong(self):
        service = SearchPackageService(self.store)
        old = service.create_package(_package_payload(_snapshot(with_zhitong=False)))
        self.assertNotIn("zhitong", old["conditions"]["platformValues"])
        self.assertNotIn("zhitong", old["conditions"]["exclusiveValues"])

        new = service.create_package(_package_payload(_snapshot(with_zhitong=True)))
        loaded = service.get_package(new["id"])
        self.assertEqual(loaded["conditions"]["platformValues"]["zhitong"]["salary"],
                         ["s_10000_20000"])
        self.assertEqual(
            loaded["conditions"]["exclusiveValues"]["zhitong"],
            {
                "company_property": ["1"], "welfare_tags": ["双休"],
                "job_category": ["1001"], "update_in": ["7"],
                "urgent_only": ["1"], "sort_by": ["8"],
            },
        )

    def test_continue_context_keeps_zhitong_platform(self):
        merged = merge_round_script_params(
            {"keyword": "Python", "platform": "zhitong"},
            {"salary": ["s_10000_20000"]},
            "zhitong",
        )
        self.assertEqual(merged["platform"], "zhitong")
        self.assertEqual(merged["keyword"], "Python")
        self.assertEqual(merged["screening"], {"salary": ["s_10000_20000"]})


if __name__ == "__main__":
    unittest.main()
