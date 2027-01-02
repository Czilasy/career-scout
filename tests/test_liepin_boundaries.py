# -*- coding: utf-8 -*-
"""054：猎聘树枝隔离、树干无私有码值与跨平台叶子隔离测试。"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BRANCH_DIRS = (ROOT / "webui" / "liepin", ROOT / "scripts" / "liepin")

FORBIDDEN_IMPORT_PREFIXES = (
    "webui.boss", "webui.zhilian", "webui.zhitong", "webui.qiancheng",
    "scripts.boss", "scripts.zhilian", "scripts.zhitong", "scripts.qiancheng",
)

TRUNK_FILES = (
    "webui/platforms.py",
    "webui/platforms_schema.py",
    "webui/execution_config.py",
    "webui/store_flow_core.py",
    "webui/cross_platform_dedupe.py",
    "webui/latest_round.py",
    "webui/app_support.py",
    "webui/search_packages.py",
    "webui/results_api.py",
    "webui/result_export.py",
    "webui/result_history_api.py",
    "webui/platforms_checks.py",
    "webui/exec_search_api.py",
    "webui/flow_submission_service.py",
    "webui/pipeline_jobs_api.py",
)

LEAF_TOKENS = (
    "liepin.com", "jobCardList", "passThroughForm", "passThroughData",
    "job-intro-content", "H0009", "5$10", "financeStages",
)


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
        elif isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
    return names


class LiepinBoundaryTests(unittest.TestCase):
    def test_branch_does_not_import_other_platforms(self):
        branch_files = [
            *[path for directory in BRANCH_DIRS for path in directory.glob("*.py")],
            ROOT / "webui" / "platforms_liepin.py",
        ]
        for path in branch_files:
            for name in _imports(path):
                self.assertFalse(
                    name.startswith(FORBIDDEN_IMPORT_PREFIXES),
                    f"{path} imports {name}",
                )

    def test_trunk_starts_and_migrates_when_liepin_branch_is_removed(self):
        code = r"""
import importlib.abc
import sys

class Blocker(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "webui.platforms_liepin" or fullname.startswith("webui.platforms_liepin."):
            raise ImportError("simulated branch removal", name=fullname)
        if fullname in ("webui.liepin", "webui.liepin.migration") or fullname.startswith("webui.liepin."):
            raise ImportError("simulated branch removal", name=fullname)
        return None

sys.meta_path.insert(0, Blocker())
import webui.app  # noqa: F401
import webui.store_migrations  # noqa: F401
import webui.platform_migrations as migrations
from webui.platforms_schema import PlatformNotRegisteredError
import webui.platforms as platforms

try:
    platforms.get_platform("liepin")
except PlatformNotRegisteredError:
    pass
else:
    raise AssertionError("missing liepin branch must not silently register")
assert migrations.run_platform_migration(43, None) is False
print("OK")
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(ROOT), capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK", result.stdout)

    def test_trunk_has_no_liepin_leaf_values(self):
        for relative in TRUNK_FILES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            for token in LEAF_TOKENS:
                self.assertNotIn(token, text, f"{relative} contains {token}")

    def test_snapshots_keep_leaves_isolated(self):
        liepin_options = (ROOT / "data" / "liepin_filter_options.json").read_text(encoding="utf-8")
        liepin_city = (ROOT / "data" / "liepin_city_codes.json").read_text(encoding="utf-8")
        for other in ("qiancheng", "zhitong", "51job", "job5156", "jobDescribe"):
            self.assertNotIn(other, liepin_options)
        for other in ("qiancheng", "zhitong", "51job", "job5156", "020000"):
            self.assertNotIn(other, liepin_city)
        for other_file in (
            "qiancheng_filter_options.json", "qiancheng_city_codes.json",
            "zhitong_filter_options.json", "zhitong_city_codes.json",
            "zhilian_city_codes.json",
        ):
            text = (ROOT / "data" / other_file).read_text(encoding="utf-8")
            self.assertNotIn("liepin", text, other_file)

    def test_liepin_city_codes_are_not_other_platform_codes(self):
        payload = json.loads(
            (ROOT / "data" / "liepin_city_codes.json").read_text(encoding="utf-8")
        )
        shanghai = next(city for city in payload["cities"] if city["name"] == "上海")
        self.assertEqual(shanghai["code"], "020")
        self.assertNotEqual(shanghai["code"], "101020100")
        self.assertNotEqual(shanghai["code"], "020000")

    def test_fixtures_are_present_and_sanitized(self):
        fixture_dir = ROOT / "tests" / "fixtures" / "liepin"
        expected = {
            "cond_init.json", "city_codes.json", "search_job_page_0.json",
            "detail_enterprise.json", "detail_headhunter.json", "observed_filter_probe.json",
            "list_page_1.json", "list_page_20_last.json", "list_page_21_overflow.json",
            "true_zero.json", "all_duplicate_page.json", "card_anomalies.json",
            "invalid_structure.json", "api_error_1400.json", "api_risk_zero.json",
            "verification_captcha.json", "login_wall.json", "about_blank.json",
            "rate_limit_text.json", "detail_verification.json",
        }
        present = {path.name for path in fixture_dir.glob("*.json")}
        self.assertEqual(present, expected)
        sensitive = ("cookie", "authorization", "password", "phone", "email", "token", "secret", "sessionid")
        for path in sorted(fixture_dir.glob("*.json")):
            text = path.read_text(encoding="utf-8")
            json.loads(text)
            for token in sensitive:
                self.assertNotIn(token, text.lower(), f"{path.name} contains {token}")

    def test_liepin_module_files_are_bounded(self):
        for directory in BRANCH_DIRS:
            for path in directory.glob("*.py"):
                lines = len(path.read_text(encoding="utf-8").splitlines())
                self.assertLessEqual(lines, 800, f"{path} has {lines} lines")

    def test_lazy_registry_paths_stay_inside_liepin_branch(self):
        from webui import platform_specs

        spec = platform_specs.require_platform_spec("liepin")
        for value in (
            spec.registration_module, spec.input_adapter_factory,
            spec.ai_adapter_factory, spec.source_factory, spec.migration_module,
        ):
            module = str(value).split(":", 1)[0]
            self.assertTrue(
                module.startswith(("webui.liepin", "webui.platforms_liepin")),
                module,
            )


if __name__ == "__main__":
    unittest.main()
