#!/usr/bin/env python3
"""全历史敏感信息扫描（Spec 053 T066 / FR-039 / SC-015）：凭据、私钥、本地绝对路径、旧账号、内网/镜像地址。
stdout 每行只输出 ``文件路径:行号: 规则名``，不回显命中内容，不改写历史；``--worktree`` 只扫当前已跟踪文件。
``--json-out`` 输出去重清单（含行指纹与是否仍在 HEAD/工作树该行），``--fail-on-hit`` 有命中退出 1。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAX_BLOB_BYTES = 5 * 1024 * 1024
MAX_LINE_LEN = 20000
SKIP_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".icns", ".webp", ".pdf", ".zip", ".gz",
    ".whl", ".tar", ".7z", ".exe", ".dll", ".dmg", ".woff", ".woff2", ".ttf", ".pyc", ".db",
)
# 仅作用于赋值右侧取值或 sk- 令牌本身，不看变量名；具体测试口令前缀避免误吞含 12345 的真密码
_PLACEHOLDER_MARKS = (
    "example", "dummy", "fake", "mock", "placeholder", "your_", "your-", "xxxx",
    "sample", "test_", "<", "redacted", "changeme", "process.env", "os.environ", "getenv",
    "sk-super-", "sk-never-", "sk-secret-",
)
_OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
# URL 安全用例固定 SSRF 测试入参（非公网可达内网基础设施，分片拼接防自命中）
_DOC_TEST_IPS = frozenset({".".join(("192", "168", "1", "1"))})


def _literal_rules() -> list[tuple[str, tuple[str, ...]]]:
    local_env = [p for p in os.environ.get("CAREER_SCOUT_LOCAL_ENV_PATHS", "").split("|") if p]
    cfg = pathlib.Path.home() / ".career-scout" / "local_env.txt"
    if cfg.is_file():
        local_env.extend(s.strip() for s in cfg.read_text(encoding="utf-8", errors="replace").splitlines() if s.strip())
    # 历史仓库旧 GitHub 账号别名（默认纳入；分片拼接避免扫描器自身源码命中）
    old_accounts = ["czyooutzilas" + "-" + "sketch"] + [s.strip() for s in os.environ.get("CAREER_SCOUT_OLD_ACCOUNTS", "").split("|") if s.strip()]
    out = []
    if local_env:
        out.append(("local_env_marker", tuple(sorted(set(local_env), key=len, reverse=True))))
    if old_accounts:
        out.append(("old_account_name", tuple(sorted(set(old_accounts), key=len, reverse=True))))
    return out


def build_rules() -> list[tuple[str, re.Pattern[str]]]:
    mirror_ip = ".".join(("49", "232", "60", "135"))  # 分片拼接避免扫描器自身源码被命中
    extra_ips = tuple(s for s in os.environ.get("CAREER_SCOUT_SCAN_EXTRA_IPS", "").split("|") if s)
    ip_rules = [
        ("mirror_host_ip", re.compile(re.escape(mirror_ip))),
        ("internal_private_ip", re.compile(
            rf"\b(?:10\.(?:{_OCTET})\.(?:{_OCTET})\.(?:{_OCTET})"
            rf"|172\.(?:1[6-9]|2\d|3[01])\.(?:{_OCTET})\.(?:{_OCTET})"
            rf"|192\.168\.(?:{_OCTET})\.(?:{_OCTET})"
            rf"|169\.254\.(?:{_OCTET})\.(?:{_OCTET}))\b"
        )),
    ]
    for ip in extra_ips:
        ip_rules.append(("extra_internal_ip", re.compile(re.escape(ip))))
    return [
        ("credential_api_key", re.compile(r"(?<![A-Za-z0-9])sk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
        ("credential_aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )*PRIVATE KEY-----")),
        ("credential_assignment", re.compile(
            r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token"
            r"|client[_-]?secret|password|passwd)\b\s*[:=]\s*['\"]([^'\"\s]{16,})['\"]"
        )),
        ("local_windows_user_path", re.compile(
            r"[A-Za-z]:[\\/]Users[\\/](?!(?:demo|example|fake|mock|test|sample|public|guest|Default)(?:[\\/]|[-_])|<)"
            r"[^\s\\/:*?\"<>|]+"
        )),
        ("local_project_path", re.compile(r"[A-Za-z]:[\\/]项目[\\/][^\s\\/:*?\"<>|]+")),
        ("local_mac_user_path", re.compile(r"/Users/(?!Shared/|guest/|example/|test/)[A-Za-z0-9_.-]+/")),
    ] + ip_rules


def _line_hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8", errors="replace")).hexdigest()[:16]


def _head_or_worktree_line_hashes(paths: set[str]) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    head_map, wt_map = {}, {}
    for rel in paths:
        try:
            data = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8", errors="replace")
        except subprocess.CalledProcessError:
            data = ""
        head_map[rel] = {_line_hash(ln[:MAX_LINE_LEN]) for ln in data.splitlines()}
        wp = ROOT / rel
        wtxt = wp.read_text(encoding="utf-8", errors="replace") if wp.is_file() else ""
        wt_map[rel] = {_line_hash(ln[:MAX_LINE_LEN]) for ln in wtxt.splitlines()}
    return head_map, wt_map


def scan_text(text: str, rel_path: str, rules, lit_rules, hits: dict) -> None:
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line[:MAX_LINE_LEN]
        found_rules: set[str] = set()
        for name, rx in rules:
            if name in found_rules:
                continue
            for m in rx.finditer(line):
                if name in ("credential_assignment", "credential_api_key") and any(
                    mark in m.group(1 if name == "credential_assignment" else 0).lower()
                    for mark in _PLACEHOLDER_MARKS
                ):
                    continue
                if name == "internal_private_ip" and m.group(0) in _DOC_TEST_IPS:
                    continue
                found_rules.add(name)
                break
        for name, literals in lit_rules:
            if name == "local_env_marker" and (
                "local_project_path" in found_rules or "local_windows_user_path" in found_rules
            ):
                continue
            if any(lit in line for lit in literals):
                found_rules.add(name)
        lh = _line_hash(line) if found_rules else ""
        for name in found_rules:
            entry = hits.setdefault((name, rel_path, line_no, lh), {
                "rule": name, "path": rel_path, "line": line_no, "line_sha256": lh, "hits": 0,
            })
            entry["hits"] += 1


def _git(args: list[str], input_bytes: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, input=input_bytes, capture_output=True, check=True).stdout


def iter_history_blobs(rev: str):
    raw = _git(["rev-list", "--objects", rev]).decode("utf-8", errors="replace")
    sha_paths: dict[str, list[str]] = {}
    for ln in raw.splitlines():
        parts = ln.split(" ", 1)
        if len(parts) == 2 and parts[1] and not parts[1].endswith(SKIP_SUFFIXES):
            paths = sha_paths.setdefault(parts[0], [])
            if parts[1] not in paths:
                paths.append(parts[1])
    shas = list(sha_paths)
    keep: list[tuple[str, int]] = []
    for i in range(0, len(shas), 2000):
        chunk = shas[i:i + 2000]
        out = _git(["cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
                   ("\n".join(chunk) + "\n").encode()).decode()
        for ln in out.splitlines():
            sp = ln.split()
            if len(sp) == 3 and sp[1] == "blob" and 0 < int(sp[2]) <= MAX_BLOB_BYTES:
                keep.append((sp[0], int(sp[2])))
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert proc.stdin is not None and proc.stdout is not None
        for i in range(0, len(keep), 100):
            batch = keep[i:i + 100]
            proc.stdin.write("".join(f"{sha}\n" for sha, _ in batch).encode())
            proc.stdin.flush()
            for _sha, _sz in batch:
                header = proc.stdout.readline().decode().split()
                if len(header) < 3:
                    continue
                data = proc.stdout.read(int(header[2]))
                proc.stdout.read(1)
                if b"\x00" not in data[:8192]:
                    yield _sha, sha_paths.get(_sha, [])[:20], data.decode("utf-8", errors="replace")
    finally:
        if proc.stdin:
            proc.stdin.close()
        if proc.stdout:
            proc.stdout.close()
        proc.wait(timeout=30)


def iter_worktree_files():
    raw = _git(["ls-files", "-z"]).decode("utf-8", errors="replace")
    for rel in sorted(p for p in raw.split("\0") if p and not p.endswith(SKIP_SUFFIXES)):
        p = ROOT / rel
        if not p.is_file() or p.stat().st_size > MAX_BLOB_BYTES:
            continue
        data = p.read_bytes()
        if b"\x00" not in data[:8192]:
            yield rel, data.decode("utf-8", errors="replace")

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan git history for secrets and local markers")
    parser.add_argument("--rev", default="--all", help="git rev-list 起点（默认 --all 全部历史）")
    parser.add_argument("--worktree", action="store_true", help="只扫描当前已跟踪文件工作树内容")
    parser.add_argument("--json-out", default="", help="去重机器可读清单写入路径（不含命中原文）")
    parser.add_argument("--fail-on-hit", action="store_true", help="存在命中时以退出码 1 返回")
    args = parser.parse_args(argv)
    rules, lit_rules, hits = build_rules(), _literal_rules(), {}
    head_paths = set(_git(["ls-files", "-z"]).decode("utf-8", errors="replace").split("\0"))
    if args.worktree:
        for rel, text in iter_worktree_files():
            scan_text(text, rel, rules, lit_rules, hits)
    else:
        for _sha, paths, text in iter_history_blobs(args.rev):
            for rel in paths:
                scan_text(text, rel, rules, lit_rules, hits)
    ordered = [hits[k] for k in sorted(hits, key=lambda k: (k[1], k[2], k[0], k[3]))]
    hmap, wmap = _head_or_worktree_line_hashes({x["path"] for x in ordered})
    for item in ordered:
        lh = item["line_sha256"]
        item["in_head_path"] = item["path"] in head_paths
        item["in_head_line"] = lh in hmap.get(item["path"], set())
        item["in_worktree_line"] = lh in wmap.get(item["path"], set())
        print(f"{item['path']}:{item['line']}: {item['rule']}")
    if args.json_out:
        out_p = pathlib.Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(ordered, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"扫描完成：去重命中 {len(ordered)} 条（未回显命中内容）", file=sys.stderr)
    return 1 if (args.fail_on_hit and ordered) else 0
if __name__ == "__main__":
    raise SystemExit(main())
