"""051 T042：智通树枝边界、门面隔离与 BOSS/智联黄金等价。"""

from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import re
import subprocess
import unittest

from webui.ai_platform_adapter import resolve_platform_ai_adapter
from webui.platform_input_adapter import resolve_platform_input_adapter
from webui.platforms import (
    get_platform,
    resolve_login_space,
    validate_filter_values,
)
from webui.platforms_checks import derive_zhilian_profile_dir
from webui.platforms_schema import BOSS_DEFAULT_CDP_PORT, ZHILIAN_DEFAULT_CDP_PORT

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASELINE_COMMIT = "0445426"
# 051 交付提交：黑名单审计只覆盖 051 自己的提交区间（AGENTS「已结束交付的文件
# 范围审计固定在其历史提交区间」），不用旧白名单永久限制后续已授权的树干改动。
ZHITONG_DELIVERY_COMMIT = "afcb335"

ZHITONG_FILES = sorted(
    list((ROOT / "webui" / "zhitong").glob("**/*.py"))
    + list((ROOT / "scripts" / "zhitong").glob("**/*.py"))
    + [ROOT / "webui" / "platforms_zhitong.py"]
)

FORBIDDEN_IMPORT_PREFIXES = (
    "webui.platforms_boss",
    "webui.platforms_zhilian",
    "webui.source_boss",
    "webui.source_zhilian",
    "scripts.boss",
    "scripts.zhilian",
)

BLACKLIST_PATHS = (
    "webui/pipeline_exec_search.py",
    "webui/exec_search_api.py",
    "webui/pipeline_exec_details.py",
    "webui/core.py",
)

GOLDEN_BOSS_SCHEMA_HASH = "0082a4d602db7cbe755b7969b008089c56013c08d9de38fc6914b9bf9b3411c8"
GOLDEN_ZHILIAN_SCHEMA_HASH = "92df17922457d6689fa8336499ca67255a680f07e00362aaf2709a49583c150c"
GOLDEN_BOSS_PLAN_HASH = "3331babb9c21a2ba3c659701719ce9688c0019bb3ecf5992c8c0be0a13e400c8"
GOLDEN_ZHILIAN_PLAN_HASH = "6d43fc2648f7fd9365ab94ea217a0cf470d8c2408bb795fa49378674ad8a64aa"


def _json_hash(value: object) -> str:
    blob = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class ZhitongImportBoundaryTest(unittest.TestCase):
    def test_no_boss_or_zhilian_private_imports(self):
        offenders: list[str] = []
        for path in ZHITONG_FILES:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                modules: list[str] = []
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                for module in modules:
                    if any(module == prefix or module.startswith(prefix + ".")
                           for prefix in FORBIDDEN_IMPORT_PREFIXES):
                        offenders.append(f"{path.name}:{node.lineno}:{module}")
                    if module == "webui.source":
                        offenders.append(f"{path.name}:{node.lineno}:webui.source facade")
        self.assertEqual(offenders, [])

    def test_no_subprocess_paths_to_other_platform_scripts(self):
        offenders = []
        for path in ZHITONG_FILES:
            source = path.read_text(encoding="utf-8")
            for marker in ("scripts/boss/", "scripts/zhilian/", "scripts\\boss\\",
                           "scripts\\zhilian\\"):
                if marker in source:
                    offenders.append(f"{path.name}:{marker}")
        self.assertEqual(offenders, [])


class ZhitongLineAndHygieneTest(unittest.TestCase):
    def test_new_python_files_stay_small(self):
        for path in ZHITONG_FILES:
            lines = len(path.read_text(encoding="utf-8").splitlines())
            with self.subTest(file=path.name):
                self.assertLessEqual(lines, 600)
        source_lines = len((ROOT / "webui" / "zhitong" / "source.py")
                           .read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(source_lines, 600)

    def test_no_getlogger_bare_pass_or_silent_except(self):
        for path in ZHITONG_FILES:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            with self.subTest(file=path.name):
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                        self.assertNotEqual(node.func.id, "getLogger")
                    if isinstance(node, ast.ExceptHandler):
                        body = node.body
                        self.assertFalse(
                            len(body) == 1 and isinstance(body[0], ast.Pass),
                            f"{path.name}:{node.lineno} 裸 pass 吞异常",
                        )
                        self.assertFalse(
                            len(body) == 1 and isinstance(body[0], ast.Expr)
                            and isinstance(body[0].value, ast.Constant)
                            and isinstance(body[0].value.value, str),
                            f"{path.name}:{node.lineno} 静默 except",
                        )

    def test_blacklisted_heavy_files_not_touched_since_baseline(self):
        try:
            output = subprocess.run(
                ["git", "diff", "--name-only",
                 f"{BASELINE_COMMIT}..{ZHITONG_DELIVERY_COMMIT}", "--", *BLACKLIST_PATHS],
                cwd=ROOT, capture_output=True, text=True, check=True,
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            self.skipTest(f"git baseline unavailable: {exc}")
        self.assertEqual([line for line in output.splitlines() if line.strip()], [])

    def test_discovery_view_not_growing(self):
        try:
            baseline = subprocess.run(
                ["git", "show", f"{BASELINE_COMMIT}:webui/src/views/DiscoveryView.vue"],
                cwd=ROOT, capture_output=True, text=True, check=True,
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            self.skipTest(f"git baseline unavailable: {exc}")
        current = (ROOT / "webui" / "src" / "views" / "DiscoveryView.vue").read_text(
            encoding="utf-8")
        self.assertLessEqual(len(current.splitlines()), len(baseline.splitlines()))


class BossZhilianGoldenEquivalenceTest(unittest.TestCase):
    def test_filter_schema_golden(self):
        boss = get_platform("boss").filter_schema.to_dict()
        zhilian = get_platform("zhilian").filter_schema.to_dict()
        self.assertEqual(
            get_platform("boss").filter_schema.field_keys(),
            ("salary", "experience", "degree", "industry", "scale",
             "recruiter_activity", "stage"),
        )
        self.assertEqual(
            get_platform("zhilian").filter_schema.field_keys(),
            ("salary", "experience", "degree", "industry", "scale",
             "company_nature", "recruiter_activity"),
        )
        self.assertEqual(_json_hash(boss), GOLDEN_BOSS_SCHEMA_HASH)
        self.assertEqual(_json_hash(zhilian), GOLDEN_ZHILIAN_SCHEMA_HASH)
        self.assertNotIn("zhitong", json.dumps([boss, zhilian], ensure_ascii=False))

    def test_plan_item_golden(self):
        kwargs = dict(
            keyword="Python", city="全国", location={}, combo_key="combo-1",
            target_pages=3, start_page=1, list_output_path=None,
        )
        boss = resolve_platform_input_adapter("boss").build_plan_item(
            source_filters={"salary": ["3-5K"]}, **kwargs,
        )
        zhilian = resolve_platform_input_adapter("zhilian").build_plan_item(
            source_filters={}, **kwargs,
        )
        self.assertEqual(_json_hash(boss), GOLDEN_BOSS_PLAN_HASH)
        self.assertEqual(_json_hash(zhilian), GOLDEN_ZHILIAN_PLAN_HASH)

    def test_login_space_and_adapter_golden(self):
        boss = resolve_login_space("boss", "acct", boss_profile_dir="C:/p/a")
        zhilian = resolve_login_space("zhilian", "acct", boss_profile_dir="C:/p/a")
        self.assertEqual(
            boss, type(boss)("boss", "acct", "boss:acct", BOSS_DEFAULT_CDP_PORT),
        )
        self.assertEqual(
            zhilian,
            type(zhilian)("zhilian", "acct", "zhilian:acct", ZHILIAN_DEFAULT_CDP_PORT),
        )
        self.assertEqual(derive_zhilian_profile_dir("C:/p/a"), "C:/p/a.zhilian")
        self.assertEqual(BOSS_DEFAULT_CDP_PORT, 9222)
        self.assertEqual(ZHILIAN_DEFAULT_CDP_PORT, 9223)
        self.assertEqual(
            resolve_platform_ai_adapter("boss").filter_fields,
            ("experience", "degree", "scale", "stage", "industry"),
        )
        self.assertEqual(
            resolve_platform_ai_adapter("zhilian").filter_fields,
            ("experience", "degree", "scale", "industry", "company_nature"),
        )

    def test_cross_platform_fields_still_rejected(self):
        with self.assertRaises(ValueError):
            validate_filter_values("zhilian", schema_version=1,
                                   screening_fields={"stage": ["804"]})
        with self.assertRaises(ValueError):
            validate_filter_values("boss", schema_version=1,
                                   screening_fields={"company_nature": ["1"]})


class ZhitongReadOnlyBoundaryTest(unittest.TestCase):
    FORBIDDEN_WRITE_URL = re.compile(
        r"(/api/[^\s\"']*(apply|favorite|contact|chat|message))", re.IGNORECASE,
    )
    FORBIDDEN_HTTP_METHOD = re.compile(r"\b(POST|PUT|DELETE|PATCH)\b")
    FORBIDDEN_CAPTCHA = re.compile(
        r"(2captcha|anti-?captcha|打码|破解验证码|bypass\s+captcha)", re.IGNORECASE,
    )

    def test_no_write_api_or_captcha_bypass(self):
        offenders = []
        for path in ZHITONG_FILES:
            source = path.read_text(encoding="utf-8")
            for pattern in (self.FORBIDDEN_WRITE_URL, self.FORBIDDEN_CAPTCHA):
                for match in pattern.finditer(source):
                    line = source[:match.start()].count("\n") + 1
                    offenders.append(f"{path.name}:{line}:{match.group(0)}")
            for match in self.FORBIDDEN_HTTP_METHOD.finditer(source):
                # CDP 自身的 /json/new、/json/close 控制端点固定用 PUT 与
                # 127.0.0.1 通信；它不是岗位平台写接口，单独放行。
                context = source[max(0, match.start() - 300):match.end() + 50]
                if "127.0.0.1" in context or "localhost" in context:
                    continue
                # cdp.py 的 _http_json 只服务 127.0.0.1 的 CDP 控制端点，
                # /json/new、/json/close 固定 PUT；该文件不接触岗位平台写接口。
                if path.name == "cdp.py" and match.group(0) == "PUT":
                    continue
                line = source[:match.start()].count("\n") + 1
                offenders.append(f"{path.name}:{line}:{match.group(0)}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
