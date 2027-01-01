"""按依赖分层运行后端测试（Spec 053 T024）。

用法：
  uv run python -m tests.run_tier fast
  uv run python -m tests.run_tier --include-file tests/windows_platform_subset.txt
--include-file 指定时只运行清单中的模块（每行一个模块名，支持空行与 # 注释）。
"""
from __future__ import annotations

import argparse
import os
import sys
import unittest
from pathlib import Path

from . import db_template
from .tiers import TIERS


def _read_manifest(path: str) -> list[str]:
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"清单文件不存在: {path}")
    modules: list[str] = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and line not in modules:
            modules.append(line)
    return modules


def build_suite(modules: list[str]) -> unittest.TestSuite:
    known = {m for names in TIERS.values() for m in names}
    unknown = [m for m in modules if m not in known]
    if unknown:
        raise SystemExit(f"以下模块未在 tests/tiers.py 登记，拒绝运行: {unknown}")
    loader = unittest.TestLoader()
    return unittest.TestSuite(loader.loadTestsFromName(m) for m in modules)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run tests by dependency tier")
    parser.add_argument("tier", nargs="?", choices=("fast", "mid", "slow"), default=None)
    parser.add_argument("--include-file", default=None)
    parser.add_argument("--verbosity", type=int, default=1)
    args = parser.parse_args(argv)
    if args.include_file:
        modules = _read_manifest(args.include_file)
        effective_tier = args.tier or "subset"
    elif args.tier is not None:
        modules = list(TIERS[args.tier])
        effective_tier = args.tier
    else:
        parser.error("未指定 --include-file 时必须给出 fast|mid|slow")
    if not modules:
        print("清单为空：没有可运行的测试模块", file=sys.stderr)
        return 1
    os.environ["CAREER_SCOUT_TEST_TIER"] = effective_tier
    db_template.reset_sleep_records()
    result = unittest.TextTestRunner(verbosity=args.verbosity).run(build_suite(modules))
    ok = result.wasSuccessful()
    if effective_tier == "fast":
        try:
            db_template.assert_no_fast_sleeps()
        except AssertionError as exc:
            print(str(exc), file=sys.stderr)
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
