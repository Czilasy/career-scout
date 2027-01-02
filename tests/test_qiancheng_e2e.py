# -*- coding: utf-8 -*-
"""052 前程无忧短链路端到端：用户从平台入口走到结果页。

只调公开 HTTP 接口（/api/platforms、/api/options、/api/filter-labels、
/api/search-scope/preview、/api/execute-search、/api/search-progress、
/api/latest-pipeline-result），不直接写库、不直接调用流水线内部函数。
唯一替身是浏览器边界：调试浏览器启停、51job 页内同源请求由替身与 fixture 承担，
列表解析仍走真实 ``filter_page_items``；任务线程、入库与结果接口全部真实执行。
"""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from webui.app import create_app
from webui.qiancheng.list_parser import filter_page_items

_FIXTURE = Path(__file__).with_name("fixtures") / "qiancheng" / "list_page_1.json"
_TERMINAL = {
    "done", "completed", "completed_with_pending", "partial",
    "failed", "cancelled", "interrupted",
}
_TIMEOUT_SECONDS = 60.0

def _fake_list_runner(plan: dict, *, on_page_completed=None, cancel_check=None,
                      sleeper=None, page_interval=None, **_) -> dict:
    """浏览器边界替身：回放一页 51job 列表响应，解析与过滤走真实代码。

    关键字参数与真实 ``scripts.qiancheng.search.run_search_plan`` 一致：
    source 会把页回调、取消探针和页间隔按关键字传进来。
    """
    payload = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    items = payload["resultbody"]["job"]["items"]
    jobs, counts = filter_page_items(items)
    event = {
        "kind": "page_completed",
        "combo_key": str(plan.get("combo_key") or ""),
        "keyword": str(plan.get("keyword") or ""),
        "city": str(plan.get("city") or ""),
        "page": 1,
        "target_pages": int(plan.get("target_pages") or 1),
        "jobs_delta": len(jobs),
        "jobs_count": len(jobs),
        "has_more": False,
        "resume_page": 2,
        "last_completed_page": 1,
        "jobs_snapshot": list(jobs),
        "scope_complete": True,
        "source_exhausted": True,
        "stop_reason": "page_limit",
        "total_count": int(payload["resultbody"]["job"]["totalCount"]),
    }
    callback = on_page_completed or plan.get("on_page_completed")
    if callback is not None:
        callback(event)
    return {"signal": "ok", "jobs": jobs, "quality_counts": counts}

class QianchengUserShortPathE2ETests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state_dir = self.root / "state"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.account_id = "acc-e2e"
        self.profile_dir = self.root / "profile-e2e"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        (self.state_dir / "browser_accounts.json").write_text(json.dumps({
            self.account_id: {
                "id": self.account_id,
                "name": "端到端账号",
                "profile_dir": str(self.profile_dir),
                "builtin": True,
                "pool": {"selected": True, "order": 0, "r1_quota": 2, "r2_quota": 2},
                "rate_limited": False,
            },
        }, ensure_ascii=False), encoding="utf-8")
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(self.root / "results"),
            "DB_PATH": str(self.state_dir / "webui.db"),
            "PYTHON_EXECUTABLE": __import__("sys").executable,
        })
        self.client = self.app.test_client()
        token = self.client.get("/api/session").get_json()["token"]
        self.client.environ_base["HTTP_X_BOSS_TOKEN"] = token

    def tearDown(self):
        import gc
        gc.collect()
        try:
            self.temp.cleanup()
        except (PermissionError, OSError):
            pass

    def test_user_reaches_qiancheng_jobs_through_public_http(self):
        # 1. 用户在平台入口看到前程无忧
        platforms = self.client.get("/api/platforms").get_json()["platforms"]
        self.assertEqual([item["key"] for item in platforms],
                         ["boss", "zhilian", "zhitong", "qiancheng", "liepin"])

        # 2. 城市与筛选选项按当前平台返回
        options = self.client.get("/api/options?platform=qiancheng")
        self.assertEqual(options.status_code, 200)
        self.assertTrue(any(city["label"] == "上海"
                            for city in options.get_json()["cities"]))
        labels = self.client.get("/api/filter-labels?platform=qiancheng").get_json()
        self.assertIn("company_type", [field["key"] for field in labels["fields"]])

        # 3. 用户选关键词 + 上海后预览范围
        preview = self.client.post("/api/search-scope/preview", json={
            "platform": "qiancheng",
            "keywords": ["Python"],
            "scope_kind": "cities",
            "cities": ["上海"],
            "pages_per_combination": 1,
        })
        self.assertEqual(preview.status_code, 200, preview.get_data(as_text=True))
        scope = preview.get_json()["scope"]
        self.assertEqual(scope["platform"], "qiancheng")

        # 4. 用户点开始抓取：真实工作线程与真实 source 工厂执行，
        #    只把浏览器页内请求（预检/列表）替换成 fixture 回放。
        with mock.patch(
                    "scripts.qiancheng.search.preflight",
                    side_effect=lambda *args, **kwargs: "ok",
                ), mock.patch(
                    "scripts.qiancheng.search.run_search_plan",
                    side_effect=_fake_list_runner,
                ), mock.patch(
                    "webui.pipeline_exec.ensure_chrome_ready",
                    return_value=(True, ""),
                ), mock.patch(
                    "webui.pipeline_exec.close_debug_chrome",
                    return_value=True,
                ) as close_chrome:
            started = self.client.post("/api/execute-search", json={
                "platform": "qiancheng",
                "profile_id": "career-profile-e2e",
                "script_params": {
                    "keyword": "Python",
                    "city": ["上海"],
                    "pages": 1,
                },
                "scope_digest": scope["scope_digest"],
            })
            self.assertEqual(started.status_code, 200, started.get_data(as_text=True))
            task_id = started.get_json()["task_id"]

            # 5. 前端视角只靠公开进度接口推进
            import threading
            deadline = time.monotonic() + _TIMEOUT_SECONDS
            snapshot = {}
            while time.monotonic() < deadline:
                polling = self.client.get(f"/api/search-progress/{task_id}")
                self.assertEqual(polling.status_code, 200,
                                 polling.get_data(as_text=True))
                snapshot = polling.get_json()
                if snapshot.get("status") in _TERMINAL:
                    break
                threading.Event().wait(0.01)
            self.assertIn(snapshot.get("status"), _TERMINAL, snapshot)
            self.assertEqual(snapshot["status"], "completed", snapshot)
            self.assertEqual(snapshot.get("platform"), "qiancheng")
            result = snapshot.get("result") or {}
            self.assertTrue(result.get("ok"), result)
            self.assertEqual(result.get("total_scraped"), 20)

            # 6. 用户刷新页面：任务快照仍能回放出前程无忧岗位与原文链接
            restored = self.client.get(f"/api/task-state/{task_id}")
            self.assertEqual(restored.status_code, 200,
                             restored.get_data(as_text=True))
            restored_result = (restored.get_json().get("result") or {})
            jobs = restored_result.get("jobs") or []
            self.assertEqual(len(jobs), 20)
            first = next(job for job in jobs
                         if str(job.get("platform_job_id")) == "153287000")
            self.assertEqual(first["platform"], "qiancheng")
            self.assertTrue(first["canonical_url"].startswith(
                "https://jobs.51job.com/shanghai/153287000.html"))
            self.assertIn("Python", first["jd"])

            # 7. 历史接口正常，没有把前程无忧写成别的平台
            history = self.client.get("/api/result-history?platform=qiancheng")
            self.assertEqual(history.status_code, 200)
            self.assertEqual(history.get_json()["items"], [])

            # 浏览器清理只走替身，不碰真实 9225 窗口
            self.assertTrue(close_chrome.called)

if __name__ == "__main__":
    unittest.main()
