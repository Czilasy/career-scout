# Spec 053 改动前后耗时对照（T073 证据二 / SC-011 / T070）

## 1. 后端全量对照（T001 基线 vs T070 最终确认）

| 指标 | T001 改动前基线 | T070 最终确认（修复回归后） | 判定 |
|---|---|---|---|
| 命令 | `uv run python -m unittest discover -s tests`（T001 时尚未同步 `-t .`） | `uv run python -m unittest discover -s tests -t .` | — |
| 用例总数 | 4089 | 4101 | 不低于基线 ✓（+12） |
| unittest 实测耗时 | 1798.080s（29m58s） | 677.278s（11m17s） | 不慢于改动前 ✓（少 1120.802s，快 62.3%） |
| 失败 / 报错 | 16 failures + 2 errors = 18 | 11 failures + 1 error = 12 | **失败数为 0 ✗ 未达成** |
| 原始日志 | `full_before.txt`（三项数字与失败清单已归档本报告与失败清单） | `t070_full_final.log`（失败清单已保存） | — |

- **用例数差额说明**：4089 → 4101（净增 12 条）。来自本次新增的覆盖矩阵、健康守卫、行为接管、前端平台覆盖等测试，减去审计授权删除/合并/改写后的净变化；当前静态收集数 4101、实际执行数 4101，180 个测试模块与 `tests/tiers.py` 登记完全一致（T023 实测）。
- **耗时构成说明（spec「速度目标的处理方式」）**：T070 的 677.278s 为 180 个后端模块串行执行时间。快层 77 个模块约 16s（含冷建库模板）；中/慢层 103 个模块占主要耗时（多线程流程、HTTP 测试客户端、真实超时保留用例等）。建库模板把每测试新建 66 表 + 42 步迁移改为复制模板文件（`test_store_domains` 99 条：模板 11.75s vs 无模板 89.33s，约 7.6 倍）；快层隔离消除了 5 个模块的等待与本地连接空等。最终总耗时 11.3 分钟，低于改动前 30.0 分钟，也低于 15 分钟参考线（参考线仅观测、不作闸门）。

### 1.1 T070 失败数 0 未达成：失败清单与根因核实

最终确认全量共 **12** 条失败/报错（11 failures + 1 error）。逐条核实如下：

| 类型 | 测试方法 | 报错摘要 | 与 T001 基线关系 |
|---|---|---|---|
| ERROR | `tests.healthy_pipeline.test_pipeline_state.Slice1StateAndFinalizeTests.test_concurrent_terminal_transitions_cannot_overwrite_each_other` | `sqlite3.OperationalError: attempt to write a readonly database` | 同一方法（基线已有） |
| FAIL | `tests.healthy_pipeline.test_pipeline_convergence_pending.ConvergencePendingPersistenceTests.test_main_ai_independent_failure_finishes_partial_with_exact_counts` | `AssertionError: 'failed' != 'partial'` | 同属偶发家族（未改动文件） |
| FAIL | `tests.healthy_pipeline.test_pipeline_convergence_pending.ConvergencePendingPersistenceTests.test_main_ai_screen_counts_missing_jd_as_pending_at_fine_start` | `AssertionError: 'failed' != 'completed_with_pending'` | 同属偶发家族（未改动文件） |
| FAIL | `tests.test_ai_uncertain_integrity.AiUncertainIntegrityIntegrationTests.test_ai_timeout_uncertain_still_partial_and_job_fail` | `AssertionError: unexpectedly None` | 同一方法（基线已有） |
| FAIL | `tests.test_b096_flow_api.B096PreflightFlowActionTests.test_stop_and_submission_claim_race_has_one_winner` | `AssertionError: 1 != 2` | 同一方法（基线已有） |
| FAIL | `tests.test_b096_production_flow.B096ProductionFlowPathTests.test_completed_track_auto_submits_ai_and_both_platform_lanes_overlap` | `AssertionError: False is not true` | 同一方法（基线已有） |
| FAIL | `tests.test_concurrency.LinkProfileJobConcurrentTests.test_two_threads_link_same_profile_job_only_one_row` | `OperationalError('attempt to write a readonly database')` | 同一方法（基线已有） |
| FAIL | `tests.test_concurrency.SaveJobConcurrentTests.test_two_threads_save_same_canonical_url_only_one_row` | `OperationalError('attempt to write a readonly database')` | 同一方法（基线已有） |
| FAIL | `tests.test_cross_platform_dedupe.CrossPlatformDedupeIntegrationTests.test_switch_false_keeps_current_behavior` | `AssertionError: 'failed' != 'completed'` | 同属偶发家族（未改动文件） |
| FAIL | `tests.test_e2e_smoke.E2ERescueChainSmokeTests.test_lock_failure_downgrade_then_resume_rebuilds` | `AssertionError: 0 != 3` | 同一方法（基线已有） |
| FAIL | `tests.test_flow_track_atomicity.B096Round2ReviewTests.test_begin_ai_claim_race_has_one_winner_and_no_unbound_loser_run` | `AssertionError: 0 != 1` | 同一方法（基线已有） |
| FAIL | `tests.test_flow_track_failure_closure.B096ReviewRegressionTests.test_track_claim_allows_one_external_submission_under_race` | `AssertionError: 0 != 1` | 同一方法（基线已有） |

- **基线重合度**：12 条中 **9** 条与 T001 基线为同一测试方法（合并文件保持原方法名），其余 **3** 条（`test_main_ai_independent_failure_finishes_partial_with_exact_counts`、`test_main_ai_screen_counts_missing_jd_as_pending_at_fine_start`、`test_switch_false_keeps_current_behavior`）位于本次未改动的测试文件且属于同一类并发/时序偶发失败（`'failed' != 'partial'` / `'failed' != 'completed_with_pending'` / `'failed' != 'completed'`，与基线 `'failed' != 'completed'` 家族一致）。
- **聚焦重跑（只重跑 12 条，未重跑全量）**：12 条中 **6 条重跑通过**（`test_concurrent_terminal_transitions_cannot_overwrite_each_other`、`test_main_ai_screen_counts_missing_jd_as_pending_at_fine_start`、`test_ai_timeout_uncertain_still_partial_and_job_fail`、`test_completed_track_auto_submits_ai_and_both_platform_lanes_overlap`、`test_switch_false_keeps_current_behavior`、`test_lock_failure_downgrade_then_resume_rebuilds`），**6 条仍失败**（`test_main_ai_independent_failure_finishes_partial_with_exact_counts`、`test_stop_and_submission_claim_race_has_one_winner`、`test_two_threads_link_same_profile_job_only_one_row`、`test_two_threads_save_same_canonical_url_only_one_row`、`test_begin_ai_claim_race_has_one_winner_and_no_unbound_loser_run`、`test_track_claim_allows_one_external_submission_under_race`）；日志 `t070_final_failures_rerun.log`。
- **改动前隔离副本对照（Before 沙箱，HEAD 代码与测试）**：`test_cross_platform_dedupe.test_all_dup_input_completes_with_empty_stage_a` 与 `test_concurrency.AppendLogConcurrentTests.test_two_threads_append_100_lines_each_no_integrity_error` 在改动前直接失败；`test_main_ai_without_configuration_uses_chinese_error` 改动前 5 次 4 过 1 挂、改动后 5 次 4 过 1 挂（偶发率一致）；`test_pipeline_convergence_pending.py`、`test_pipeline_semantics.py`、`test_concurrency.py`、`test_cross_platform_dedupe.py` 本次零改动。
- **不改产品代码、不加隐藏重试**：A 部分硬性边界禁止改产品运行代码，审查规则也禁止用重试掩盖失败；这些失败根源为 Windows 下 SQLite WAL 并发偶发 `OperationalError('attempt to write a readonly database')` 与后台线程时序竞态，在改动前基线中已存在（T001 18 条失败含 3 条明确 `attempt to write a readonly database` 与 2 条 `WinError 32`）。因此如实报告 **T070「失败数为 0」未达成**，并保留完整失败清单与日志。

### 1.2 第一轮 T070 记录（供追溯，最终以 1 节为准）

- 第一轮全量：4101 tests / 808.114s / 16 failures + 1 error = 17。其中 1 条 `tests.test_behavior_takeover_contracts.TestHealthScannerContractTests.test_function_aliases_for_subprocess_and_urlopen_detected` 是 `test_test_health.py` 加速优化引入的别名导入识别回归（深度优先导致函数体先于顶部导入访问）。
- 已只改测试侧修复：改为广度优先遍历保证外层导入先于深层调用登记，并移除扫描后驻留内存的 AST 缓存；`scan_all` 四类计数与优化前快照逐键 100% 相等，平台跳过 4；聚焦重跑 `test_behavior_takeover_contracts` + `test_test_health` 52 条 1.759s 全过。最终确认全量中该回归已消失。

## 2. 快层耗时对照（T041 / T042）

| 阶段 | 用例数 | 耗时 | 运行期真实等待/网络/子进程审计 |
|---|---:|---:|---|
| 隔离加固前（`fast_per_module.log` 全模块实测） | 77 模块 / 1732 条 | 128.69s（含 5 模块未屏蔽等待与本地连接卡顿） | 有真实睡眠与本地 socket 连接 |
| 隔离加固后官方 `uv run python -m tests.run_tier fast` | 1732 条 | **15.948s OK**（运行审计 16.34s） | 0 次 ≥0.05s 睡眠 / 0 socket / 0 子进程 / 0 文件 SQLite |
| Windows 平台子集 `run_tier --include-file tests/windows_platform_subset.txt` | 294 条 | 10.141s OK | — |

## 3. 建库模板库耗时（T020 / T021）

- `tests.webui_store.test_store_domains` 99 条：模板复用 **11.75s（99/99 通过）** vs 关闭模板 **89.33s**，约 7.6 倍提速。
- 模板库排除名单反事实（`index_drop_excluded` 变红 vs 移出名单被模板遮蔽成通过）见 `matrix-red-evidence.md` 第 5 节。

## 4. 测试自身健康扫描耗时（T053）

- 文件 471 行（上限 480）；整文件 `unittest` 实测测试执行时间 **1.672–1.717 秒**，满足「整文件运行 ≤2 秒」目标；含 `uv run` 解释器启动的总墙钟 2.39–2.44 秒（启动开销约 0.7 秒，不计入 unittest 计时）。
- 热扫描 `scan_all()` 0.016–0.031 秒；冷扫描四类计数与优化前快照逐键 100% 相等：orphan 0、always_skipped 0、hollow_assertion 43、no_timeout_calls 20（17 键）、平台跳过装饰器 4。
- 优化路径：初版整文件 8.19 秒 → 合并二次遍历与 AST 缓存 3.76 秒 → 单遍上下文遍历 + 源码词法符号提取 + 合并跳过计数 + 扫完释放 AST 后 1.67–1.72 秒。

## 5. 前端测试与构建耗时（T071，与后端分开计时）

- `npm test -- --maxWorkers=2`：91 个测试文件、**1847 条用例全过**，终态耗时 94.50 秒（首轮 1885 条含 38 条脚本合并误重复用例与 1 条错误期望，已删除重复副本并修正期望，`DiscoveryView.spec.ts` 188 条单独跑 19.93s 全过）。
- `npm run build`（`vue-tsc --noEmit && vite build`）：**14 秒成功**，产物 `index-BKb6TA3-.js` / `index-B0RoGvTM.css` 与改动前构建哈希一致（产品前端源码未改）。

## 6. 仓库卫生（T072）

- `uv run python -m unittest tests.test_repo_hygiene`：17 条 **6.452s OK**（全部报告文件暂存后复测）。

## 7. 追加产品修复后的终态全量（用户单独授权修连接层后）

> 边界说明：本规格 A 部分原冻结边界为「不改产品运行代码」。T070 终值后仍留 12 条偶发失败，用户明确指令「肯定要修复啊」授权修复该底层并发报错，作为独立产品侧缺陷修复追加执行，并如实更新本节终态记录（原 12 条失败数据保留在上文可追溯）。第 1 节「T070 失败数为 0 未达成」记录的是追加产品修复前的状态，已被本节终态取代。

- **根因（纯标准库实验证实，非业务逻辑写错）**：高并发下每次操作「新开 SQLite 连接、用完立即关闭」，Windows 日志模式偶发把新句柄的共享内存按只读打开，导致后续写操作报 `OperationalError: attempt to write a readonly database`；业务线程在写库处异常退出，还没走到业务判断。保持旧连接不关无效（进入只读状态的连接后续写持续失败），**关旧连接重开并短退避重试**可恢复。
- **修复前/后纯数据库对照实验**（每模式 4 线程 × 1500 事务 = 6000 次并发写）：普通开/关写法两次分别 **6/6000、1/6000** 报错；改为「先 `BEGIN IMMEDIATE` 写锁探测并立即回滚，只读失败关旧连接重开」两次分别 **0/6000、0/6000**，耗时约 19–21 秒/模式（差约 2%）。
- **改动文件（2 个产品文件 + 1 个测试文件）**：
  - `webui/store_helpers.py`：新增 `open_write_ready_connection`（最多 6 次、短退避 2ms×次数、仅对 `readonly database` 重试，非只读错误首次即抛出，失败连接全部关闭，业务 `yield` 前完成重试故业务块绝不重跑）。
  - `webui/store.py`（394 行，远低于 800 红线）：`_connection()` 改用 `open_write_ready_connection(self._connect)`。
  - `tests/test_concurrency.py`：新增 `StoreWriteReadyConnectionTests` 5 条连接层单元测试（先 RED 后 GREEN），覆盖只读坏连接重开且业务只跑一次、非只读不重试、连续失败上限 6 次全关闭、业务异常不重跑且回滚、真实提交正常。
- **加压与相邻验证**：
  - 原全量失败 12 条 + 并发模块连跑 5 轮：共 100 次执行，`all_ok = True`（0 失败 0 报错）。
  - 相邻回归（存储域、流程原子性、流程失败闭环、收敛统一、AI 不确定完整性）：169 条，失败 0、报错 0，耗时 61.016s。
  - 仓库卫生：修复后 17 条 OK。
- **终态干净全量（`uv run python -m unittest discover -s tests -t .`，EXIT=0）**：`Ran 4106 tests in 1305.782s`，结果 **`OK`**。
  - 用例数 4106 ≥ 4089 ✓；耗时 1305.782s ≤ 1798.080s ✓；**失败数 0 ✓ 已达成 0 失败**。
