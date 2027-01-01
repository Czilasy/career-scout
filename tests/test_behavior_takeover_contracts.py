"""行为契约接管测试（Spec 053 T030/T031/T043 删除源码锁后的行为替代补充）。

全部用例只断言真实函数返回值、异常、状态副作用或纯内存 AST 扫描结果：
不读取产品源码文本、不做源码子串锁定、不访问外网、不触碰用户真实数据目录。
涉及敏感样本（密钥、私钥头、内网地址、本地路径）一律运行时拼接，避免本文件被
全历史/工作树敏感扫描误判为真实泄露。
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import copy
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import requests
import webui.updater as updater
from scripts import job_summary, scan_git_history, update_manifest
from tests import run_tier
from tests.test_test_health import scan_source

_MIRROR_HOST = "mirror.internal.test"
_BASE_URL = f"http://{_MIRROR_HOST}"


def _summary_b64(version: str, items: list[str]) -> str:
    raw = json.dumps({"version": version, "release_items": items}, ensure_ascii=False)
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def _manifest_payload(latest: str = "2.0.0", files: dict | None = None) -> dict:
    return {
        "latest": latest,
        "release_notes_version": latest.lstrip("vV"),
        "release_items": ["增加：镜像更新说明", "修复：版本提示错误"],
        "files": files if files is not None else {},
    }


def _win_entry(name: str = "CareerScout-v2.0.0.exe", size: int = 12345) -> dict:
    return {"name": name, "sha256": "ab" * 32, "size": size}


def _run_mirror(payload: dict, platform: str = "windows", current: str = "1.0.0"):
    resp = mock.Mock()
    resp.json.return_value = payload
    with mock.patch.multiple(
        updater,
        MIRROR_HOST=_MIRROR_HOST,
        MIRROR_BASE_URL=_BASE_URL,
        MIRROR_MANIFEST_URL=f"{_BASE_URL}/manifest.json",
    ), mock.patch.object(updater.requests, "get", return_value=resp) as get_mock, \
            mock.patch.object(updater, "_fetch_release_summary") as summary_mock:
        summary_mock.return_value = ("fallback body", ["增加：回退摘要"])
        info = updater._check_mirror(current, platform, checked_at=123.0)
    return info, get_mock, summary_mock


class MirrorUpdateContractTests(unittest.TestCase):
    """US6 镜像更新与回退保护的行为契约。"""

    def test_mirror_returns_none_when_host_unconfigured(self):
        with mock.patch.multiple(
            updater, MIRROR_HOST="", MIRROR_BASE_URL="", MIRROR_MANIFEST_URL=""
        ), mock.patch.object(updater.requests, "get") as get_mock:
            self.assertIsNone(updater._check_mirror("1.0.0", "windows"))
        get_mock.assert_not_called()

    def test_mirror_returns_none_when_manifest_request_fails(self):
        with mock.patch.multiple(
            updater,
            MIRROR_HOST=_MIRROR_HOST,
            MIRROR_BASE_URL=_BASE_URL,
            MIRROR_MANIFEST_URL=f"{_BASE_URL}/manifest.json",
        ), mock.patch.object(
            updater.requests, "get", side_effect=requests.RequestException("offline")
        ):
            self.assertIsNone(updater._check_mirror("1.0.0", "windows"))

    def test_mirror_returns_none_when_latest_format_invalid(self):
        info, _get_mock, _s = _run_mirror(_manifest_payload("not-a-version"))
        self.assertIsNone(info)

    def test_mirror_returns_none_when_not_newer_than_current(self):
        files = {"win": _win_entry()}
        info, _get_mock, _s = _run_mirror(_manifest_payload("1.2.0", files), current="1.2.0")
        self.assertIsNone(info)
        info2, _g2, _s2 = _run_mirror(_manifest_payload("1.2.0", files), current="1.3.0")
        self.assertIsNone(info2)

    def test_mirror_returns_no_asset_reason_when_platform_entry_missing(self):
        info, _g, _s = _run_mirror(_manifest_payload("2.0.0", {}), "windows")
        self.assertIsNotNone(info)
        self.assertTrue(info.has_update)
        self.assertEqual(info.reason, "no_asset")
        self.assertEqual(info.asset_url, "")

    def test_mirror_falls_back_when_asset_name_version_mismatches_latest(self):
        files = {"win": _win_entry("CareerScout-v1.9.9.exe")}
        info, _g, _s = _run_mirror(_manifest_payload("2.0.0", files), "windows")
        self.assertIsNone(info)

    def test_mirror_builds_download_urls_for_windows_asset(self):
        files = {"win": _win_entry(size=98765)}
        info, get_mock, summary_mock = _run_mirror(_manifest_payload("2.0.0", files), "windows")
        self.assertIsNotNone(info)
        self.assertEqual(info.latest, "2.0.0")
        self.assertEqual(info.asset_name, "CareerScout-v2.0.0.exe")
        self.assertEqual(info.asset_url, f"{_BASE_URL}/CareerScout-v2.0.0.exe")
        self.assertEqual(info.sha256_url, f"{_BASE_URL}/CareerScout-v2.0.0.exe.sha256")
        self.assertEqual(info.asset_size, 98765)
        self.assertEqual(info.release_items, ["增加：镜像更新说明", "修复：版本提示错误"])
        self.assertEqual(get_mock.call_args.kwargs.get("timeout"), updater.DOWNLOAD_TIMEOUT)
        summary_mock.assert_not_called()

    def test_mirror_builds_download_urls_for_macos_asset(self):
        files = {"mac": _win_entry("CareerScout-v2.0.0.dmg", size=222)}
        info, _g, _s = _run_mirror(_manifest_payload("v2.0.0", files), "macos")
        self.assertIsNotNone(info)
        self.assertEqual(info.latest, "2.0.0")
        self.assertEqual(info.asset_url, f"{_BASE_URL}/CareerScout-v2.0.0.dmg")
        self.assertEqual(info.asset_size, 222)

    def test_mirror_falls_back_to_github_summary_when_notes_version_stale(self):
        payload = _manifest_payload("2.0.0", {"win": _win_entry()})
        payload["release_notes_version"] = "1.9.0"
        info, _g, summary_mock = _run_mirror(payload, "windows")
        self.assertIsNotNone(info)
        summary_mock.assert_called_once_with("2.0.0")
        self.assertEqual(info.release_items, ["增加：回退摘要"])
        self.assertEqual(info.release_notes, "fallback body")

    def test_parse_version_handles_prefix_prerelease_and_short_forms(self):
        self.assertEqual(updater.parse_version("v2.4"), (2, 4, 0))
        self.assertEqual(updater.parse_version("V1.2.3-rc1"), (1, 2, 3))
        self.assertEqual(updater.parse_version(""), (0, 0, 0))

    def test_is_newer_compares_numeric_tuples_not_strings(self):
        self.assertTrue(updater.is_newer("1.10.0", "1.9.9"))
        self.assertFalse(updater.is_newer("1.9.0", "1.10.0"))
        self.assertFalse(updater.is_newer("2.0.0", "v2.0"))

    def test_asset_version_matches_rejects_extra_suffix_and_wrong_version(self):
        self.assertTrue(updater._asset_version_matches("CareerScout-v1.2.3.exe", "1.2.3"))
        self.assertTrue(updater._asset_version_matches("CareerScout-1.2.3.dmg", "1.2.3"))
        self.assertFalse(updater._asset_version_matches("CareerScout-v1.2.3.exe.sha256", "1.2.3"))
        self.assertFalse(updater._asset_version_matches("CareerScout-v1.2.4.exe", "1.2.3"))

    def test_download_url_allowlist_enforces_mirror_and_github_boundaries(self):
        with mock.patch.object(updater, "MIRROR_HOST", _MIRROR_HOST):
            self.assertTrue(updater._is_allowed_download_url(f"{_BASE_URL}/a.exe"))
            self.assertFalse(updater._is_allowed_download_url(f"https://{_MIRROR_HOST}/a.exe"))
            self.assertFalse(updater._is_allowed_download_url(f"http://{_MIRROR_HOST}:8080/a.exe"))
            self.assertFalse(updater._is_allowed_download_url(f"http://u@{_MIRROR_HOST}/a.exe"))
            self.assertFalse(updater._is_allowed_download_url("http://other.internal.test/a.exe"))
        self.assertTrue(
            updater._is_allowed_download_url("https://github.com/org/repo/releases/download/v1/a.exe")
        )
        self.assertFalse(updater._is_allowed_download_url("https://evil.example.com/a.exe"))

    def test_mirror_release_items_rejects_non_list_and_mismatched_declared_version(self):
        self.assertIsNone(updater._mirror_release_items({"release_items": "bad"}, "2.0.0"))
        self.assertIsNone(
            updater._mirror_release_items(
                {"release_notes_version": "9.9.9", "release_items": ["增加：x"]}, "2.0.0"
            )
        )
        self.assertEqual(
            updater._mirror_release_items(
                {"release_notes_version": "2.0.0", "release_items": ["新增：甲", "修复：乙"]},
                "2.0.0",
            ),
            ["增加：甲", "修复：乙"],
        )


class UpdateManifestMergeTests(unittest.TestCase):
    """镜像端 manifest 合并与原子写入前置校验契约。"""

    def test_merge_sets_latest_and_preserves_sibling_platform(self):
        original = {"latest": "1.0.0", "files": {"mac": {"name": "CareerScout-v1.0.0.dmg"}}}
        items = ["增加：一", "优化：二", "修复：三"]
        merged = update_manifest.merge_manifest(
            original, "2.0.0", "win", "CareerScout-v2.0.0.exe", "cd" * 32, "4096",
            _summary_b64("2.0.0", items),
        )
        self.assertEqual(merged["latest"], "2.0.0")
        self.assertEqual(merged["release_notes_version"], "2.0.0")
        self.assertEqual(merged["release_items"], items)
        self.assertEqual(merged["files"]["win"]["size"], 4096)
        self.assertEqual(merged["files"]["mac"], original["files"]["mac"])

    def test_merge_does_not_mutate_input_manifest(self):
        original = {"latest": "1.0.0", "files": {"mac": {"size": 1}}}
        snapshot = copy.deepcopy(original)
        update_manifest.merge_manifest(
            original, "2.0.0", "win", "CareerScout-v2.0.0.exe", "ef" * 32, 10,
            _summary_b64("2.0.0", ["增加：一", "优化：二", "修复：三"]),
        )
        self.assertEqual(original, snapshot)

    def test_merge_rejects_malformed_version_strings(self):
        for bad in ("1.2", "2.0.0-beta", "", "latest"):
            with self.subTest(version=bad), self.assertRaises(ValueError):
                update_manifest.merge_manifest(
                    {}, bad, "win", f"CareerScout-v{bad}.exe", "ab" * 32, 1,
                    _summary_b64("2.0.0", ["增加：一", "优化：二", "修复：三"]),
                )

    def test_merge_normalizes_v_prefixed_version(self):
        merged = update_manifest.merge_manifest(
            {}, "v2.1.0", "mac", "CareerScout-v2.1.0.dmg", "ab" * 32, 1,
            _summary_b64("2.1.0", ["增加：一", "优化：二", "修复：三"]),
        )
        self.assertEqual(merged["latest"], "2.1.0")
        self.assertEqual(merged["files"]["mac"]["name"], "CareerScout-v2.1.0.dmg")

    def test_merge_rejects_unknown_platform_key(self):
        with self.assertRaises(ValueError):
            update_manifest.merge_manifest(
                {}, "2.0.0", "linux", "CareerScout-v2.0.0.exe", "ab" * 32, 1,
                _summary_b64("2.0.0", ["增加：一", "优化：二", "修复：三"]),
            )

    def test_merge_rejects_filename_version_or_extension_mismatch(self):
        s = _summary_b64("2.0.0", ["增加：一", "优化：二", "修复：三"])
        for name in ("CareerScout-v1.9.9.exe", "CareerScout-v2.0.0.zip", "setup.exe"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                update_manifest.merge_manifest({}, "2.0.0", "win", name, "ab" * 32, 1, s)

    def test_merge_rejects_summary_version_mismatch_and_bad_payload(self):
        items = ["增加：一", "优化：二", "修复：三"]
        with self.assertRaises(ValueError):
            update_manifest.merge_manifest(
                {}, "2.0.0", "win", "CareerScout-v2.0.0.exe", "ab" * 32, 1,
                _summary_b64("1.9.9", items),
            )
        with self.assertRaises(ValueError):
            update_manifest.merge_manifest(
                {}, "2.0.0", "win", "CareerScout-v2.0.0.exe", "ab" * 32, 1, "@@not-base64@@"
            )

    def test_merge_enforces_summary_item_count_bounds_after_stripping(self):
        s2 = _summary_b64("2.0.0", ["增加：一", "优化：二"])
        s9 = _summary_b64("2.0.0", [f"增加：第{i}项内容" for i in range(9)])
        for bad_s in (s2, s9):
            with self.subTest(bad_s=bad_s[:12]), self.assertRaises(ValueError):
                update_manifest.merge_manifest(
                    {}, "2.0.0", "win", "CareerScout-v2.0.0.exe", "ab" * 32, 1, bad_s
                )
        padded = _summary_b64("2.0.0", ["  增加：一  ", "   ", "修复：二", "优化：三"])
        merged = update_manifest.merge_manifest(
            {}, "2.0.0", "win", "CareerScout-v2.0.0.exe", "ab" * 32, 1, padded
        )
        self.assertEqual(merged["release_items"], ["增加：一", "修复：二", "优化：三"])
        self.assertEqual(merged["release_notes"], "• 增加：一\n• 修复：二\n• 优化：三")


class HistoryScannerContractTests(unittest.TestCase):
    """敏感扫描规则、占位过滤与按行指纹去重契约。"""

    def setUp(self):
        self.rules = scan_git_history.build_rules()

    def _rules_for(self, text: str, lit_rules=()) -> set[str]:
        hits: dict = {}
        scan_git_history.scan_text(text, "sample/module.py", self.rules, list(lit_rules), hits)
        return {v["rule"] for v in hits.values()}, hits

    def test_realistic_api_key_flagged_and_never_echoed_in_records(self):
        key = "sk-" + "A7b9Q2" * 5
        text = "api_" + "key" + f' = "{key}"'
        found, hits = self._rules_for(text)
        self.assertIn("credential_api_key", found)
        self.assertNotIn(key, json.dumps(list(hits.values()), ensure_ascii=False))

    def test_known_test_dummy_api_key_prefixes_are_filtered(self):
        for prefix in ("sk-super-", "sk-never-", "sk-secret-"):
            token = prefix + "Z" * 24
            found, _ = self._rules_for("token_value = " + token)
            self.assertNotIn("credential_api_key", found)

    def test_password_containing_12345_is_not_treated_as_placeholder(self):
        pwd = "AbCdEf12345GhJkL"
        line = "pass" + "word = \"" + pwd + "\""
        found, _ = self._rules_for(line)
        self.assertIn("credential_assignment", found)

    def test_private_key_block_and_aws_key_markers_detected(self):
        pem_line = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
        aws_line = "aws = " + "AKIA" + "1234567890ABCDEF"
        self.assertIn("private_key_block", self._rules_for(pem_line)[0])
        self.assertIn("credential_aws_access_key", self._rules_for(aws_line)[0])

    def test_demo_user_windows_path_ignored_and_real_user_path_flagged(self):
        demo_path = "C:" + "\\Users\\demo\\project\\main.py"
        real_path = "C:" + "\\Users\\realperson77\\project\\main.py"
        self.assertNotIn("local_windows_user_path", self._rules_for(demo_path)[0])
        self.assertIn("local_windows_user_path", self._rules_for(real_path)[0])

    def test_doc_test_ip_ignored_while_private_and_mirror_ips_flagged(self):
        doc_ip = ".".join(("192", "168", "1", "1"))
        priv_ip = ".".join(("10", "12", "0", "8"))
        mirror_ip = ".".join(("49", "232", "60", "135"))
        self.assertNotIn("internal_private_ip", self._rules_for(f"host = {doc_ip}")[0])
        self.assertIn("internal_private_ip", self._rules_for(f"host = {priv_ip}")[0])
        self.assertIn("mirror_host_ip", self._rules_for(f"host = {mirror_ip}")[0])

    def test_local_env_marker_suppressed_only_on_local_path_lines(self):
        lit = [("local_env_marker", ("myenvtoken",))]
        path_line = ("D:" + "/项目/demo/") + "myenvtoken"
        found1, _ = self._rules_for(path_line, lit)
        self.assertIn("local_project_path", found1)
        self.assertNotIn("local_env_marker", found1)
        found2, _ = self._rules_for("plain myenvtoken reference", lit)
        self.assertIn("local_env_marker", found2)
        self.assertNotIn("local_project_path", found2)

    def test_old_account_literal_rule_matches_configured_alias_only(self):
        alias = "czyooutzilas" + "-" + "sketch"
        lit = [("old_account_name", (alias,))]
        self.assertIn("old_account_name", self._rules_for(f"author = {alias}", lit)[0])
        self.assertNotIn("old_account_name", self._rules_for("author = someone-else", lit)[0])

    def test_dedupe_uses_line_hash_so_distinct_lines_on_same_number_both_survive(self):
        ip_a = ".".join(("10", "1", "2", "3"))
        ip_b = ".".join(("10", "9", "8", "7"))
        hits: dict = {}
        scan_git_history.scan_text(f"host={ip_a}\n", "a.py", self.rules, [], hits)
        scan_git_history.scan_text(f"host={ip_b}\n", "a.py", self.rules, [], hits)
        scan_git_history.scan_text(f"host={ip_a}\n", "a.py", self.rules, [], hits)
        ip_hits = [v for v in hits.values() if v["rule"] == "internal_private_ip"]
        self.assertEqual(len(ip_hits), 2)
        self.assertEqual(sum(v["hits"] for v in ip_hits), 3)
        self.assertEqual(len({v["line_sha256"] for v in ip_hits}), 2)


class _FakeResolver:
    def __init__(self, existing=(), symbols=()):
        self.existing = set(existing)
        self.symbols = set(symbols)
        self.exists_calls: list[str] = []
        self.sym_calls: list[tuple[str, str]] = []

    def module_exists(self, dotted: str) -> bool:
        self.exists_calls.append(dotted)
        return dotted in self.existing

    def has_symbol(self, module: str, symbol: str) -> bool:
        self.sym_calls.append((module, symbol))
        return (module, symbol) in self.symbols


class TestHealthScannerContractTests(unittest.TestCase):
    """四类健康守卫纯内存样本行为验证（不落地文件、不导入目标模块）。"""

    def _scan(self, src: str, rel: str = "tests/test_mem_sample.py", resolver=None):
        return scan_source(rel, src, resolver)

    def test_subprocess_timeout_none_and_missing_timeout_flagged_but_positive_passes(self):
        src = (
            "import subprocess\n"
            "def test_a():\n"
            "    subprocess.run(['x'])\n"
            "    subprocess.run(['x'], timeout=None)\n"
            "    subprocess.run(['x'], timeout=5)\n"
            "    assert True is not False\n"
        )
        out = self._scan(src)
        kinds = [k.rsplit("::", 1)[1] for k in out["no_timeout_calls"]]
        self.assertEqual(kinds, ["nt:subprocess"])
        self.assertEqual(sum(out["no_timeout_calls"].values()), 2)

    def test_function_aliases_for_subprocess_and_urlopen_detected(self):
        src = (
            "from subprocess import run as srun\n"
            "from urllib.request import urlopen as uopen\n"
            "def test_a():\n"
            "    srun(['x'])\n"
            "    uopen('http://example.invalid')\n"
            "    assert len('x') == 1\n"
        )
        out = self._scan(src)
        keys = " ".join(out["no_timeout_calls"].keys())
        self.assertIn("nt:subprocess", keys)
        self.assertIn("nt:network", keys)

    def test_nonblocking_lock_acquire_exempt_and_blocking_without_timeout_flagged(self):
        src = (
            "def test_a(lock):\n"
            "    lock.acquire(False)\n"
            "    lock.acquire(blocking=False)\n"
            "    lock.acquire()\n"
            "    lock.acquire(timeout=None)\n"
            "    assert lock is not None\n"
        )
        out = self._scan(src)
        self.assertEqual(sum(out["no_timeout_calls"].values()), 2)

    def test_thread_join_without_real_timeout_flagged(self):
        src = (
            "def test_a(t):\n"
            "    t.join()\n"
            "    t.join(None)\n"
            "    t.join(1.5)\n"
            "    assert t is not None\n"
        )
        out = self._scan(src)
        self.assertEqual(sum(out["no_timeout_calls"].values()), 2)

    def test_relative_import_resolution_uses_tests_package_base(self):
        res = _FakeResolver(existing={"tests.sub.deep", "tests.sub", "tests"}, symbols=set())
        src = "from . import helper_mod\nfrom .. import sibling\n"
        out = self._scan(src, rel="tests/sub/deep/test_sample.py", resolver=res)
        self.assertIn("tests.sub.deep", res.exists_calls)
        self.assertIn("tests.sub", res.exists_calls)
        self.assertIn(("tests.sub.deep", "helper_mod"), res.sym_calls)
        self.assertIn(("tests.sub", "sibling"), res.sym_calls)
        self.assertEqual(sum(out["orphan"].values()), 2)

    def test_missing_module_and_symbol_reported_via_orphan_categories(self):
        res = _FakeResolver(existing={"scripts.ok_mod"}, symbols={("scripts.ok_mod", "real_fn")})
        src = (
            "from scripts.missing_mod import anything\n"
            "from scripts.ok_mod import real_fn, absent_fn\n"
            "import scripts.also_missing\n"
            "def test_a():\n"
            "    assert real_fn is not None or absent_fn is None\n"
        )
        out = self._scan(src, resolver=res)
        keys = " ".join(out["orphan"].keys())
        self.assertIn("orphan:mod", keys)
        self.assertIn("orphan:sym", keys)
        self.assertEqual(sum(out["orphan"].values()), 3)

    def test_hollow_patterns_detected_and_real_assertions_clean(self):
        bad = (
            "def test_a():\n    assert True\n"
            "def test_b():\n    x = 1\n    self.assertEqual(x, x)\n"
            "def test_c(self):\n    pass\n"
            "def test_d(self):\n    for i in range(3):\n        pass\n    self.assertEqual(i, 2)\n"
            "def test_e(self):\n"
            "    try:\n        v = int('1')\n        assert v == 1\n"
            "    except Exception:\n        pass\n"
        )
        keys = " ".join(self._scan(bad)["hollow_assertion"].keys())
        for marker in ("hollow:true", "hollow:self_cmp", "hollow:no_assert", "hollow:loop", "hollow:swallow"):
            self.assertIn(marker, keys)
        good = "def test_ok(self):\n    x = 2 + 1\n    self.assertEqual(x, 3)\n"
        self.assertEqual(sum(self._scan(good)["hollow_assertion"].values()), 0)

    def test_constant_skip_decorators_and_skip_only_methods_flagged(self):
        src = (
            "import sys\nimport unittest\n"
            "class T(unittest.TestCase):\n"
            "    @unittest.skip('always')\n"
            "    def test_a(self):\n        self.assertTrue(1)\n"
            "    @unittest.skipIf(True, 'always')\n"
            "    def test_b(self):\n        self.assertTrue(1)\n"
            "    def test_c(self):\n        self.skipTest('later')\n"
            "    @unittest.skipIf(sys.platform != 'win32', 'platform')\n"
            "    def test_d(self):\n        self.assertTrue(1)\n"
        )
        out = self._scan(src)
        self.assertEqual(sum(out["always_skipped"].values()), 3)


class TierRunnerContractTests(unittest.TestCase):
    """分层运行器清单读取与拒绝未登记模块契约（不执行测试套件）。"""

    def test_read_manifest_strips_comments_blanks_and_dedupes_in_order(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "list.txt"
            p.write_text(
                "# header\n\ntests.test_b\n  tests.test_a  \ntests.test_b\n",
                encoding="utf-8",
            )
            self.assertEqual(run_tier._read_manifest(str(p)), ["tests.test_b", "tests.test_a"])

    def test_read_manifest_missing_file_exits(self):
        with self.assertRaises(SystemExit):
            run_tier._read_manifest(str(pathlib.Path(tempfile.gettempdir()) / "no_such_manifest_053.txt"))

    def test_build_suite_rejects_unregistered_module_before_import(self):
        with self.assertRaises(SystemExit) as ctx:
            run_tier.build_suite(["tests.test_not_registered_in_tiers_xyz"])
        self.assertIn("tiers.py", str(ctx.exception))

    def test_main_requires_tier_or_include_file_and_valid_tier_choice(self):
        for argv in ([], ["not-a-tier"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run_tier.main(argv)

    def test_main_returns_one_for_empty_manifest_without_running_tests(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "empty.txt"
            p.write_text("# only comments\n\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                rc = run_tier.main(["--include-file", str(p)])
        self.assertEqual(rc, 1)


class JobSummaryCliContractTests(unittest.TestCase):
    """命令行参数行为契约（替代原源码字符串锁）。"""

    def test_parser_rejects_removed_flags_and_mutually_exclusive_output_modes(self):
        parser = job_summary.build_arg_parser()
        for bad in (["--resume"], ["--enable-llm"], ["--summary-only", "--prompt-only"]):
            with self.subTest(bad=bad), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                parser.parse_args(bad)
        args = parser.parse_args(["--summary-only", "--top", "5"])
        self.assertTrue(args.summary_only)
        self.assertFalse(args.prompt_only)
        self.assertEqual(args.top, 5)

    def test_positive_int_type_rejects_zero_negative_and_non_numeric(self):
        self.assertEqual(job_summary.positive_int("3"), 3)
        for bad in ("0", "-2", "abc", None):
            with self.subTest(bad=bad), self.assertRaises(argparse.ArgumentTypeError):
                job_summary.positive_int(bad)

    def test_main_returns_nonzero_when_no_jobs_file_in_result_dir(self):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            rc = job_summary.main(["--result-dir", td, "--summary-only"])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
