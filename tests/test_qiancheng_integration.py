# -*- coding: utf-8 -*-
"""052 T029：前程无忧通过公开 HTTP 接口的应用装配测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from webui.app import create_app


class QianchengIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(root / "state" / "webui.db"),
            "PYTHON_EXECUTABLE": __import__("sys").executable,
        })
        self.client = self.app.test_client()
        token = self.client.get("/api/session").get_json()["token"]
        self.client.environ_base["HTTP_X_BOSS_TOKEN"] = token

    def tearDown(self):
        self.temp.cleanup()

    def test_platforms_endpoint_lists_qiancheng(self):
        payload = self.client.get("/api/platforms").get_json()
        keys = [item["key"] for item in payload["platforms"]]
        self.assertEqual(keys, ["boss", "zhilian", "zhitong", "qiancheng", "liepin"])
        entry = next(item for item in payload["platforms"] if item["key"] == "qiancheng")
        self.assertEqual(entry["display_name"], "前程无忧")
        self.assertTrue(entry["enabled_for_new_tasks"])

    def test_city_catalog_endpoint(self):
        response = self.client.get("/api/options?platform=qiancheng")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["platform"], "qiancheng")
        self.assertTrue(payload["cities"])
        self.assertTrue(any(city["label"] == "上海" for city in payload["cities"]))
        self.assertFalse(any(city["label"] == "全国" for city in payload["cities"]))

    def test_filter_labels_endpoint(self):
        response = self.client.get("/api/filter-labels?platform=qiancheng")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["platform"], "qiancheng")
        keys = [field["key"] for field in payload["fields"]]
        self.assertIn("company_type", keys)
        self.assertNotIn("issue_date", keys)
        self.assertNotIn("function", keys)
        company_type = next(field for field in payload["fields"] if field["key"] == "company_type")
        self.assertEqual(len(company_type["options"]), 11)

    def test_result_history_accepts_qiancheng(self):
        response = self.client.get("/api/result-history?platform=qiancheng")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["items"], [])

    def test_unknown_platform_is_rejected_by_public_api(self):
        response = self.client.get("/api/filter-labels?platform=unknown")
        self.assertGreaterEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
