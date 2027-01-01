"""047 route facade public entrypoint check（行数与模板长相锁已收口到统一卫生门禁）。"""

from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SplitCompatibilityTests(unittest.TestCase):
    def test_search_route_facade_keeps_registration_entrypoint(self):
        from webui.exec_search_api import register_exec_search_routes

        self.assertTrue(callable(register_exec_search_routes))

if __name__ == "__main__":
    unittest.main()
