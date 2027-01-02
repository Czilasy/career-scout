# -*- coding: utf-8 -*-
"""054：猎聘详情后台标签读取 runner 测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from scripts.liepin import detail

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "liepin"


def payload_from_fixture(name: str) -> dict:
    data = json.loads((FIX / name).read_text(encoding="utf-8"))
    fields = data["fields"]
    return {
        "url": data["url"], "readyState": "complete",
        "title": fields["job_title"], "salary": fields["salary"],
        "properties": fields["properties"], "jdText": fields["jd_text"],
        "jsonLdDescription": "", "hasLoginWall": False,
        "hasVerification": False, "aboutBlank": False,
    }


class FakeSession:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.closed = 0

    def evaluate(self, _expression):
        if len(self.payloads) > 1:
            return self.payloads.pop(0)
        return self.payloads[0]

    def close(self):
        self.closed += 1


class LiepinDetailRunnerTests(unittest.TestCase):
    def test_fetch_detail_payload_ok_and_closes_tab(self):
        payload = payload_from_fixture("detail_enterprise.json")
        session = FakeSession([payload])
        with mock.patch("scripts.liepin.cdp.open_background_tab", return_value=session) as opened:
            signal, got = detail.fetch_detail_payload(9226, payload["url"], sleeper=lambda *_: None)
        self.assertEqual(signal, "ok")
        self.assertEqual(got["title"], payload["title"])
        self.assertEqual(session.closed, 1)
        opened.assert_called_once()

    def test_fetch_detail_payload_waits_out_transient_blank_tab(self):
        payload = payload_from_fixture("detail_enterprise.json")
        blank = json.loads((FIX / "about_blank.json").read_text(encoding="utf-8"))
        session = FakeSession([blank, {**blank, "url": payload["url"], "readyState": "interactive"}, payload])
        with mock.patch("scripts.liepin.cdp.open_background_tab", return_value=session):
            signal, got = detail.fetch_detail_payload(
                9226, payload["url"], sleeper=lambda *_: None, attempts=8,
            )
        self.assertEqual(signal, "ok")
        self.assertEqual(got["title"], payload["title"])
        self.assertEqual(session.closed, 1)

    def test_fetch_detail_payload_signals(self):
        base = payload_from_fixture("detail_enterprise.json")
        cases = [
            ({**base, "aboutBlank": True, "url": "about:blank"}, "about_blank"),
            ({**base, "url": "https://safe.liepin.com/captcha", "hasVerification": True}, "verification"),
            ({**base, "hasLoginWall": True}, "login_wall"),
            ({**base, "title": "", "salary": "", "properties": "", "jdText": "", "jsonLdDescription": "", "hasLoginWall": False}, "timeout"),
        ]
        for payload, expected in cases:
            with self.subTest(expected=expected):
                session = FakeSession([payload])
                with mock.patch("scripts.liepin.cdp.open_background_tab", return_value=session):
                    signal, _ = detail.fetch_detail_payload(9226, base["url"], sleeper=lambda *_: None)
                self.assertEqual(signal, expected)

    def test_runner_validates_url(self):
        runner = detail.build_detail_runner(sleeper=lambda *_: None)
        signal, payload = runner({"canonical_url": "https://evil.com/job/1.shtml"}, cdp_port=9226)
        self.assertEqual(signal, "invalid_output")
        self.assertEqual(payload, {})

    def test_runner_delegates_to_fetch(self):
        runner = detail.build_detail_runner(sleeper=lambda *_: None)
        with mock.patch("scripts.liepin.detail.fetch_detail_payload", return_value=("ok", {"url": "https://www.liepin.com/job/19123.shtml"})) as fetch:
            signal, payload = runner({"canonical_url": "https://www.liepin.com/job/19123.shtml"}, cdp_port=9226)
        self.assertEqual(signal, "ok")
        self.assertEqual(payload["url"], "https://www.liepin.com/job/19123.shtml")
        fetch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
