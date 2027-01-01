"""tools/start.bat 安全护栏与非零退出语义检查。

保留 FR-008 安全策略断言（禁对端口监听进程盲目 taskkill、只按 Career Scout 命令行匹配）。
健康检查超时路径（A-s-067）：Windows 宿主在隔离临时目录生成脚本副本（跳过宿主 CIM
`Get-NetTCPConnection` 预检段，仅隔离测试 `:wait_loop` 超时等待分支，保留 CRLF 行尾），
以真实 `cmd.exe` 子进程执行并断言超时真实进程退出码为非零（1）而非 0；stdout/stderr 落临时文件
避免孙进程继承管道句柄导致超时等待卡死。非 Windows 宿主不新增 skip 装饰器，仅校验非零退出码语义。
"""

from __future__ import annotations

import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
START_BAT = ROOT / "tools" / "start.bat"


class StartBatTests(unittest.TestCase):
    def test_script_exists(self):
        self.assertTrue(START_BAT.is_file(), "tools/start.bat 不存在")

    def test_no_blind_taskkill_of_port_listener(self):
        text = START_BAT.read_text(encoding="utf-8")
        self.assertNotIn("taskkill", text, "启动脚本不得对端口监听进程使用 taskkill")

    def test_matches_career_scout_command_line_only(self):
        text = START_BAT.read_text(encoding="utf-8")
        self.assertIn(r"webui[\\/]app\.py", text)
        self.assertIn("CareerScout", text)
        self.assertIn("Win32_Process", text)
        self.assertIn("Stop-Process", text)

    def test_waits_for_health_check_and_timeout_exit(self):
        text = START_BAT.read_text(encoding="utf-8")
        loop_tail = text[text.index("goto wait_loop"):]
        m = re.search(r"exit /b (\d+)", loop_tail)
        self.assertIsNotNone(m)
        timeout_exit_code = int(m.group(1))
        self.assertNotEqual(timeout_exit_code, 0)
        self.assertLess(text.index("exit /b", text.index("goto wait_loop")), text.index(":ready"))
        if sys.platform == "win32":
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                free_port = str(probe.getsockname()[1])
            with tempfile.TemporaryDirectory() as td:
                tools_dir = pathlib.Path(td) / "tools"
                tools_dir.mkdir()
                bat_copy = tools_dir / "start.bat"
                with open(START_BAT, encoding="utf-8", newline="") as f:
                    lines = f.readlines()
                i0 = next(i for i, l in enumerate(lines) if l.lstrip().startswith("powershell -NoProfile"))
                i1 = next(i for i in range(i0, len(lines)) if lines[i].strip() == ")") + 1
                with open(bat_copy, "w", encoding="utf-8", newline="") as f:
                    f.writelines(lines[:i0] + ["rem port check skipped in timeout smoke\r\n"] + lines[i1:])
                env = dict(os.environ)
                env["CAREER_SCOUT_PORT"] = free_port
                env["CAREER_SCOUT_WAIT_TRIES"] = "1"
                env["CAREER_SCOUT_PY"] = sys.executable
                out_log = pathlib.Path(td) / "stdout.log"
                err_log = pathlib.Path(td) / "stderr.log"
                with open(out_log, "wb") as out_f, open(err_log, "wb") as err_f:
                    proc = subprocess.run(
                        ["cmd.exe", "/c", str(bat_copy)],
                        cwd=td, env=env, stdin=subprocess.DEVNULL,
                        stdout=out_f, stderr=err_f, timeout=30,
                    )
                tail = out_log.read_bytes()[-300:].decode("utf-8", "replace")
            self.assertEqual(proc.returncode, timeout_exit_code, tail)


if __name__ == "__main__":
    unittest.main()
