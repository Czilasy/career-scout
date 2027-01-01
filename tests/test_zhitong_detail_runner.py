# -*- coding: utf-8 -*-
"""智通详情后台标签 runner 测试（051 T018）。"""

from __future__ import annotations

import unittest

from scripts.zhitong import detail as runner


class _FakeSession:
    def __init__(self, payload, log):
        self.payload = payload
        self.log = log
        self.closed = False
        self.calls = 0

    def navigate(self, url):
        self.log.append(("navigate", url))

    def evaluate(self, expression):
        self.log.append(("evaluate", expression[:20]))
        self.calls += 1
        return True if self.calls == 1 else self.payload

    def close(self):
        self.closed = True
        self.log.append(("close",))


def _detail_payload(**overrides):
    payload = {
        "state": "正常招聘",
        "positionKey": "k1",
        "url": "https://www.job5156.com/dongguan/job_k1",
        "jd": "岗位职责",
        "title": "软件测试",
        "activeLabel": "当前在线",
        "keywordTags": ["测试"],
        "welfareList": ["五险"],
    }
    payload.update(overrides)
    return payload


class ZhitongDetailRunnerTest(unittest.TestCase):
    def test_reads_and_closes_background_tab(self) -> None:
        log: list = []
        sessions: list[_FakeSession] = []

        def factory(port):
            session = _FakeSession(_detail_payload(), log)
            sessions.append(session)
            return session

        signal, detail = runner.fetch_detail_via_cdp(
            {"canonical_url": "https://www.job5156.com/dongguan/job_k1"},
            cdp_port=9224, session_factory=factory, sleeper=lambda *_: None,
        )
        self.assertEqual(signal, "ok")
        self.assertEqual(detail["platform_job_id"], "k1")
        self.assertEqual(detail["jd"], "岗位职责")
        self.assertIn(("navigate", "https://www.job5156.com/dongguan/job_k1"), log)
        self.assertTrue(sessions[0].closed)

    def test_closes_tab_on_exception(self) -> None:
        log: list = []
        sessions: list[_FakeSession] = []

        def factory(port):
            session = _FakeSession(_detail_payload(), log)
            original = session.navigate

            def boom(url):
                original(url)
                raise RuntimeError("nav failed")

            session.navigate = boom
            sessions.append(session)
            return session

        signal, _detail = runner.fetch_detail_via_cdp(
            {"canonical_url": "https://www.job5156.com/dongguan/job_k1"},
            cdp_port=9224, session_factory=factory,
        )
        self.assertEqual(signal, "unreachable")
        self.assertTrue(sessions[0].closed)

    def test_page_signal_wins_over_detail(self) -> None:
        def factory(port):
            return _FakeSession(_detail_payload(verification=True), [])

        signal, _detail = runner.fetch_detail_via_cdp(
            {"canonical_url": "https://www.job5156.com/dongguan/job_k1"},
            cdp_port=9224, session_factory=factory, sleeper=lambda *_: None,
        )
        self.assertEqual(signal, "verification")

    def test_ready_timeout(self) -> None:
        class _NeverReady(_FakeSession):
            def evaluate(self, expression):
                return False

        signal, _detail = runner.fetch_detail_via_cdp(
            {"canonical_url": "https://www.job5156.com/dongguan/job_k1"},
            cdp_port=9224, session_factory=lambda port: _NeverReady({}, []),
            sleeper=lambda *_: None, timeout=0.01,
        )
        self.assertEqual(signal, "timeout")

    def test_missing_url_rejected(self) -> None:
        signal, detail = runner.fetch_detail_via_cdp({}, cdp_port=9224)
        self.assertEqual(signal, "invalid_output")
        self.assertEqual(detail["_failure_reason"], "missing_canonical_url")

    def test_batch_gap_and_cancel(self) -> None:
        gaps: list[float] = []
        jobs = [
            {"canonical_url": "https://www.job5156.com/dg/job_k1"},
            {"canonical_url": "https://www.job5156.com/dg/job_k2"},
        ]
        results = runner.fetch_details_batch_via_cdp(
            jobs, cdp_port=9224, gap_min=1.0, gap_max=2.0,
            session_factory=lambda port: _FakeSession(_detail_payload(), []),
            sleeper=lambda seconds, _cancel=None: gaps.append(seconds),
        )
        self.assertEqual([signal for signal, _ in results], ["ok", "ok"])
        self.assertEqual(len(gaps), 1)
        self.assertGreaterEqual(gaps[0], 1.0)
        self.assertLessEqual(gaps[0], 2.0)

        class _Cancel:
            def is_set(self):
                return True

        cancelled = runner.fetch_details_batch_via_cdp(
            jobs, cdp_port=9224, cancel_event=_Cancel(),
            session_factory=lambda port: _FakeSession(_detail_payload(), []),
            sleeper=lambda *_: None,
        )
        self.assertEqual([signal for signal, _ in cancelled], ["skipped", "skipped"])

    def test_batch_reset_every_accepted(self) -> None:
        results = runner.fetch_details_batch_via_cdp(
            [{"canonical_url": "https://www.job5156.com/dg/job_k1"}],
            cdp_port=9224, reset_every=5,
            session_factory=lambda port: _FakeSession(_detail_payload(), []),
            sleeper=lambda *_: None,
        )
        self.assertEqual(results[0][0], "ok")


if __name__ == "__main__":
    unittest.main()
