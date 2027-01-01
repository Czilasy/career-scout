"""并发竞态红测试（第 2 波 T025）。

预期当前实现 fail：
- append_log / create_analysis / create_confirmation 的 MAX(seq|version)+1 → INSERT
  在 SQLite 默认 deferred 隔离下，两并发事务都能读到同样 MAX，第二个 INSERT
  撞 UNIQUE 约束抛 IntegrityError。
- save_job / link_profile_job 的 SELECT-then-INSERT/UPDATE 在并发下可能
  重复 INSERT（save_job 有 UNIQUE(canonical_url)，link_profile_job 有
  PRIMARY KEY(profile_id, job_id)）。

第 2 波 T027-T030b 修复后这些测试应变 GREEN。
"""

from __future__ import annotations

from contextlib import closing

import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from webui.store import TaskStore


class _ConcurrentStoreFixture(unittest.TestCase):
    """共享建表 + 创建基础 profile/resume 的 fixture。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TaskStore(f"{self.tmp.name}/concurrency.db")
        self.profile = self.store.create_profile("并发测试画像")
        self.resume = self.store.save_resume(
            self.profile["id"], "storage/path.pdf", "pdf",
            "示例简历文本", "hash-conc", "path.pdf",
        )

    def tearDown(self):
        self.store._close() if hasattr(self.store, "_close") else None
        self.tmp.cleanup()


class AppendLogConcurrentTests(_ConcurrentStoreFixture):
    """T027: append_log 并发追加同一 task_id。"""

    def test_two_threads_append_100_lines_each_no_integrity_error(self):
        # 先建一个 task，append_log 需要先 get_task 通过
        import uuid as _uuid_mod
        task_id = str(_uuid_mod.uuid4())
        self.store.create_task(
            task_id=task_id,
            kind="scrape",
            params={"keyword": "Python", "city": "北京"},
            output_path="/tmp/x.json",
        )

        errors: list[Exception] = []
        barrier = threading.Barrier(2)

        def worker():
            try:
                barrier.wait()
                for i in range(100):
                    self.store.append_log(task_id, f"line-{i}")
            except Exception as exc:
                errors.append(exc)

        t1 = threading.Thread(target=worker)
        t2 = threading.Thread(target=worker)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # 当前实现会抛 sqlite3.IntegrityError（UNIQUE(task_id, seq) 撞）
        self.assertEqual(errors, [], f"append_log 并发抛错: {errors}")

        # seq 应为 1-200 全部唯一
        logs = self.store.get_logs(task_id)
        seqs = [log["seq"] for log in logs]
        self.assertEqual(len(seqs), 200, f"应得 200 条日志，实际 {len(seqs)}")
        self.assertEqual(len(set(seqs)), 200, "seq 出现重复")
        self.assertEqual(sorted(seqs), list(range(1, 201)))


class SaveJobConcurrentTests(_ConcurrentStoreFixture):
    """T030: save_job 并发 upsert 同一 canonical_url。"""

    def test_two_threads_save_same_canonical_url_only_one_row(self):
        # 多轮并发，每轮一对线程同时 save 同一 canonical_url
        # 累计 10 轮，应无 IntegrityError，且 jobs 表中该 url 只有 1 行
        canonical_url = "https://www.zhipin.com/job/1001.html"
        errors: list[Exception] = []
        lock = threading.Lock()
        NUM_ROUNDS = 10

        def worker(round_barrier: threading.Barrier, round_idx: int):
            try:
                round_barrier.wait()
                self.store.save_job(
                    canonical_url=canonical_url,
                    source_url=canonical_url,
                    title=f"Python 后端-{round_idx}",
                    company=f"公司-{threading.get_ident()}-{round_idx}",
                    salary="25-35K",
                    location="北京",
                    jd="岗位描述",
                )
            except Exception as exc:
                with lock:
                    errors.append(exc)

        for r in range(NUM_ROUNDS):
            barrier = threading.Barrier(2)
            t1 = threading.Thread(target=worker, args=(barrier, r))
            t2 = threading.Thread(target=worker, args=(barrier, r))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

        # 当前实现：两线程都 SELECT 到 existing=None，都走 INSERT，第二个撞
        # UNIQUE(canonical_url) 抛 IntegrityError
        self.assertEqual(errors, [], f"save_job 并发抛错: {errors}")

        # 应只有 1 行 jobs 记录（canonical_url 唯一）
        with self.store._connection() as conn:
            rows = conn.execute(
                "SELECT id, title, company FROM jobs WHERE canonical_url = ?",
                (canonical_url,),
            ).fetchall()
        self.assertEqual(len(rows), 1, f"应只有 1 行 jobs，实际 {len(rows)}")
        # title/company 应非空（不被空值覆盖）
        self.assertTrue(rows[0]["title"], "title 不应为空")
        self.assertTrue(rows[0]["company"], "company 不应为空")


class LinkProfileJobConcurrentTests(_ConcurrentStoreFixture):
    """T030b: link_profile_job 并发 link 同一 (profile_id, job_id)。"""

    def test_two_threads_link_same_profile_job_only_one_row(self):
        # 先建一个 job 供 link
        job = self.store.save_job(
            canonical_url="https://www.zhipin.com/job/2002.html",
            source_url="https://www.zhipin.com/job/2002.html",
            title="后端", company="公司A", salary="20K",
            location="上海", jd="jd",
        )
        run = self.store.create_search_run(
            profile_id=self.profile["id"],
            profile_snapshot={"keyword": "Python"},
            mode="list",
        )

        errors: list[Exception] = []
        barrier = threading.Barrier(2)

        def worker():
            try:
                barrier.wait()
                self.store.link_profile_job(
                    profile_id=self.profile["id"],
                    job_id=job["id"],
                    first_run_id=run["id"],
                    last_run_id=run["id"],
                )
            except Exception as exc:
                errors.append(exc)

        t1 = threading.Thread(target=worker)
        t2 = threading.Thread(target=worker)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # 当前实现可能撞 PRIMARY KEY(profile_id, job_id) 抛 IntegrityError
        self.assertEqual(errors, [], f"link_profile_job 并发抛错: {errors}")

        # 应只有 1 行 profile_jobs 记录
        with self.store._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM profile_jobs WHERE profile_id = ? AND job_id = ?",
                (self.profile["id"], job["id"]),
            ).fetchall()
        self.assertEqual(len(rows), 1, f"应只有 1 行 profile_jobs，实际 {len(rows)}")


class _WriteProbeProxyConn:
    """包装真实 sqlite3 连接：模拟 WAL 下开出来即为只读的坏连接。"""

    def __init__(self, real, *, fail_write: bool, state: dict):
        self._real = real
        self._fail_write = fail_write
        self._state = state
        self.row_factory = real.row_factory
        self.closed = False

    def execute(self, sql, *args, **kwargs):
        stripped = sql.strip().upper()
        if self._state.get("nonreadonly_probe") and stripped == "BEGIN IMMEDIATE":
            raise sqlite3.OperationalError("disk I/O error")
        if self._fail_write and (stripped == "BEGIN IMMEDIATE" or stripped.startswith("INSERT")):
            raise sqlite3.OperationalError("attempt to write a readonly database")
        return self._real.execute(sql, *args, **kwargs)

    def rollback(self):
        self._real.rollback()

    def commit(self):
        self._real.commit()

    def close(self):
        self.closed = True
        self._real.close()

    def __enter__(self):
        self._real.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._real.__exit__(exc_type, exc, tb)


class StoreWriteReadyConnectionTests(unittest.TestCase):
    """TaskStore._connection 写前就绪探测：只重开连接，绝不重跑业务代码块。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TaskStore(f"{self.tmp.name}/write_ready.db")
        with closing(sqlite3.connect(self.store.db_path)) as raw, raw:
            raw.execute("CREATE TABLE IF NOT EXISTS write_probe (v TEXT)")

    def tearDown(self):
        if hasattr(self.store, "_close"):
            self.store._close()
        self.tmp.cleanup()

    def _patch_connect(self, *, fail_count: int = 0, all_readonly: bool = False, nonreadonly_probe: bool = False):
        real_connect = self.store._connect
        state = {"fail_left": fail_count, "nonreadonly_probe": nonreadonly_probe}
        created = []

        def factory():
            fail = all_readonly or state["fail_left"] > 0
            if state["fail_left"] > 0:
                state["fail_left"] -= 1
            proxy = _WriteProbeProxyConn(real_connect(), fail_write=fail, state=state)
            created.append(proxy)
            return proxy

        patcher = mock.patch.object(self.store, "_connect", side_effect=factory)
        patcher.start()
        self.addCleanup(patcher.stop)
        return created

    def test_connection_recovers_from_transient_readonly_and_runs_body_once(self):
        created = self._patch_connect(fail_count=2)
        body_runs = []

        def caller():
            body_runs.append(1)
            with self.store._connection() as conn:
                conn.execute("INSERT INTO write_probe (v) VALUES ('ok')")

        caller()
        self.assertEqual(len(body_runs), 1, "业务代码块不得在重试中重复执行")
        self.assertEqual(len(created), 3, "前两条坏连接应被关闭重开，第 3 条成功")
        self.assertTrue(all(c.closed for c in created), "所有连接（含失败重试）都必须关闭")
        with self.store._connection() as conn:
            rows = conn.execute("SELECT v FROM write_probe").fetchall()
        self.assertEqual([r[0] for r in rows], ["ok"], "业务写入应恰好提交一次")

    def test_connection_does_not_retry_non_readonly_probe_error(self):
        created = self._patch_connect(nonreadonly_probe=True)
        with self.assertRaises(sqlite3.OperationalError) as ctx:
            with self.store._connection() as conn:
                conn.execute("INSERT INTO write_probe (v) VALUES ('no')")
        self.assertIn("disk I/O error", str(ctx.exception))
        self.assertEqual(len(created), 1, "非只读错误不得重试")

    def test_connection_exhausts_bounded_retries_and_closes_all_connections(self):
        created = self._patch_connect(all_readonly=True)
        with self.assertRaises(sqlite3.OperationalError) as ctx:
            with self.store._connection() as conn:
                conn.execute("INSERT INTO write_probe (v) VALUES ('never')")
        self.assertIn("readonly database", str(ctx.exception))
        self.assertEqual(len(created), 6, "重试必须有上限（默认最多 6 次）")
        self.assertTrue(all(c.closed for c in created), "全部失败连接必须关闭")
        with closing(sqlite3.connect(self.store.db_path)) as raw:
            cnt = raw.execute("SELECT COUNT(*) FROM write_probe").fetchone()[0]
        self.assertEqual(cnt, 0, "从未进入业务块，不得有任何写入")

    def test_connection_does_not_retry_caller_business_exception(self):
        created = self._patch_connect(fail_count=0)
        body_runs = []

        def caller():
            body_runs.append(1)
            with self.store._connection() as conn:
                conn.execute("INSERT INTO write_probe (v) VALUES ('rolled')")
                raise ValueError("caller business error")

        with self.assertRaises(ValueError):
            caller()
        self.assertEqual(body_runs, [1], "业务异常不得重跑调用方代码块")
        self.assertEqual(len(created), 1, "业务异常不得触发重连")
        with self.store._connection() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM write_probe").fetchone()[0]
        self.assertEqual(cnt, 0, "调用方抛错时事务应回滚")

    def test_real_connection_probe_keeps_commit_rollback_and_release(self):
        with self.store._connection() as conn:
            conn.execute("INSERT INTO write_probe (v) VALUES ('commit1')")
        with self.store._connection() as conn:
            again = conn.execute("SELECT COUNT(*) FROM write_probe WHERE v = 'commit1'").fetchone()[0]
        self.assertEqual(again, 1, "探测回滚后紧跟的写事务仍须正常提交")


if __name__ == "__main__":
    unittest.main()
