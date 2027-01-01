# Spec 053 删除断言自证记录（T043 / T073 证据三 / SC-016）

## 0. 口径与总结果

- **存放约定**：本文件是 `DeletionRecord` 的唯一存放处（`data-model.md` 第 1 节允许「Spec 目录报告文件或 `tests/coverage_manifests/` Python 常量」二选一；清单目录不另存 `DeletionRecord` 常量，避免两处并存）。
- **验证方法**：在隔离沙箱中分别准备改动前（`git archive HEAD`）与改动后（叠加当前工作树）两份环境；对产品代码/前端源码注入故障（文件字面量或正则替换、路由早返回注入），分别用真实 `unittest` 与真实 `Vitest` 运行该审计条目关联的测试集，记录变红用例集合。每条 `delete` 条目对应一条 `DeletionRecord`，字段取自 `data-model.md` 第 5 节，并附预设编号与对比口径便于复核。
- **对比口径**：
  - `common_S`：只比较前后两次运行中都存在且未被跳过的用例集合 S；判定标准为 `red_after` 非空且 `red_before ⊆ red_after`（`shrink = red_before - red_after = []`）。共 94 条。
  - `full_run`：替代守卫用例是本次新增的行为测试（改动前环境不存在该测试）；比较改动后完整变红集合，`red_before = []`（旧环境无此替代守卫，原断言已删除）、`red_after` 非空，证明新增守卫真实接管。共 5 条（`A-s-003`、`A-s-043`、`A-s-069`、`A-s-073`、`A-s-074`）。
- **总结果**：`delete` 条目总数 **99**，已生成 DeletionRecord **99** 条（缺失 `0` 条）；全部 `verdict = safe`、`red_after` 非空、`shrink = []`。
- **按类别分布**：`behavior` 4 条、`surface` 75 条、`duplicate` 20 条（每类均远超 T043/SC-016「每类至少抽样一次」下限，实际为全量逐条验证）。
- **对照：`rewrite` 条目**：31 条 `disposition=rewrite` 条目全部完成故障注入变红验证（见第 2 节），`red_after` 均命中改写后的行为测试标题。

## 1. DeletionRecord 全量清单（99 条）

### 1.1 behavior（行为类）（4 条）

#### A-b-071

- **audit_id**: `A-b-071`
- **category**: `behavior`；**preset_id**: `fe_busy_enabled`；**compare_mode**: `common_S`（共同用例数 26）
- **original_behavior**: 前半锁 scoped CSS min-height:32px 选择器文本，后半挂载验证 busy 时按钮数/禁用/文案
- **fault_injected**: ScreenRoundActions 动作按钮 disabled 忽略 anyActionBusy()（忙态仍可点击）
- **red_before**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **red_after**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-b-074

- **audit_id**: `A-b-074`
- **category**: `behavior`；**preset_id**: `fe_autogrow_fixed`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 挂载后断言 textarea.style.height='180px'（保留）+ styles.css 含 overflow-y: hidden（删）
- **fault_injected**: useAutoGrowTextarea 把 textarea 高度写死为 10px（不再随内容高度计算）
- **red_before**（3 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows an AI-filled five-section profile after the textarea mounts`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows the profile summary and hides the textarea scrollbar`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > re-measures the profile summary when a hidden search step becomes visible`
- **red_after**（3 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows an AI-filled five-section profile after the textarea mounts`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows the profile summary and hides the textarea scrollbar`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > re-measures the profile summary when a hidden search step becomes visible`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-b-076

- **audit_id**: `A-b-076`
- **category**: `behavior`；**preset_id**: `fe_fail_notice_off`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 挂载断言 flow-failure-notice 可见文本/无 command-note 类（保留）+ 窄屏 media CSS 文本锁（删）
- **fault_injected**: DiscoveryView flow-failure-notice 的 v-if 改成恒 false（失败说明不展示）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-b-078

- **audit_id**: `A-b-078`
- **category**: `behavior`；**preset_id**: `fe_partial_notice_off`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 挂载断言 flow-round-progress-notice 内容/类（保留）+ 窄屏 media CSS 文本锁（删）
- **fault_injected**: DiscoveryView flow-round-progress-notice 的 v-if 改成恒 false（进行中说明不展示）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 04 页「本轮仍在进行」说明（046 D-08） > 一条线失败带部分岗位、另一条仍在跑时，04 页同样说明本轮仍在进行`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 04 页「本轮仍在进行」说明（046 D-08） > 领先平台已出结果、落后平台仍在跑时，04 页说明本轮仍在进行`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 04 页「本轮仍在进行」说明（046 D-08） > 一条线失败带部分岗位、另一条仍在跑时，04 页同样说明本轮仍在进行`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 04 页「本轮仍在进行」说明（046 D-08） > 领先平台已出结果、落后平台仍在跑时，04 页说明本轮仍在进行`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

### 1.2 surface（源码长相类）（75 条）

#### A-s-002

- **audit_id**: `A-s-002`
- **category**: `surface`；**preset_id**: `s_readme_ver`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: README 桌面版段落必须含指定 8 个文案词与当前版本号且无旧版本号字样
- **fault_injected**: README.md 桌面版版本号改成 v0.0.0（与项目版本不一致）
- **red_before**（1 条）: `RepoHygieneTests.test_version_consistency`
- **red_after**（1 条）: `RepoHygieneTests.test_version_consistency`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-003

- **audit_id**: `A-s-003`
- **category**: `surface`；**preset_id**: `s_resume_dep`；**compare_mode**: `full_run`（共同用例数 0）
- **original_behavior**: 已删除简历打分功能不得回流（文件不存在 + 依赖清单 + README/lock 子串）
- **fault_injected**: pyproject.toml 主依赖重新引入已删除的 pdfplumber（简历打分依赖回流）
- **red_before**（0 条）: （空集；`full_run` 口径，改动前不存在该替代守卫测试）
- **red_after**（1 条）: `ProjectScopeTests.test_resume_matching_feature_is_not_packaged`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-004

- **audit_id**: `A-s-004`
- **category**: `surface`；**preset_id**: `s_batch_cap`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: 读测试文件 __file__ 源码搜索 'output_path=None' 防未隔离输出
- **fault_injected**: detail_scrape 去掉 batch_size 1~5 上限校验（允许超大批量抓取）
- **red_before**（1 条）: `ScrapeDetailsBatchingContractTests.test_scrape_details_rejects_batch_size_above_five`
- **red_after**（1 条）: `ScrapeDetailsBatchingContractTests.test_scrape_details_rejects_batch_size_above_five`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-005

- **audit_id**: `A-s-005`
- **category**: `surface`；**preset_id**: `s_cancel_route500`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 读 useDiscovery*.ts 源文本搜取消 URL 字面量与出现次数 >=2
- **fault_injected**: /api/task/cancel/<run_id> 路由处理器直接返回 500 故障且不执行取消
- **red_before**（2 条）: `Slice7And9ApiTests.test_cancel_api_handles_live_task_before_db_row_exists`；`Slice7And9ApiTests.test_cancel_api_preserves_results`
- **red_after**（2 条）: `Slice7And9ApiTests.test_cancel_api_handles_live_task_before_db_row_exists`；`Slice7And9ApiTests.test_cancel_api_preserves_results`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-007

- **audit_id**: `A-s-007`
- **category**: `surface`；**preset_id**: `s_finalize_bad`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 用 AST 检查恢复脚本与 SC-015 指定函数在顶层定义且带 docstring
- **fault_injected**: TaskStore.finalize_run_status 把本应 paused 的结果错报为 completed
- **red_before**（2 条）: `Slice1StateAndFinalizeTests.test_finalize_status_no_unstarted_must_not_complete`；`Slice1StateAndFinalizeTests.test_systemic_block_must_pause_not_complete`
- **red_after**（2 条）: `Slice1StateAndFinalizeTests.test_finalize_status_no_unstarted_must_not_complete`；`Slice1StateAndFinalizeTests.test_systemic_block_must_pause_not_complete`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-009

- **audit_id**: `A-s-009`
- **category**: `surface`；**preset_id**: `s_line_helper_wrong`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 047 NEW_MODULES 六个新模块行数 <600（_lines 调用）
- **fault_injected**: 预检规范化函数返回错误码（破坏存活模块辅助函数行为）
- **red_before**（1 条）: `PreSplitCompatibilityTests.test_pipeline_search_helpers_remain_importable`
- **red_after**（1 条）: `PreSplitCompatibilityTests.test_pipeline_search_helpers_remain_importable`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-011

- **audit_id**: `A-s-011`
- **category**: `surface`；**preset_id**: `s_flow_pub_none`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: 搜 store_flow_state.py 含特定 import 行且不含 'def cancel_task_atomic'
- **fault_injected**: flow_service.public_flow_message 公开导出被置为 None（不可调用）
- **red_before**（1 条）: `PreSplitCompatibilityTests.test_flow_service_public_exports_survive`
- **red_after**（1 条）: `PreSplitCompatibilityTests.test_flow_service_public_exports_survive`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-012

- **audit_id**: `A-s-012`
- **category**: `surface`；**preset_id**: `s_flow_pub_none`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: 搜 flow_service.py / flow_submission_service.py 的 def/from import 与私有函数名子串
- **fault_injected**: flow_service.public_flow_message 公开导出被置为 None（不可调用）
- **red_before**（1 条）: `PreSplitCompatibilityTests.test_flow_service_public_exports_survive`
- **red_after**（1 条）: `PreSplitCompatibilityTests.test_flow_service_public_exports_survive`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-016

- **audit_id**: `A-s-016`
- **category**: `surface`；**preset_id**: `s_exec_reg_none`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: DiscoveryView.vue 源码含 4 个 data-testid 字面量与 2 个组件标签字符串
- **fault_injected**: exec_search_api.register_exec_search_routes 公开入口被置为 None
- **red_before**（1 条）: `SplitCompatibilityTests.test_search_route_facade_keeps_registration_entrypoint`
- **red_after**（1 条）: `SplitCompatibilityTests.test_search_route_facade_keeps_registration_entrypoint`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-021

- **audit_id**: `A-s-021`
- **category**: `surface`；**preset_id**: `s_exec_http_400`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: glob 目录断言 task_continue_*.py 拆分文件个数 >=3
- **fault_injected**: /api/execute-search 路由处理器开头直接返回 400 错误
- **red_before**（2 条）: `B096FlowRouteBoundaryHttpTests.test_execute_search_flow_http_uses_injected_submission_coordinator`；`B096FlowRouteBoundaryHttpTests.test_execute_search_submit_failure_reports_atomic_compensation_error`
- **red_after**（2 条）: `B096FlowRouteBoundaryHttpTests.test_execute_search_flow_http_uses_injected_submission_coordinator`；`B096FlowRouteBoundaryHttpTests.test_execute_search_submit_failure_reports_atomic_compensation_error`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-022

- **audit_id**: `A-s-022`
- **category**: `surface`；**preset_id**: `s_continue_http_409`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: 用 ast.parse 源码 @route 装饰器字符串断言 continue/pause/cancel/finish 路由存在
- **fault_injected**: /api/task/continue/<run_id> 路由处理器开头直接返回 409 拒绝
- **red_before**（3 条）: `ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_recrawl`；`ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_scrape`；`ResumeContinueApiTests.test_ai_kind_with_scrape_stage_keeps_ai_continue_order`
- **red_after**（3 条）: `ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_recrawl`；`ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_scrape`；`ResumeContinueApiTests.test_ai_kind_with_scrape_stage_keeps_ai_continue_order`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-024

- **audit_id**: `A-s-024`
- **category**: `surface`；**preset_id**: `s_robin_hash`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: getsource 搜 robin 模块源码不含平台字面量比较（同方法已有行为断言）
- **fault_injected**: account_round_robin._recompute_input_hash 绕过平台适配器直接返回固定错哈希
- **red_before**（1 条）: `PlatformInputHashAdapterTests.test_scheduler_delegates_to_public_adapter_without_private_platform_branch`
- **red_after**（1 条）: `PlatformInputHashAdapterTests.test_scheduler_delegates_to_public_adapter_without_private_platform_branch`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-025

- **audit_id**: `A-s-025`
- **category**: `surface`；**preset_id**: `s_robin_alloc`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: getsource 搜 'detail_robin.allocate' 证明 R2 配额预留接线
- **fault_injected**: plan_round_robin 配额切分返回空切片，且 DetailRobin.allocate 抛故障
- **red_before**（1 条）: `PlanRoundRobinTests.test_basic_split_follows_check_order`
- **red_after**（1 条）: `PlanRoundRobinTests.test_basic_split_follows_check_order`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-026

- **audit_id**: `A-s-026`
- **category**: `surface`；**preset_id**: `s_robin_alloc`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: getsource 搜 'make_list_robin' 证明 R1 列表 robin 接线
- **fault_injected**: plan_round_robin 配额切分返回空切片，且 DetailRobin.allocate 抛故障
- **red_before**（1 条）: `PlanRoundRobinTests.test_basic_split_follows_check_order`
- **red_after**（1 条）: `PlanRoundRobinTests.test_basic_split_follows_check_order`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-030

- **audit_id**: `A-s-030`
- **category**: `surface`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: webui/runners/pipeline_task.py 行数 <600
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-031

- **audit_id**: `A-s-031`
- **category**: `surface`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: ParallelPlatformProgress.vue 源码含 import 且不含数字 35/65/100 及两列 grid 样式
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-032

- **audit_id**: `A-s-032`
- **category**: `surface`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: 读 ParallelPlatformProgress.vue 源码搜 import/标签拼写、裸 button 与状态字面量
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-034

- **audit_id**: `A-s-034`
- **category**: `surface`；**preset_id**: `fe_busy_enabled`；**compare_mode**: `common_S`（共同用例数 26）
- **original_behavior**: 全 src 扫描 'class="screen-round-actions"' 与 '.screen-round-actions {' 唯一归属及标签存在
- **fault_injected**: ScreenRoundActions 动作按钮 disabled 忽略 anyActionBusy()（忙态仍可点击）
- **red_before**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **red_after**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-035

- **audit_id**: `A-s-035`
- **category**: `surface`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 扫描前端源码不得出现 'platformConfirmed' 或界面文案字面量 '我已确认'
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-037

- **audit_id**: `A-s-037`
- **category**: `surface`；**preset_id**: `s_exec_http_400`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 读 6 个前后端源码文件断言 SC-010 函数定义、import 行、路由装饰器与调用字符串
- **fault_injected**: /api/execute-search 路由处理器开头直接返回 400 错误
- **red_before**（2 条）: `B096FlowRouteBoundaryHttpTests.test_execute_search_flow_http_uses_injected_submission_coordinator`；`B096FlowRouteBoundaryHttpTests.test_execute_search_submit_failure_reports_atomic_compensation_error`
- **red_after**（2 条）: `B096FlowRouteBoundaryHttpTests.test_execute_search_flow_http_uses_injected_submission_coordinator`；`B096FlowRouteBoundaryHttpTests.test_execute_search_submit_failure_reports_atomic_compensation_error`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-041

- **audit_id**: `A-s-041`
- **category**: `surface`；**preset_id**: `s_job_prompt_hdr`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: 读 job_summary.py 源码禁止含 pdfplumber/parse_resume/score_resume/--resume 子串
- **fault_injected**: job_summary.build_prompt 生成的提示词去掉「岗位市场摘要」段标题（聚合上下文结构损坏）
- **red_before**（1 条）: `JobSummaryTests.test_build_prompt_uses_aggregate_context_without_scores`
- **red_after**（1 条）: `JobSummaryTests.test_build_prompt_uses_aggregate_context_without_scores`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-043

- **audit_id**: `A-s-043`
- **category**: `surface`；**preset_id**: `s_job_entrypt`；**compare_mode**: `full_run`（共同用例数 0）
- **original_behavior**: README.md 必须含 job_summary.py 与「提示词」文案字样
- **fault_injected**: pyproject.toml 改掉 career-summary 命令入口名（打包入口契约破坏）
- **red_before**（0 条）: （空集；`full_run` 口径，改动前不存在该替代守卫测试）
- **red_after**（1 条）: `JobSummaryTests.test_summary_script_is_packaged`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-046

- **audit_id**: `A-s-046`
- **category**: `surface`；**preset_id**: `s_ci_test_off`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: release-template.md 必须包含 6 个指定中文章节标题词
- **fault_injected**: ci.yml 把所有 npm test 调用改成不存在的脚本名（CI 不再跑前端测试）
- **red_before**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **red_after**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-047

- **audit_id**: `A-s-047`
- **category**: `surface`；**preset_id**: `s_ci_test_off`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: packaging/README.md 必须含字符串 .github/release-template.md
- **fault_injected**: ci.yml 把所有 npm test 调用改成不存在的脚本名（CI 不再跑前端测试）
- **red_before**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **red_after**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-049

- **audit_id**: `A-s-049`
- **category**: `surface`；**preset_id**: `s_ci_test_off`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: CONTRIBUTING.md 必须含 'ci.yml' 与中文 '阻断合并' 字样
- **fault_injected**: ci.yml 把所有 npm test 调用改成不存在的脚本名（CI 不再跑前端测试）
- **red_before**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **red_after**（1 条）: `ReleaseAssetTests.test_ci_runs_backend_and_frontend_tests`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-064

- **audit_id**: `A-s-064`
- **category**: `surface`；**preset_id**: `s_audit_silent`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: test_cleanup_audit_write_failure... 中 L129-131 读源码搜 except 正则与日志字符串
- **fault_injected**: browser cleanup 审计写失败被静默吞掉（不写 WARNING 日志）
- **red_before**（1 条）: `ResumeIdentityTests.test_cleanup_audit_write_failure_is_logged_and_not_silent`
- **red_after**（1 条）: `ResumeIdentityTests.test_cleanup_audit_write_failure_is_logged_and_not_silent`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-068

- **audit_id**: `A-s-068`
- **category**: `surface`；**preset_id**: `s_bat_taskkill`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: start.bat 端口被无关程序占用时须含「其它程序占用」「未关闭任何进程」文案
- **fault_injected**: start.bat 追加 taskkill /F 强杀进程行（端口占用安全约束被破坏）
- **red_before**（1 条）: `StartBatTests.test_no_blind_taskkill_of_port_listener`
- **red_after**（1 条）: `StartBatTests.test_no_blind_taskkill_of_port_listener`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-069

- **audit_id**: `A-s-069`
- **category**: `surface`；**preset_id**: `fe_dialog_esc`；**compare_mode**: `full_run`（共同用例数 0）
- **original_behavior**: 遍历所有 .vue 源文件正则抽 <button> 标签断言含 'type=' 子串
- **fault_injected**: BaseDialog 键盘处理不再响应 Escape 键关闭弹窗
- **red_before**（0 条）: （空集；`full_run` 口径，改动前不存在该替代守卫测试）
- **red_after**（1 条）: `src/components/__tests__/BaseDialog.spec.ts::BaseDialog modal and keyboard behavior (Spec 053) > renders role=dialog with aria-modal only while open and emits close from close button and Escape`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-071

- **audit_id**: `A-s-071`
- **category**: `surface`；**preset_id**: `fe_ai_settings_btn`；**compare_mode**: `common_S`（共同用例数 5）
- **original_behavior**: AI 设置窄屏可达：源码搜 data-testid 与 720px 媒体查询、精确 px 宽度
- **fault_injected**: AiSettingsDialog 拉取可用模型按钮移除 @click=fetchModels（点击不触发拉取）
- **red_before**（2 条）: `src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > falls back to pure Chinese when model fetching has no user_message`；`src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > shows backend Chinese message when model fetching fails`
- **red_after**（2 条）: `src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > falls back to pure Chinese when model fetching has no user_message`；`src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > shows backend Chinese message when model fetching fails`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-072

- **audit_id**: `A-s-072`
- **category**: `surface`；**preset_id**: `fe_reminder_hide`；**compare_mode**: `common_S`（共同用例数 17）
- **original_behavior**: 收藏抽屉窄屏样式：源码搜 class 拼写、position:fixed、380px 宽度与 display:contents
- **fault_injected**: ReminderDrawer 提醒列表容器 v-if 改成恒 false（提醒条目不再渲染）
- **red_before**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **red_after**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-073

- **audit_id**: `A-s-073`
- **category**: `surface`；**preset_id**: `fe_dialog_esc`；**compare_mode**: `full_run`（共同用例数 0）
- **original_behavior**: CSS 触控目标尺寸锁：min-height:44px、outline:3px 与像素正则
- **fault_injected**: BaseDialog 键盘处理不再响应 Escape 键关闭弹窗
- **red_before**（0 条）: （空集；`full_run` 口径，改动前不存在该替代守卫测试）
- **red_after**（1 条）: `src/components/__tests__/BaseDialog.spec.ts::BaseDialog modal and keyboard behavior (Spec 053) > renders role=dialog with aria-modal only while open and emits close from close button and Escape`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-074

- **audit_id**: `A-s-074`
- **category**: `surface`；**preset_id**: `fe_dialog_esc`；**compare_mode**: `full_run`（共同用例数 0）
- **original_behavior**: 四段窄屏/动效 CSS 源码检查（inset:0、320px、grid 列数、44px 高、font-size:0、reduced-motion 媒体串）
- **fault_injected**: BaseDialog 键盘处理不再响应 Escape 键关闭弹窗
- **red_before**（0 条）: （空集；`full_run` 口径，改动前不存在该替代守卫测试）
- **red_after**（1 条）: `src/components/__tests__/BaseDialog.spec.ts::BaseDialog modal and keyboard behavior (Spec 053) > renders role=dialog with aria-modal only while open and emits close from close button and Escape`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-079

- **audit_id**: `A-s-079`
- **category**: `surface`；**preset_id**: `fe_ai_settings_btn`；**compare_mode**: `common_S`（共同用例数 5）
- **original_behavior**: AiSettingsDialog 源码同时含 aria-label、title 与内文「拉取模型」三重文案字面量
- **fault_injected**: AiSettingsDialog 拉取可用模型按钮移除 @click=fetchModels（点击不触发拉取）
- **red_before**（2 条）: `src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > falls back to pure Chinese when model fetching has no user_message`；`src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > shows backend Chinese message when model fetching fails`
- **red_after**（2 条）: `src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > falls back to pure Chinese when model fetching has no user_message`；`src/components/__tests__/AiSettingsDialog.spec.ts::AiSettingsDialog failure messages > shows backend Chinese message when model fetching fails`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-083

- **audit_id**: `A-s-083`
- **category**: `surface`；**preset_id**: `s_zh_schema_order`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: ZHITONG_FILES 及 zhitong/source.py 行数 <=600（L95 与 L98 两处 read_text）
- **fault_injected**: zhilian 筛选字段定义顺序交换 salary 与 experience（破坏平台字段黄金契约）
- **red_before**（1 条）: `BossZhilianGoldenEquivalenceTest.test_filter_schema_golden`
- **red_after**（1 条）: `BossZhilianGoldenEquivalenceTest.test_filter_schema_golden`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-085

- **audit_id**: `A-s-085`
- **category**: `surface`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: git show 基线提交 DiscoveryView.vue 行数作为上限卡当前文件行数不增长
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-089

- **audit_id**: `A-s-089`
- **category**: `surface`；**preset_id**: `fe_stage_label_empty`；**compare_mode**: `common_S`（共同用例数 63）
- **original_behavior**: 4 个消费者必须 import TRACK_PROBLEM_STATUSES/TRACK_STOPPED_STATUSES 且不出现内联三状态数组
- **fault_injected**: discovery.stageStatusLabel 对非空状态一律返回空字符串（状态文案丢失）
- **red_before**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **red_after**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-090

- **audit_id**: `A-s-090`
- **category**: `surface`；**preset_id**: `fe_stage_label_empty`；**compare_mode**: `common_S`（共同用例数 63）
- **original_behavior**: useDiscoveryFlowPresentation.ts 不含 TRACK_FAILURE_STATUSES 且含 TRACK_STOPPED_STATUSES.includes
- **fault_injected**: discovery.stageStatusLabel 对非空状态一律返回空字符串（状态文案丢失）
- **red_before**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **red_after**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-091

- **audit_id**: `A-s-091`
- **category**: `surface`；**preset_id**: `fe_stage_label_empty`；**compare_mode**: `common_S`（共同用例数 63）
- **original_behavior**: FlowProgressItem 接口文本切片不含两字段且 TaskProgress.vue 文本含 stageStatusLabel
- **fault_injected**: discovery.stageStatusLabel 对非空状态一律返回空字符串（状态文案丢失）
- **red_before**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **red_after**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-093

- **audit_id**: `A-s-093`
- **category**: `surface`；**preset_id**: `fe_badge_ink_empty`；**compare_mode**: `common_S`（共同用例数 10）
- **original_behavior**: styles.css 与 JobWorkspace.vue 不含两个具体 data-platform 选择器子串
- **fault_injected**: platformRegistry.PLATFORM_BADGE_STYLES 把所有徽章 ink 颜色置为空串
- **red_before**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **red_after**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-095

- **audit_id**: `A-s-095`
- **category**: `surface`；**preset_id**: `fe_badge_ink_empty`；**compare_mode**: `common_S`（共同用例数 10）
- **original_behavior**: theme.css 含 .ai-insight[data-platform=...] 与 .jd-content[data-platform=...] 选择器
- **fault_injected**: platformRegistry.PLATFORM_BADGE_STYLES 把所有徽章 ink 颜色置为空串
- **red_before**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **red_after**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-096

- **audit_id**: `A-s-096`
- **category**: `surface`；**preset_id**: `fe_badge_ink_empty`；**compare_mode**: `common_S`（共同用例数 10）
- **original_behavior**: styles.css 含 .ai-insight 与 --divider-accent: var(--boss-accent)，theme.css 无 boss 覆盖选择器
- **fault_injected**: platformRegistry.PLATFORM_BADGE_STYLES 把所有徽章 ink 颜色置为空串
- **red_before**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **red_after**（4 条）: `src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for boss`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for qiancheng`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhilian`；`src/__tests__/platformVisualCoverage.spec.ts::platform visual coverage > registers a badge style for zhitong`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-097

- **audit_id**: `A-s-097`
- **category**: `surface`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: ParallelPlatformProgress.vue 源码含 emit 语句与 TRACK_ACTION_OPERATIONS 且不含四个死 kind 字符串
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-098

- **audit_id**: `A-s-098`
- **category**: `surface`；**preset_id**: `fe_accounts_one`；**compare_mode**: `common_S`（共同用例数 38）
- **original_behavior**: 解析 AccountPoolSheet.vue 源码断言 grid-template-columns 为 2 轨且 trackMinimum<=140
- **fault_injected**: AccountPoolSheet 账号卡片 v-for 只渲染第一个账号（后续账号不显示）
- **red_before**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **red_after**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-099

- **audit_id**: `A-s-099`
- **category**: `surface`；**preset_id**: `fe_accounts_one`；**compare_mode**: `common_S`（共同用例数 38）
- **original_behavior**: 锁窄屏媒体查询内 grid-template-columns、grid-column: 1 / -1、display: none 等 CSS 文本
- **fault_injected**: AccountPoolSheet 账号卡片 v-for 只渲染第一个账号（后续账号不显示）
- **red_before**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **red_after**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-100

- **audit_id**: `A-s-100`
- **category**: `surface`；**preset_id**: `fe_accounts_one`；**compare_mode**: `common_S`（共同用例数 38）
- **original_behavior**: 锁 flex-wrap: wrap、flex: 0 0 auto、min-width: 0 与 text-overflow: ellipsis CSS 文本
- **fault_injected**: AccountPoolSheet 账号卡片 v-for 只渲染第一个账号（后续账号不显示）
- **red_before**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **red_after**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-101

- **audit_id**: `A-s-101`
- **category**: `surface`；**preset_id**: `fe_accounts_one`；**compare_mode**: `common_S`（共同用例数 38）
- **original_behavior**: 锁 span:last-child display:none、窄屏 2 轨 auto 与宽屏 5 轨变量 CSS 文本
- **fault_injected**: AccountPoolSheet 账号卡片 v-for 只渲染第一个账号（后续账号不显示）
- **red_before**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **red_after**（15 条）: `src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 窄屏账号行布局（SPEC 046 第五轮） > 窄屏只改样式：两个徽章并存时动作按钮与可访问名各自仍在`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 动作按钮的可访问名并进了本行账号的显示名`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 勾选与配额输入的可访问名同样带账号身份，且包住界面可见文字`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::AccountPoolSheet 行内操作可访问名（SPEC 046 第五轮） > 多账号时同组可访问名两两不同，动作语义与点击请求不变`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > enables every account and platform while a paused task is active`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > keeps open and manage disabled while running or queued`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog > labels the current account row and leaves the other rows without the label`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > puts a reselected account at the end of the checkbox order`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > renders every account with default pool selection and quota`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > shows rate-limited badge when account.rate_limited is true`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog role assignment (B073) > toggles pool selected via PUT /pool`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 切换账号后当前账号标识跟着走`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 未登记平台按唯一权威显示其它平台，不显示空白也不默认成智联`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 标出当前账号那一行，且不改任何动作语义`；`src/components/__tests__/BrowserAccountsDialog.spec.ts::BrowserAccountsDialog 当前账号标识（SPEC 046 第五轮） > 限流账号同时是当前账号时两个标识并排、账号名仍在`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-102

- **audit_id**: `A-s-102`
- **category**: `surface`；**preset_id**: `fe_island_layout`；**compare_mode**: `common_S`（共同用例数 67）
- **original_behavior**: 锁 is.island-content-frame 类名、ISLAND_EFFECT_BLEED=4 常量与 overflow/clip-path CSS 文本
- **fault_injected**: DynamicIsland 打断车道 Motion 去掉 layout='position' 布局补偿 prop
- **red_before**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`
- **red_after**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-103

- **audit_id**: `A-s-103`
- **category**: `surface`；**preset_id**: `fe_island_layout`；**compare_mode**: `common_S`（共同用例数 67）
- **original_behavior**: 锁 .island-carousel-track 含 align-items: flex-start 不含 center
- **fault_injected**: DynamicIsland 打断车道 Motion 去掉 layout='position' 布局补偿 prop
- **red_before**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`
- **red_after**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-104

- **audit_id**: `A-s-104`
- **category**: `surface`；**preset_id**: `fe_island_phase_cls`；**compare_mode**: `common_S`（共同用例数 67）
- **original_behavior**: 挂载断言 phase-analyzing 类存在 + 源码比对四状态 background 色号字符串互不相同
- **fault_injected**: DynamicIsland 分析中呼吸灯去掉 phase-analyzing 类名
- **red_before**（2 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：减少动态模式下状态点仍靠静态颜色可见`；`src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：分析中状态点有静态可见颜色，且与抓取/JD/精筛可区分`
- **red_after**（2 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：减少动态模式下状态点仍靠静态颜色可见`；`src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：分析中状态点有静态可见颜色，且与抓取/JD/精筛可区分`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-105

- **audit_id**: `A-s-105`
- **category**: `surface`；**preset_id**: `fe_island_phase_cls`；**compare_mode**: `common_S`（共同用例数 67）
- **original_behavior**: 挂载断言 reduce-motion 下 phase-analyzing 类存在 + 源码查媒体查询块无 display:none 且含 background
- **fault_injected**: DynamicIsland 分析中呼吸灯去掉 phase-analyzing 类名
- **red_before**（2 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：减少动态模式下状态点仍靠静态颜色可见`；`src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：分析中状态点有静态可见颜色，且与抓取/JD/精筛可区分`
- **red_after**（2 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：减少动态模式下状态点仍靠静态颜色可见`；`src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > B099：分析中状态点有静态可见颜色，且与抓取/JD/精筛可区分`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-106

- **audit_id**: `A-s-106`
- **category**: `surface`；**preset_id**: `fe_hist_pop_tab`；**compare_mode**: `common_S`（共同用例数 6）
- **original_behavior**: 挂载断言 tabindex=0 与 bridge 存在 + 锁 8px bridge/popover CSS 与无 @blur 字符串
- **fault_injected**: HistoryRoundProfile 浮层 body 的 tabindex='0' 删除（键盘不可聚焦到浮层）
- **red_before**（1 条）: `src/components/__tests__/HistoryRoundProfile.spec.ts::HistoryRoundProfile hover and focus continuity > keeps the focusable scrollable popover and 8px bridge structure`
- **red_after**（1 条）: `src/components/__tests__/HistoryRoundProfile.spec.ts::HistoryRoundProfile hover and focus continuity > keeps the focusable scrollable popover and 8px bridge structure`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-107

- **audit_id**: `A-s-107`
- **category**: `surface`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: 挂载验证动作条在卡内 + 源码 indexOf 比对 <ScreenRoundActions 位于 <TaskProgress> 标签内
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-108

- **audit_id**: `A-s-108`
- **category**: `surface`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: 源码正则锁 import 路径、defineEmits/emit 文本、无 <button 与状态字符串 + 挂载组件数断言
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-109

- **audit_id**: `A-s-109`
- **category**: `surface`；**preset_id**: `fe_stage_label_empty`；**compare_mode**: `common_S`（共同用例数 63）
- **original_behavior**: 读 4 个文件正则匹配 STAGE_IN_FLIGHT_STATUSES 等常量声明/import/出现次数
- **fault_injected**: discovery.stageStatusLabel 对非空状态一律返回空字符串（状态文案丢失）
- **red_before**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **red_after**（11 条）: `src/__tests__/discovery.spec.ts::flow envelope status copy > maps the interrupted envelope to the same 已中断 wording as the stage cards`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value cancelled`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value done`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value empty`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value failed`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value interrupted`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value paused`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value queued`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value running`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value stopped`；`src/__tests__/discovery.spec.ts::flow envelope status copy > never echoes the machine value unknown`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-110

- **audit_id**: `A-s-110`
- **category**: `surface`；**preset_id**: `fe_reminder_hide`；**compare_mode**: `common_S`（共同用例数 17）
- **original_behavior**: 锁 <style scoped>、max-width:720px 媒体查询与 width:min(380px, calc(100vw - 32px)) CSS 文本
- **fault_injected**: ReminderDrawer 提醒列表容器 v-if 改成恒 false（提醒条目不再渲染）
- **red_before**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **red_after**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-111

- **audit_id**: `A-s-111`
- **category**: `surface`；**preset_id**: `fe_reminder_hide`；**compare_mode**: `common_S`（共同用例数 17）
- **original_behavior**: 锁 min-height: 44px 与 flex-wrap: wrap CSS 文本
- **fault_injected**: ReminderDrawer 提醒列表容器 v-if 改成恒 false（提醒条目不再渲染）
- **red_before**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **red_after**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-112

- **audit_id**: `A-s-112`
- **category**: `surface`；**preset_id**: `fe_reminder_hide`；**compare_mode**: `common_S`（共同用例数 17）
- **original_behavior**: 锁 overflow-y:auto/overflow-x:hidden/overflow-wrap:anywhere/calc(100vw - 32px) CSS 文本
- **fault_injected**: ReminderDrawer 提醒列表容器 v-if 改成恒 false（提醒条目不再渲染）
- **red_before**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **red_after**（15 条）: `src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > empty：显示“当前没有需要跟进的岗位”，不暗示查看已清除`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > error：显示真实失败文案与重试按钮，重试成功后恢复 populated`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > populated：真实 total、最长未活动优先按服务端顺序渲染、不发 platform 参数`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > total 超过 100 时：显示真实 total、渲染服务端返回的最多 100 条并给出上限说明`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 有旧数据时刷新失败：保留旧数据并标记，重试成功后清除旧数据标记`；`src/components/__tests__/ReminderDrawer.spec.ts::T046 抽屉状态：loading/error/empty/populated/旧数据保留/重试 > 每项显示岗位名/公司/薪资/地点/来源标签/未活动天数；可空字段缺失时不渲染`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间动作完成：仍发出 jobFeedbackChanged，重新打开后按钮不残留禁用锁`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 关闭抽屉期间建议完成：重新打开后不残留 loading，建议可再次请求`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 操作失败：保留原项、显示真实 API 文案、按钮恢复可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T050 快捷动作：逐项 busy、服务端刷新决定去留、失败保留 > 进行中只锁目标项的动作按钮；其它项与建议按钮可用；不提前本地删除`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > advice loading 只出现在该项建议区，且不锁住跟进/荒废按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T051 按需建议：逐项 loading、来源标签、不改变岗位状态 > 规则兜底建议显示“规则”来源；advice 失败显示真实错误且不影响动作按钮`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=false：跳转禁用并给出可理解状态；跟进/荒废/建议仍可用`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 且链接通过平台复验：渲染校验后的 href（智联剥离 query/fragment）`；`src/components/__tests__/ReminderDrawer.spec.ts::T052 跳转安全：can_open 与所属平台 URL 复验 > can_open=true 但链接不属于所属平台：前端复验禁用跳转，不拼裸平台 ID`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-113

- **audit_id**: `A-s-113`
- **category**: `surface`；**preset_id**: `fe_hist_wrong_run`；**compare_mode**: `common_S`（共同用例数 42）
- **original_behavior**: 源码正则提取 :hover 规则含 border-color: var(--brand-edge)
- **fault_injected**: ResultHistoryDrawer 点击历史轮 emit open-round 传固定错误 run_id
- **red_before**（2 条）: `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > emits open-round on row click`；`src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > 抽屉顶部 BOSS / 智联页签保持原样：单平台打开仍发 open-round，单轨删除保留`
- **red_after**（2 条）: `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > emits open-round on row click`；`src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > 抽屉顶部 BOSS / 智联页签保持原样：单平台打开仍发 open-round，单轨删除保留`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-114

- **audit_id**: `A-s-114`
- **category**: `surface`；**preset_id**: `fe_hist_wrong_run`；**compare_mode**: `common_S`（共同用例数 42）
- **original_behavior**: 锁 .history-round-row:focus-visible CSS 规则含 outline
- **fault_injected**: ResultHistoryDrawer 点击历史轮 emit open-round 传固定错误 run_id
- **red_before**（2 条）: `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > emits open-round on row click`；`src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > 抽屉顶部 BOSS / 智联页签保持原样：单平台打开仍发 open-round，单轨删除保留`
- **red_after**（2 条）: `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > emits open-round on row click`；`src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > 抽屉顶部 BOSS / 智联页签保持原样：单平台打开仍发 open-round，单轨删除保留`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-115

- **audit_id**: `A-s-115`
- **category**: `surface`；**preset_id**: `fe_busy_enabled`；**compare_mode**: `common_S`（共同用例数 26）
- **original_behavior**: 读 styles.css 锁 one-click-cta/局部选择器/button.button 的 min-height 44px/32px 数值
- **fault_injected**: ScreenRoundActions 动作按钮 disabled 忽略 anyActionBusy()（忙态仍可点击）
- **red_before**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **red_after**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-118

- **audit_id**: `A-s-118`
- **category**: `surface`；**preset_id**: `fe_scraped_only_lost`；**compare_mode**: `common_S`（共同用例数 65）
- **original_behavior**: 锁 useDiscoveryResults/useDiscoveryTasks 中 result_status 赋值正则与源码包含字符串
- **fault_injected**: useDiscoveryResults 识别 scraped_only 的条件改成永不命中（已抓未筛状态丢失）
- **red_before**（3 条）: `src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults Flow export and result sources > 混合轨保持四类分桶并拆出未筛重抓计数，全轨未筛才走单一待筛选`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > does not let background loadLatestResult overwrite history round status while historyMode is on`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > still shows single 待筛选 bucket for a genuine non-history scraped_only scene when stage is empty`
- **red_after**（3 条）: `src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults Flow export and result sources > 混合轨保持四类分桶并拆出未筛重抓计数，全轨未筛才走单一待筛选`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > does not let background loadLatestResult overwrite history round status while historyMode is on`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > still shows single 待筛选 bucket for a genuine non-history scraped_only scene when stage is empty`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-119

- **audit_id**: `A-s-119`
- **category**: `surface`；**preset_id**: `fe_scraped_only_lost`；**compare_mode**: `common_S`（共同用例数 65）
- **original_behavior**: 锁两文件含 result_status === scraped_only 字面量且不含若干否定正则
- **fault_injected**: useDiscoveryResults 识别 scraped_only 的条件改成永不命中（已抓未筛状态丢失）
- **red_before**（3 条）: `src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults Flow export and result sources > 混合轨保持四类分桶并拆出未筛重抓计数，全轨未筛才走单一待筛选`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > does not let background loadLatestResult overwrite history round status while historyMode is on`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > still shows single 待筛选 bucket for a genuine non-history scraped_only scene when stage is empty`
- **red_after**（3 条）: `src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults Flow export and result sources > 混合轨保持四类分桶并拆出未筛重抓计数，全轨未筛才走单一待筛选`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > does not let background loadLatestResult overwrite history round status while historyMode is on`；`src/composables/__tests__/useDiscoveryResults.spec.ts::useDiscoveryResults latest platform identity > still shows single 待筛选 bucket for a genuine non-history scraped_only scene when stage is empty`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-120

- **audit_id**: `A-s-120`
- **category**: `surface`；**preset_id**: `fe_island_capsule_guard`；**compare_mode**: `common_S`（共同用例数 41）
- **original_behavior**: 源码正则禁 useRouter/router.push/activeStep 赋值并锁 handleIslandNavigate 函数体字符串
- **fault_injected**: useIslandNotices 胶囊状态 watch 回调恒走早退分支（capsule 状态变化被忽略）
- **red_before**（26 条）: `src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 049 修复18: createNotice 统一工厂补齐 kind/target/round，pushNotice 与 sinkInterrupt 同口径`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 可恢复暂停：行标题仍说已暂停，不被中断口径带跑`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：用户主动暂停的轮次，行标题仍说已暂停`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：胶囊判定为服务重启打断时，行标题跟着说已中断`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 被打断的暂停通道：行标题说已中断，与 detail 不打架`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 037: 进入 running 不再清空通知池（终态历史保留，live state 由 carousel 派生）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 049 修复15: 降级结论与未筛降级时面板 completed 详情与共享结论文案同源，正常完成与正常未筛不变`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > history 之后回到真实运行轮：running 清池后完成仍正常派生`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > historyMode=true 且 scope=platform 时不派生状态跃迁，historyMode=false 后恢复`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markAllRead 后同 kind 内容更新仍重新计未读（新 id）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markRead / markAllRead：会话级已读，不影响通知存在`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markReadBatch：只把集合内 id 标已读，其余保持未读（复审二 N2/三轮）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > reset()：清空通知 + 重置 prev（profile 切换语义）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > running → completed：派生 completed 通知（read:true，P2-1 裁决），detail 含匹配/待确认`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > scraped 阶段 detail 写作「待筛选 N」`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/error：派生错误通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/paused：派生暂停通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 仅非 idle→idle 跃迁清池，连续 idle→idle 重算不清池不丢未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 同 kind 替换：连续两次 →error 只产生一条 error 通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 多类并存：completed + error + paused 同时出现在池中`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 离开 attention 再进同 kind 同文案重置未读，持续 attention 不重复刷未读且旧行不删`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 进入 idle 清空通知池（任务被重置）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 重复事件（内容不变）不把已读通知复活成未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 开始新一轮：上一轮的中断行与 attention 行都撤销`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 撤销只按轮次归属：上一轮的完成历史行不属于告警族，不得被整池清掉`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 没有轮次身份时不误撤（未登记归属的行保持既有行为）`
- **red_after**（26 条）: `src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 049 修复18: createNotice 统一工厂补齐 kind/target/round，pushNotice 与 sinkInterrupt 同口径`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 可恢复暂停：行标题仍说已暂停，不被中断口径带跑`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：用户主动暂停的轮次，行标题仍说已暂停`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：胶囊判定为服务重启打断时，行标题跟着说已中断`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 被打断的暂停通道：行标题说已中断，与 detail 不打架`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 037: 进入 running 不再清空通知池（终态历史保留，live state 由 carousel 派生）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 049 修复15: 降级结论与未筛降级时面板 completed 详情与共享结论文案同源，正常完成与正常未筛不变`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > history 之后回到真实运行轮：running 清池后完成仍正常派生`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > historyMode=true 且 scope=platform 时不派生状态跃迁，historyMode=false 后恢复`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markAllRead 后同 kind 内容更新仍重新计未读（新 id）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markRead / markAllRead：会话级已读，不影响通知存在`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markReadBatch：只把集合内 id 标已读，其余保持未读（复审二 N2/三轮）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > reset()：清空通知 + 重置 prev（profile 切换语义）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > running → completed：派生 completed 通知（read:true，P2-1 裁决），detail 含匹配/待确认`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > scraped 阶段 detail 写作「待筛选 N」`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/error：派生错误通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/paused：派生暂停通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 仅非 idle→idle 跃迁清池，连续 idle→idle 重算不清池不丢未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 同 kind 替换：连续两次 →error 只产生一条 error 通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 多类并存：completed + error + paused 同时出现在池中`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 离开 attention 再进同 kind 同文案重置未读，持续 attention 不重复刷未读且旧行不删`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 进入 idle 清空通知池（任务被重置）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 重复事件（内容不变）不把已读通知复活成未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 开始新一轮：上一轮的中断行与 attention 行都撤销`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 撤销只按轮次归属：上一轮的完成历史行不属于告警族，不得被整池清掉`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 没有轮次身份时不误撤（未登记归属的行保持既有行为）`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-121

- **audit_id**: `A-s-121`
- **category**: `surface`；**preset_id**: `fe_island_capsule_guard`；**compare_mode**: `common_S`（共同用例数 41）
- **original_behavior**: useIslandNotices.ts 源码含 roundStatus.value?.capsule 字面量（L165-166）
- **fault_injected**: useIslandNotices 胶囊状态 watch 回调恒走早退分支（capsule 状态变化被忽略）
- **red_before**（26 条）: `src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 049 修复18: createNotice 统一工厂补齐 kind/target/round，pushNotice 与 sinkInterrupt 同口径`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 可恢复暂停：行标题仍说已暂停，不被中断口径带跑`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：用户主动暂停的轮次，行标题仍说已暂停`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：胶囊判定为服务重启打断时，行标题跟着说已中断`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 被打断的暂停通道：行标题说已中断，与 detail 不打架`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 037: 进入 running 不再清空通知池（终态历史保留，live state 由 carousel 派生）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 049 修复15: 降级结论与未筛降级时面板 completed 详情与共享结论文案同源，正常完成与正常未筛不变`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > history 之后回到真实运行轮：running 清池后完成仍正常派生`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > historyMode=true 且 scope=platform 时不派生状态跃迁，historyMode=false 后恢复`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markAllRead 后同 kind 内容更新仍重新计未读（新 id）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markRead / markAllRead：会话级已读，不影响通知存在`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markReadBatch：只把集合内 id 标已读，其余保持未读（复审二 N2/三轮）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > reset()：清空通知 + 重置 prev（profile 切换语义）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > running → completed：派生 completed 通知（read:true，P2-1 裁决），detail 含匹配/待确认`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > scraped 阶段 detail 写作「待筛选 N」`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/error：派生错误通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/paused：派生暂停通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 仅非 idle→idle 跃迁清池，连续 idle→idle 重算不清池不丢未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 同 kind 替换：连续两次 →error 只产生一条 error 通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 多类并存：completed + error + paused 同时出现在池中`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 离开 attention 再进同 kind 同文案重置未读，持续 attention 不重复刷未读且旧行不删`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 进入 idle 清空通知池（任务被重置）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 重复事件（内容不变）不把已读通知复活成未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 开始新一轮：上一轮的中断行与 attention 行都撤销`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 撤销只按轮次归属：上一轮的完成历史行不属于告警族，不得被整池清掉`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 没有轮次身份时不误撤（未登记归属的行保持既有行为）`
- **red_after**（26 条）: `src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 049 修复18: createNotice 统一工厂补齐 kind/target/round，pushNotice 与 sinkInterrupt 同口径`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 可恢复暂停：行标题仍说已暂停，不被中断口径带跑`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：用户主动暂停的轮次，行标题仍说已暂停`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 现场回归：胶囊判定为服务重启打断时，行标题跟着说已中断`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 暂停族行标题与事实一致 > 被打断的暂停通道：行标题说已中断，与 detail 不打架`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 037: 进入 running 不再清空通知池（终态历史保留，live state 由 carousel 派生）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 049 修复15: 降级结论与未筛降级时面板 completed 详情与共享结论文案同源，正常完成与正常未筛不变`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > history 之后回到真实运行轮：running 清池后完成仍正常派生`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > historyMode=true 且 scope=platform 时不派生状态跃迁，historyMode=false 后恢复`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markAllRead 后同 kind 内容更新仍重新计未读（新 id）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markRead / markAllRead：会话级已读，不影响通知存在`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > markReadBatch：只把集合内 id 标已读，其余保持未读（复审二 N2/三轮）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > reset()：清空通知 + 重置 prev（profile 切换语义）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > running → completed：派生 completed 通知（read:true，P2-1 裁决），detail 含匹配/待确认`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > scraped 阶段 detail 写作「待筛选 N」`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/error：派生错误通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > →attention/paused：派生暂停通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 仅非 idle→idle 跃迁清池，连续 idle→idle 重算不清池不丢未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 同 kind 替换：连续两次 →error 只产生一条 error 通知`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 多类并存：completed + error + paused 同时出现在池中`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 离开 attention 再进同 kind 同文案重置未读，持续 attention 不重复刷未读且旧行不删`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 进入 idle 清空通知池（任务被重置）`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 状态跃迁派生通知 > 重复事件（内容不变）不把已读通知复活成未读`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 开始新一轮：上一轮的中断行与 attention 行都撤销`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 撤销只按轮次归属：上一轮的完成历史行不属于告警族，不得被整池清掉`；`src/composables/__tests__/useIslandNotices.spec.ts::useIslandNotices — 轮次归属与新一轮失效（D-06） > 没有轮次身份时不误撤（未登记归属的行保持既有行为）`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-125

- **audit_id**: `A-s-125`
- **category**: `surface`；**preset_id**: `fe_draft_skip`；**compare_mode**: `common_S`（共同用例数 12）
- **original_behavior**: indexOf 比较提示文案位置与 options.requestDraftPlatform(selection) 位置且中间含 return;
- **fault_injected**: useDiscoveryFlowCoordinator 切换单平台时不再调用 options.requestDraftPlatform
- **red_before**（1 条）: `src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts::useDiscoveryFlowCoordinator 未结束切换守卫（SC-009） > 已收尾的失败轮允许切换，并按草稿规则重置`
- **red_after**（1 条）: `src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts::useDiscoveryFlowCoordinator 未结束切换守卫（SC-009） > 已收尾的失败轮允许切换，并按草稿规则重置`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-126

- **audit_id**: `A-s-126`
- **category**: `surface`；**preset_id**: `fe_theme_attr_all`；**compare_mode**: `common_S`（共同用例数 16）
- **original_behavior**: 读 theme.css 断言两个 data-platform='all' 选择器存在 + 根属性行为断言
- **fault_injected**: useTheme applyAttributes 把根元素 data-platform 固定写成 all
- **red_before**（3 条）: `src/composables/__tests__/useTheme.spec.ts::useTheme > initializes attributes on <html> when useTheme is first called`；`src/composables/__tests__/useTheme.spec.ts::useTheme > keeps mode and platform orthogonal: switching platform preserves dark mode`；`src/composables/__tests__/useTheme.spec.ts::useTheme > sets platform attribute on <html> without affecting mode`
- **red_after**（3 条）: `src/composables/__tests__/useTheme.spec.ts::useTheme > initializes attributes on <html> when useTheme is first called`；`src/composables/__tests__/useTheme.spec.ts::useTheme > keeps mode and platform orthogonal: switching platform preserves dark mode`；`src/composables/__tests__/useTheme.spec.ts::useTheme > sets platform attribute on <html> without affecting mode`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-128

- **audit_id**: `A-s-128`
- **category**: `surface`；**preset_id**: `fe_kaleido_host`；**compare_mode**: `common_S`（共同用例数 1）
- **original_behavior**: 读 theme.css 与 styles.css 锁 .kaleido-field z-index<0、body background:transparent、.app-header z-index:70
- **fault_injected**: ThemeSurfaceHost 特殊主题动态组件 v-if 改成恒 false（万花筒画布不再挂载）
- **red_before**（1 条）: `src/themes/kaleido/__tests__/surface.spec.ts::mounts the special surface and disposes it when returning to a base theme`
- **red_after**（1 条）: `src/themes/kaleido/__tests__/surface.spec.ts::mounts the special surface and disposes it when returning to a base theme`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-129

- **audit_id**: `A-s-129`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 断言组1：读 styles.css 锁 .search-layout 网格子项 grid-column: 1 / -1 规则文本（L2577-2581）
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-130

- **audit_id**: `A-s-130`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 锁 styles.css 三种 has-recrawl-guide/has-pending-capsule 组合的 grid-template-rows 字面量
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-131

- **audit_id**: `A-s-131`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 锁 .command-band flex-wrap: wrap 与 .result-tabs min-width: 0 CSS 文本
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-132

- **audit_id**: `A-s-132`
- **category**: `surface`；**preset_id**: `fe_autogrow_fixed`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 锁 .summary-chip CSS 含 white-space:nowrap 且不含 180px/ellipsis/hidden
- **fault_injected**: useAutoGrowTextarea 把 textarea 高度写死为 10px（不再随内容高度计算）
- **red_before**（3 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows an AI-filled five-section profile after the textarea mounts`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows the profile summary and hides the textarea scrollbar`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > re-measures the profile summary when a hidden search step becomes visible`
- **red_after**（3 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows an AI-filled five-section profile after the textarea mounts`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > auto-grows the profile summary and hides the textarea scrollbar`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > re-measures the profile summary when a hidden search step becomes visible`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-133

- **audit_id**: `A-s-133`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 断言组1：锁 styles.css 多个选择器含 flex-wrap/minmax/grid-template-rows 等 CSS 文本（L6000-6010）
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-134

- **audit_id**: `A-s-134`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 断言组2：读 tests/sc015_viewport_check.py 源码断言含 '(390, 844)'、'pending-recrawl'、'overlap' 字符串（L6011-6016）
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-135

- **audit_id**: `A-s-135`
- **category**: `surface`；**preset_id**: `fe_lock_unlocked`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 读 DiscoveryView.vue 与 coordinator 源码数 roundConditionLocked 正则出现次数
- **fault_injected**: useDiscoveryFlowCoordinator roundConditionLocked 恒为 false（锁定轮条件不再锁卡）
- **red_before**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮次：汇总读本轮冻结快照，不再说「未设置筛选条件」`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView 03 页锁定轮次的条件汇总（046 D-07） > 锁定轮：汇总说出该轮快照里的实际条件，芯片与卡片按同一份锁定事实置灰`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-s-136

- **audit_id**: `A-s-136`
- **category**: `surface`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 锁 presentation/coordinator 源码含 const hadResult = ... 精确整句及禁 filter result_run_id 正则
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

### 1.3 duplicate（重复类）（20 条）

#### A-d-008

- **audit_id**: `A-d-008`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: 检查 pipeline_task.py 文件行数少于 600 行。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-009

- **audit_id**: `A-d-009`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: 检查 046 V2 冻结 sha256 清单与历史提交一致且 76 个受保护文件仍存在。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-010

- **audit_id**: `A-d-010`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: 篡改 sha256 清单副本内容后，历史清单一致性断言会失败。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-013

- **audit_id**: `A-d-013`
- **category**: `duplicate`；**preset_id**: `s_continue_http_409`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: 检查类常量 E2E_FOLLOWUP_ALLOWED_PATHS 等于其自身重复书写的字面量集合。
- **fault_injected**: /api/task/continue/<run_id> 路由处理器开头直接返回 409 拒绝
- **red_before**（3 条）: `ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_recrawl`；`ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_scrape`；`ResumeContinueApiTests.test_ai_kind_with_scrape_stage_keeps_ai_continue_order`
- **red_after**（3 条）: `ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_recrawl`；`ConvergenceUnifiedRecoveryTests.test_unified_continue_dispatches_scrape`；`ResumeContinueApiTests.test_ai_kind_with_scrape_stage_keeps_ai_continue_order`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-014

- **audit_id**: `A-d-014`
- **category**: `duplicate`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: 源码包含 TaskProgress 导入且不包含 35/65/100 假进度或双列布局字符串。
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-015

- **audit_id**: `A-d-015`
- **category**: `duplicate`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: ParallelPlatformProgress.vue 源码引用共享组件且不含裸按钮、visibleButtons 与状态字面量。
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-016

- **audit_id**: `A-d-016`
- **category**: `duplicate`；**preset_id**: `fe_track_wrong_plat`；**compare_mode**: `common_S`（共同用例数 22）
- **original_behavior**: ParallelPlatformProgress.vue 与 DiscoveryView.vue 源码包含 emit 声明和 instanceActions 绑定字符串。
- **fault_injected**: ParallelPlatformProgress 点击动作 emit 的平台参数篡改成 unknown-platform
- **red_before**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-017

- **audit_id**: `A-d-017`
- **category**: `duplicate`；**preset_id**: `fe_busy_enabled`；**compare_mode**: `common_S`（共同用例数 26）
- **original_behavior**: 全仓扫描确认 screen-round-actions 类名标记与样式只出现在共享组件源码中。
- **fault_injected**: ScreenRoundActions 动作按钮 disabled 忽略 anyActionBusy()（忙态仍可点击）
- **red_before**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **red_after**（8 条）: `src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 047 紧凑层级 > 紧凑密度只落在共享操作区内部，且忙态只换文案不增删按钮`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '主动作'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '终止'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > '结束保存'进行时禁用全部共享动作`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 按钮矩阵 > shows spinner and save label on finish while finish is busy`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '主动作在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '终止在飞'时收尾两条按忙态锁住`；`src/components/__tests__/ScreenRoundActions.spec.ts::ScreenRoundActions 现场只读时的收尾出口 > '结束保存在飞'时收尾两条按忙态锁住`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-018

- **audit_id**: `A-d-018`
- **category**: `duplicate`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 扫描 components/composables 目录源码不含 platformConfirmed 或「我已确认」字符串。
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-019

- **audit_id**: `A-d-019`
- **category**: `duplicate`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 检查 DiscoveryView.vue 行数不超过 1200 行。
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-020

- **audit_id**: `A-d-020`
- **category**: `duplicate`；**preset_id**: `fe_had_result_false`；**compare_mode**: `common_S`（共同用例数 185）
- **original_behavior**: 检查 parallelFilterMapping.ts、useDiscoveryFlowPresentation.ts、store_migrations_v8.py 存在且非空。
- **fault_injected**: useDiscoveryFlowPresentation 把 hadResult 恒设为 false（已交付结果不再计入展示判定）
- **red_before**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **red_after**（1 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the flow failure notice readable at every viewport width`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-024

- **audit_id**: `A-d-024`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: 当 search_runs 状态更新失败（触发器 ABORT）时，close_flow_task_state 整体回滚，四处记录维持原状态。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-031

- **audit_id**: `A-d-031`
- **category**: `duplicate`；**preset_id**: `d_reentrant_reject`；**compare_mode**: `common_S`（共同用例数 4）
- **original_behavior**: 同一平台车道 worker 内同步提交并等待同车道 AI 子任务不会自锁死（可重入内联执行）。
- **fault_injected**: PlatformExecutionCapacity.submit 对车道提交立即返回失败 Future（拒绝车道任务执行，无死锁）
- **red_before**（4 条）: `B096ParallelCapacityTests.test_ai_capacity_has_independent_platform_lanes`；`B096ParallelCapacityTests.test_different_platforms_can_overlap_while_each_platform_has_one_lane`；`B096ParallelCapacityTests.test_same_platform_is_serial_and_stop_does_not_cancel_other_lane`；`SameRunWorkerReplacementTests.test_real_lane_auto_ai_handoff_does_not_hold_global_task_lock`
- **red_after**（4 条）: `B096ParallelCapacityTests.test_ai_capacity_has_independent_platform_lanes`；`B096ParallelCapacityTests.test_different_platforms_can_overlap_while_each_platform_has_one_lane`；`B096ParallelCapacityTests.test_same_platform_is_serial_and_stop_does_not_cancel_other_lane`；`SameRunWorkerReplacementTests.test_real_lane_auto_ai_handoff_does_not_hold_global_task_lock`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-045

- **audit_id**: `A-d-045`
- **category**: `duplicate`；**preset_id**: `d_finalizing_off`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: 任务收尾窗口（finalizing=True）请求暂停返回 409/finalizing 且不置位 stop_event。
- **fault_injected**: flow_api._track_finalizing 恒返回 False（收尾窗口不再识别 finalizing）
- **red_before**（1 条）: `B096QualityRound4Tests.test_flow_api_rejects_pause_when_track_task_is_finalizing`
- **red_after**（1 条）: `B096QualityRound4Tests.test_flow_api_rejects_pause_when_track_task_is_finalizing`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-047

- **audit_id**: `A-d-047`
- **category**: `duplicate`；**preset_id**: `d_snapshot_drop`；**compare_mode**: `common_S`（共同用例数 3）
- **original_behavior**: 无 run 轨道的提交快照写入后能从轨道 submission_snapshot 字段完整读出。
- **fault_injected**: TaskStore.save_flow_track_submission 不落库快照（直接返回空字典）
- **red_before**（3 条）: `B096PreflightFlowActionTests.test_preflight_resume_preserves_execute_search_default_pages`；`B096PreflightFlowActionTests.test_preflight_resume_preserves_frozen_ten_pages`；`B096Round3ReviewTests.test_paused_no_run_snapshot_reclaims_through_normal_submit_boundary`
- **red_after**（3 条）: `B096PreflightFlowActionTests.test_preflight_resume_preserves_execute_search_default_pages`；`B096PreflightFlowActionTests.test_preflight_resume_preserves_frozen_ten_pages`；`B096Round3ReviewTests.test_paused_no_run_snapshot_reclaims_through_normal_submit_boundary`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-049

- **audit_id**: `A-d-049`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: AI worker 激活浏览器失败时同步关闭内存 task、screening_run 与轨道状态为 failed。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-050

- **audit_id**: `A-d-050`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: mark_submission_failed 将筛选运行、搜索运行与轨道三处记录一致关闭为 failed。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-052

- **audit_id**: `A-d-052`
- **category**: `duplicate`；**preset_id**: `d_close_raise`；**compare_mode**: `common_S`（共同用例数 7）
- **original_behavior**: 抓取 Future 异常经 attach_scrape_future_failure 同步关闭 task、screening_run、search_run 与轨道。
- **fault_injected**: 原子失败收口方法 close_flow_task_state_outcome_atomic 抛异常导致收口失败
- **red_before**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **red_after**（5 条）: `B096FinalWorkerReviewTests.test_result_binding_failure_closes_track_and_propagates_safe_error`；`B096FlowRouteBoundaryHttpTests.test_execute_search_attaches_failed_lane_future_to_flow_state`；`B096QualityRound4Tests.test_nonrecoverable_activation_closes_every_flow_row_as_failed`；`B096Round2ReviewTests.test_flow_auto_ai_submit_failure_fails_track_after_claim`；`B096Round3ReviewTests.test_ai_future_failure_closes_task_run_and_track`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-058

- **audit_id**: `A-d-058`
- **category**: `duplicate`；**preset_id**: `d_restart_skip`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 已绑定 screen_run_id 的运行中轨道在服务重启（重开 TaskStore）后随中断任务归一为 interrupted/ai。
- **fault_injected**: 重启归一 _track_restart_decision 恒返回 None（活动轨道停留在 running 不归一）
- **red_before**（2 条）: `B096FlowApiTests.test_current_flow_reads_an_interrupted_envelope_for_a_dead_ended_round`；`B096Round4ReviewTests.test_restart_binds_declared_ai_run_and_moves_track_off_running`
- **red_after**（2 条）: `B096FlowApiTests.test_current_flow_reads_an_interrupted_envelope_for_a_dead_ended_round`；`B096Round4ReviewTests.test_restart_binds_declared_ai_run_and_moves_track_off_running`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

#### A-d-059

- **audit_id**: `A-d-059`
- **category**: `duplicate`；**preset_id**: `d_restart_overwrite_done`；**compare_mode**: `common_S`（共同用例数 2）
- **original_behavior**: 用户主动完成并落 done/complete 的轨道在重启归一中保持终态不被抹成 interrupted。
- **fault_injected**: 重启归一 SQL 把 done 轨道也纳入扫描且判定恒为 interrupted（已完成终态被抹成中断）
- **red_before**（2 条）: `B096Round4ReviewTests.test_user_finished_screen_run_keeps_track_terminal_not_interrupted`；`InterruptedFlowNewRoundReleaseTests.test_cancel_contract_releases_an_interrupted_round_without_losing_finished_results`
- **red_after**（2 条）: `B096Round4ReviewTests.test_user_finished_screen_run_keeps_track_terminal_not_interrupted`；`InterruptedFlowNewRoundReleaseTests.test_cancel_contract_releases_an_interrupted_round_without_losing_finished_results`
- **verdict**: `safe`；非缩小校验：`red_before ⊆ red_after` = `True`（shrink 条数 0）

## 2. `rewrite` 条目故障注入变红证据（T031，31 条）

`rewrite` 条目总数 **31**，已验证 **31** 条（缺失 0 条）。每条注入对应故障后，改写后的行为测试在改动后环境真实变红：

| audit_id | 改写测试原意 | presets | 故障后变红用例数 | 命中改写测试标题 |
|---|---|---|---:|---|
| `A-b-068` | 源码匹配 <Motion v-for='lane in interruptLanes' layout='position' :key='lane.id'> + 挂载测 lane 数 | fe_island_layout | 1 | 1 |
| `A-b-069` | 锁源码含 scaleY: 0.92 / scaleY: 1.08 且不含 scale: ... | fe_island_scale | 1 | 1 |
| `A-b-070` | 锁 .history-round-head 的 justify-content: flex-start 且不含 space-between | fe_badge_wrap | 1 | 1 |
| `A-b-072` | 数 useIslandNotices.ts 与 App.vue 源码里 createNotice({ 出现次数 >=4 | fe_notice_round | 1 | 1 |
| `A-b-073` | 源码正则锁两 composable 从 OneClickScreenDialog.vue import crossPlatformDedupeEnabled 并粘贴调用片段 | fe_dedupe_hardcode | 1 | 1 |
| `A-b-075` | 断言组2：读 DiscoveryView.vue 模板锁 continue-to-screen、TaskProgress/ContinuePlatformGuide/ScreenR | fe_continue_noop, fe_recrawl_hide | 2 | 2 |
| `A-b-077` | 只读 styles.css 锁 .collapsible-card.locked 下 pointer-events:none 与确认按钮 pointer-events:auto/z | fe_profile_disabled | 28 | 1 |
| `A-k-001` | 平台条件跳过 DetectTests.test_detect_windows_candidate_hit | rw_br_detect | 3 | 1 |
| `A-k-002` | 平台条件跳过 DetectTests.test_detect_candidate_order_env_fallback | rw_br_detect | 3 | 1 |
| `A-k-003` | 平台条件跳过 DetectTests.test_detect_missing_env_skipped | rw_br_detect | 3 | 1 |
| `A-k-004` | 平台条件跳过 ResolveExecutableTests.test_manual_mode_existing_path | rw_br_manual | 1 | 1 |
| `A-k-005` | 平台条件跳过 EffectiveDataDirTests.test_third_party_namespaced | rw_eff_dir | 1 | 1 |
| `A-k-006` | 平台条件跳过 ErrorPathTests.test_webview_init_failure_messagebox_includes_download_url | rw_webview_url | 1 | 1 |
| `A-k-007` | 平台条件跳过 BrowserDetectionTests.test_detects_both_browsers | rw_env_detect | 3 | 1 |
| `A-k-008` | 平台条件跳过 BrowserDetectionTests.test_chrome_only | rw_env_detect | 3 | 1 |
| `A-k-009` | 平台条件跳过 BrowserDetectionTests.test_edge_only | rw_env_detect | 3 | 1 |
| `A-k-010` | 平台条件跳过 BrowserDetectionTests.test_default_path_prefers_chrome_over_edge | rw_env_default | 2 | 1 |
| `A-k-011` | 平台条件跳过 BrowserDetectionTests.test_default_path_falls_back_to_edge | rw_env_default | 2 | 1 |
| `A-s-010` | 用 _source 搜 'def _canonical_source_code' 不存在与 'def run_source_preflight' 存在 | rw_preflight_code | 2 | 1 |
| `A-s-027` | 用 src.index 字符串先后位置断言 list_robin 在 combo 循环前初始化 | rw_robin_twice | 1 | 1 |
| `A-s-028` | getsource 搜平台字符串 NotIn 与 'plan_adapter.build_plan_item' In | rw_plan_cached | 1 | 1 |
| `A-s-029` | getsource 搜 'resume_identity' 与 'record_account_switch_event' 断言切换接线 | rw_switch_phase | 1 | 1 |
| `A-s-033` | 读两个 Vue 源码搜 emit('action'/'finish') 与 @action/@finish 模板绑定字符串 | fe_track_wrong_plat | 4 | 1 |
| `A-s-038` | 用 inspect.getsource + ast 截取 CANDIDATE_ANALYSIS_V3_CONTRACT 赋值源码段查旧常量名 | rw_cand_enum | 1 | 1 |
| `A-s-040` | 读 app_support.py AST 截取嵌套 _activate_* 函数源码段断言委托与无平台字符串 | rw_act_delegate | 1 | 1 |
| `A-s-044` | 用 inspect.getsource 搜 create_app 是否含 configure_logging() 与 TESTING 字样 | rw_logging_off | 1 | 1 |
| `A-s-067` | start.bat 含 /api/session 健康检查、「未就绪」文案与 exit /b 1 | rw_start_exit0 | 1 | 1 |
| `A-s-070` | 读 BaseDialog.vue 源码搜 role/aria-modal/Escape/Tab/previousFocus 字符串 | fe_dialog_esc | 1 | 1 |
| `A-s-076` | JobWorkspace.vue 源码必须含特定插值字符串 '{{ selectedJob.jd' | fe_jd_vhtml | 1 | 1 |
| `A-s-077` | 外链 target=_blank / rel=noopener 与 jobFeedback.ts 域名白名单源码拼写 | fe_noopener | 1 | 1 |
| `A-s-078` | NoticeBar.vue 源码含 role=status、aria-live=polite 与 aria-label='关闭提示' | fe_notice_dismiss | 1 | 1 |

### 2.1 `rewrite` 逐条变红集合明细

#### A-b-068

- **original_behavior**: 源码匹配 <Motion v-for='lane in interruptLanes' layout='position' :key='lane.id'> + 挂载测 lane 数
- **presets**: `fe_island_layout`
- **preset** `fe_island_layout`：命中改写标题 `049 修复17: 打断 lane` → `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`
- **red_after**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 四态渲染（胶囊本体） > 049 修复17: 打断 lane 带布局过渡补偿（layout）且 key 稳定，sink 移除后剩余 lane 正常渲染`

#### A-b-069

- **original_behavior**: 锁源码含 scaleY: 0.92 / scaleY: 1.08 且不含 scale: ...
- **presets**: `fe_island_scale`
- **preset** `fe_island_scale`：命中改写标题 `037 修订：入场缩放只沿垂直轴` → `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > 037 修订：入场缩放只沿垂直轴，左右边界不被动画撑出`
- **red_after**（1 条）: `src/components/__tests__/DynamicIsland.spec.ts::DynamicIsland 037 组件级 carousel + 宽度 spring + 数字弹动 > 037 修订：入场缩放只沿垂直轴，左右边界不被动画撑出`

#### A-b-070

- **original_behavior**: 锁 .history-round-head 的 justify-content: flex-start 且不含 space-between
- **presets**: `fe_badge_wrap`
- **preset** `fe_badge_wrap`：命中改写标题 `keeps latest badge immediately after the time` → `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > keeps latest badge immediately after the time`
- **red_after**（1 条）: `src/components/__tests__/ResultHistoryDrawer.spec.ts::ResultHistoryDrawer > keeps latest badge immediately after the time`

#### A-b-072

- **original_behavior**: 数 useIslandNotices.ts 与 App.vue 源码里 createNotice({ 出现次数 >=4
- **presets**: `fe_notice_round`
- **preset** `fe_notice_round`：命中改写标题 `A-b-072` → `src/__tests__/App.spec.ts::App > A-b-072: App 各通知入口经统一工厂补齐 kind/target/round 字段`
- **red_after**（1 条）: `src/__tests__/App.spec.ts::App > A-b-072: App 各通知入口经统一工厂补齐 kind/target/round 字段`

#### A-b-073

- **original_behavior**: 源码正则锁两 composable 从 OneClickScreenDialog.vue import crossPlatformDedupeEnabled 并粘贴调用片段
- **presets**: `fe_dedupe_hardcode`
- **preset** `fe_dedupe_hardcode`：命中改写标题 `A-b-073` → `src/composables/__tests__/useDiscoveryExecution.spec.ts::A-b-073: 单平台 /api/ai-screen 请求体 cross_platform_dedupe 跟随同一开关真值`
- **red_after**（1 条）: `src/composables/__tests__/useDiscoveryExecution.spec.ts::A-b-073: 单平台 /api/ai-screen 请求体 cross_platform_dedupe 跟随同一开关真值`

#### A-b-075

- **original_behavior**: 断言组2：读 DiscoveryView.vue 模板锁 continue-to-screen、TaskProgress/ContinuePlatformGuide/ScreenRecrawlProgress 精确 v-if 标签字符串（L2588-2593）
- **presets**: `fe_continue_noop`, `fe_recrawl_hide`
- **preset** `fe_continue_noop`：命中改写标题 `A-b-075a` → `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-075a: 多个可续跑平台时继续筛选显示平台引导且选择后触发对应续跑`
- **preset** `fe_recrawl_hide`：命中改写标题 `A-b-075b` → `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-075b: 详情补抓激活时 screen-recrawl-progress 挂载并在切到筛选步后可见`
- **red_after**（2 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-075a: 多个可续跑平台时继续筛选显示平台引导且选择后触发对应续跑`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-075b: 详情补抓激活时 screen-recrawl-progress 挂载并在切到筛选步后可见`

#### A-b-077

- **original_behavior**: 只读 styles.css 锁 .collapsible-card.locked 下 pointer-events:none 与确认按钮 pointer-events:auto/z-index
- **presets**: `fe_profile_disabled`
- **preset** `fe_profile_disabled`：命中改写标题 `A-b-077` → `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-077: scopeLocked 锁定卡下确认画像按钮未禁用且点击可完成确认`
- **red_after**（28 条）: `src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > A-b-077: scopeLocked 锁定卡下确认画像按钮未禁用且点击可完成确认`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B008: opens screen filter card without a result and collapses after AI screening starts`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: AI screen failure consumes frontend intent without retry`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: an in-session pause disables the one-click button`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: cancelled or failed scrape does not auto-continue`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: completed scrape with zero jobs does not auto-continue`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: old result shows replacement hint in the dialog`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: one-click button leads scrape and auto AI screening with consumed marker`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: pause keeps the marker and resume continues automatically`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B031: running AI screen disables new scrape and one-click from search step`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B032: profile under 10 blocks one-click and 10 chars with spaces passes`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B032: short or unconfirmed profile only blocks AI entries; edits require re-confirmation`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B040: screen card stays collapsed when returning to step 3 while AI screening`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B041: profile confirm button is red by default, turns gray on confirm, and resets on edit`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B042: empty city asks national scope confirm for one-click and continues after confirm`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B044: completed live screen task still shows the results page when the merge fetch returns nothing at the completion instant`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B096 keeps 全部 through one-click preparation when current Flow has empty response`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B096 keeps 全部 through one-click preparation when current Flow has reject`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > B096 在第一页取消勾选的平台不进入聚合对话框，也不参与本轮`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > R2: a completed single-platform task shows only the newest result round`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > blocks all-platform start with a visible mapping error instead of sending an empty snapshot`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > closes the one-click dialog and invalidates delayed preparation on profile switch`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > does not let a completed single-platform Flow from an async preparation replace a fresh 全部 selection`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > invalidates delayed dialog preparation after close, draft edits, and reopen`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > keeps the all-platform confirmation disabled until Flow preparation resolves`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > refreshes the mounted parallel Flow for the current profile before creating a new round`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > resets parallel condition source when switching profiles before the next resume`；`src/views/__tests__/DiscoveryView.spec.ts::DiscoveryView > surfaces a stale Flow when confirmation returns after switching profiles without applying success side effects`

#### A-k-001

- **original_behavior**: 平台条件跳过 DetectTests.test_detect_windows_candidate_hit
- **presets**: `rw_br_detect`
- **preset** `rw_br_detect`：命中改写标题 `test_detect_windows_candidate_hit` → `DetectTests.test_detect_windows_candidate_hit`
- **red_after**（3 条）: `DetectTests.test_detect_candidate_order_env_fallback`；`DetectTests.test_detect_missing_env_skipped`；`DetectTests.test_detect_windows_candidate_hit`

#### A-k-002

- **original_behavior**: 平台条件跳过 DetectTests.test_detect_candidate_order_env_fallback
- **presets**: `rw_br_detect`
- **preset** `rw_br_detect`：命中改写标题 `test_detect_candidate_order_env_fallback` → `DetectTests.test_detect_candidate_order_env_fallback`
- **red_after**（3 条）: `DetectTests.test_detect_candidate_order_env_fallback`；`DetectTests.test_detect_missing_env_skipped`；`DetectTests.test_detect_windows_candidate_hit`

#### A-k-003

- **original_behavior**: 平台条件跳过 DetectTests.test_detect_missing_env_skipped
- **presets**: `rw_br_detect`
- **preset** `rw_br_detect`：命中改写标题 `test_detect_missing_env_skipped` → `DetectTests.test_detect_missing_env_skipped`
- **red_after**（3 条）: `DetectTests.test_detect_candidate_order_env_fallback`；`DetectTests.test_detect_missing_env_skipped`；`DetectTests.test_detect_windows_candidate_hit`

#### A-k-004

- **original_behavior**: 平台条件跳过 ResolveExecutableTests.test_manual_mode_existing_path
- **presets**: `rw_br_manual`
- **preset** `rw_br_manual`：命中改写标题 `test_manual_mode_existing_path` → `ResolveExecutableTests.test_manual_mode_existing_path`
- **red_after**（1 条）: `ResolveExecutableTests.test_manual_mode_existing_path`

#### A-k-005

- **original_behavior**: 平台条件跳过 EffectiveDataDirTests.test_third_party_namespaced
- **presets**: `rw_eff_dir`
- **preset** `rw_eff_dir`：命中改写标题 `test_third_party_namespaced` → `EffectiveDataDirTests.test_third_party_namespaced`
- **red_after**（1 条）: `EffectiveDataDirTests.test_third_party_namespaced`

#### A-k-006

- **original_behavior**: 平台条件跳过 ErrorPathTests.test_webview_init_failure_messagebox_includes_download_url
- **presets**: `rw_webview_url`
- **preset** `rw_webview_url`：命中改写标题 `test_webview_init_failure_messagebox_includes_download_url` → `ErrorPathTests.test_webview_init_failure_messagebox_includes_download_url`
- **red_after**（1 条）: `ErrorPathTests.test_webview_init_failure_messagebox_includes_download_url`

#### A-k-007

- **original_behavior**: 平台条件跳过 BrowserDetectionTests.test_detects_both_browsers
- **presets**: `rw_env_detect`
- **preset** `rw_env_detect`：命中改写标题 `test_detects_both_browsers` → `BrowserDetectionTests.test_detects_both_browsers`
- **red_after**（3 条）: `BrowserDetectionTests.test_chrome_only`；`BrowserDetectionTests.test_detects_both_browsers`；`BrowserDetectionTests.test_edge_only`

#### A-k-008

- **original_behavior**: 平台条件跳过 BrowserDetectionTests.test_chrome_only
- **presets**: `rw_env_detect`
- **preset** `rw_env_detect`：命中改写标题 `test_chrome_only` → `BrowserDetectionTests.test_chrome_only`
- **red_after**（3 条）: `BrowserDetectionTests.test_chrome_only`；`BrowserDetectionTests.test_detects_both_browsers`；`BrowserDetectionTests.test_edge_only`

#### A-k-009

- **original_behavior**: 平台条件跳过 BrowserDetectionTests.test_edge_only
- **presets**: `rw_env_detect`
- **preset** `rw_env_detect`：命中改写标题 `test_edge_only` → `BrowserDetectionTests.test_edge_only`
- **red_after**（3 条）: `BrowserDetectionTests.test_chrome_only`；`BrowserDetectionTests.test_detects_both_browsers`；`BrowserDetectionTests.test_edge_only`

#### A-k-010

- **original_behavior**: 平台条件跳过 BrowserDetectionTests.test_default_path_prefers_chrome_over_edge
- **presets**: `rw_env_default`
- **preset** `rw_env_default`：命中改写标题 `test_default_path_prefers_chrome_over_edge` → `BrowserDetectionTests.test_default_path_prefers_chrome_over_edge`
- **red_after**（2 条）: `BrowserDetectionTests.test_default_path_falls_back_to_edge`；`BrowserDetectionTests.test_default_path_prefers_chrome_over_edge`

#### A-k-011

- **original_behavior**: 平台条件跳过 BrowserDetectionTests.test_default_path_falls_back_to_edge
- **presets**: `rw_env_default`
- **preset** `rw_env_default`：命中改写标题 `test_default_path_falls_back_to_edge` → `BrowserDetectionTests.test_default_path_falls_back_to_edge`
- **red_after**（2 条）: `BrowserDetectionTests.test_default_path_falls_back_to_edge`；`BrowserDetectionTests.test_default_path_prefers_chrome_over_edge`

#### A-s-010

- **original_behavior**: 用 _source 搜 'def _canonical_source_code' 不存在与 'def run_source_preflight' 存在
- **presets**: `rw_preflight_code`
- **preset** `rw_preflight_code`：命中改写标题 `test_search_failure_helpers_are_not_duplicated` → `RuntimeBoundaryStructureTests.test_search_failure_helpers_are_not_duplicated`
- **red_after**（2 条）: `PreSplitCompatibilityTests.test_pipeline_search_helpers_remain_importable`；`RuntimeBoundaryStructureTests.test_search_failure_helpers_are_not_duplicated`

#### A-s-027

- **original_behavior**: 用 src.index 字符串先后位置断言 list_robin 在 combo 循环前初始化
- **presets**: `rw_robin_twice`
- **preset** `rw_robin_twice`：命中改写标题 `test_search_wiring_initializes_list_robin_once_per_task` → `WiringTests.test_search_wiring_initializes_list_robin_once_per_task`
- **red_after**（1 条）: `WiringTests.test_search_wiring_initializes_list_robin_once_per_task`

#### A-s-028

- **original_behavior**: getsource 搜平台字符串 NotIn 与 'plan_adapter.build_plan_item' In
- **presets**: `rw_plan_cached`
- **preset** `rw_plan_cached`：命中改写标题 `test_search_plan_shape_is_owned_by_platform_adapter` → `WiringTests.test_search_plan_shape_is_owned_by_platform_adapter`
- **red_after**（1 条）: `WiringTests.test_search_plan_shape_is_owned_by_platform_adapter`

#### A-s-029

- **original_behavior**: getsource 搜 'resume_identity' 与 'record_account_switch_event' 断言切换接线
- **presets**: `rw_switch_phase`
- **preset** `rw_switch_phase`：命中改写标题 `test_detail_wiring_uses_resume_identity_switch_events` → `WiringTests.test_detail_wiring_uses_resume_identity_switch_events`
- **red_after**（1 条）: `WiringTests.test_detail_wiring_uses_resume_identity_switch_events`

#### A-s-033

- **original_behavior**: 读两个 Vue 源码搜 emit('action'/'finish') 与 @action/@finish 模板绑定字符串
- **presets**: `fe_track_wrong_plat`
- **preset** `fe_track_wrong_plat`：命中改写标题 `emits only the clicked Track` → `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`
- **red_after**（4 条）: `src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > emits only the clicked Track's platform and action kind`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > forwards a failed Track's retry click with its own platform and run id`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > keeps the two close-out exits clickable while only the primary action is read-only`；`src/components/__tests__/ParallelPlatformProgress.spec.ts::ParallelPlatformProgress > labels the Track cancel action 终止本轨 and emits cancel for that platform only`

#### A-s-038

- **original_behavior**: 用 inspect.getsource + ast 截取 CANDIDATE_ANALYSIS_V3_CONTRACT 赋值源码段查旧常量名
- **presets**: `rw_cand_enum`
- **preset** `rw_cand_enum`：命中改写标题 `test_contract_v3_enums_are_inline_and_enforced_at_runtime` → `CandidateV3NormalizerTests.test_contract_v3_enums_are_inline_and_enforced_at_runtime`
- **red_after**（1 条）: `CandidateV3NormalizerTests.test_contract_v3_enums_are_inline_and_enforced_at_runtime`

#### A-s-040

- **original_behavior**: 读 app_support.py AST 截取嵌套 _activate_* 函数源码段断言委托与无平台字符串
- **presets**: `rw_act_delegate`
- **preset** `rw_act_delegate`：命中改写标题 `test_app_support_delegates_activation_without_platform_branches` → `FrozenBrowserActivationContractTests.test_app_support_delegates_activation_without_platform_branches`
- **red_after**（1 条）: `FrozenBrowserActivationContractTests.test_app_support_delegates_activation_without_platform_branches`

#### A-s-044

- **original_behavior**: 用 inspect.getsource 搜 create_app 是否含 configure_logging() 与 TESTING 字样
- **presets**: `rw_logging_off`
- **preset** `rw_logging_off`：命中改写标题 `test_create_app_non_testing_configures_logging` → `LoggingModeTests.test_create_app_non_testing_configures_logging`
- **red_after**（1 条）: `LoggingModeTests.test_create_app_non_testing_configures_logging`

#### A-s-067

- **original_behavior**: start.bat 含 /api/session 健康检查、「未就绪」文案与 exit /b 1
- **presets**: `rw_start_exit0`
- **preset** `rw_start_exit0`：命中改写标题 `test_waits_for_health_check_and_timeout_exit` → `StartBatTests.test_waits_for_health_check_and_timeout_exit`
- **red_after**（1 条）: `StartBatTests.test_waits_for_health_check_and_timeout_exit`

#### A-s-070

- **original_behavior**: 读 BaseDialog.vue 源码搜 role/aria-modal/Escape/Tab/previousFocus 字符串
- **presets**: `fe_dialog_esc`
- **preset** `fe_dialog_esc`：命中改写标题 `Escape` → `src/components/__tests__/BaseDialog.spec.ts::BaseDialog modal and keyboard behavior (Spec 053) > renders role=dialog with aria-modal only while open and emits close from close button and Escape`
- **red_after**（1 条）: `src/components/__tests__/BaseDialog.spec.ts::BaseDialog modal and keyboard behavior (Spec 053) > renders role=dialog with aria-modal only while open and emits close from close button and Escape`

#### A-s-076

- **original_behavior**: JobWorkspace.vue 源码必须含特定插值字符串 '{{ selectedJob.jd'
- **presets**: `fe_jd_vhtml`
- **preset** `fe_jd_vhtml`：命中改写标题 `untrusted JD markup` → `src/components/__tests__/JobWorkspace.spec.ts::JobWorkspace safe external link and JD plain-text rendering (Spec 053) > renders untrusted JD markup as plain text without creating HTML nodes`
- **red_after**（1 条）: `src/components/__tests__/JobWorkspace.spec.ts::JobWorkspace safe external link and JD plain-text rendering (Spec 053) > renders untrusted JD markup as plain text without creating HTML nodes`

#### A-s-077

- **original_behavior**: 外链 target=_blank / rel=noopener 与 jobFeedback.ts 域名白名单源码拼写
- **presets**: `fe_noopener`
- **preset** `fe_noopener`：命中改写标题 `noopener` → `src/components/__tests__/JobWorkspace.spec.ts::JobWorkspace safe external link and JD plain-text rendering (Spec 053) > renders safe external job links with noopener and noreferrer`
- **red_after**（1 条）: `src/components/__tests__/JobWorkspace.spec.ts::JobWorkspace safe external link and JD plain-text rendering (Spec 053) > renders safe external job links with noopener and noreferrer`

#### A-s-078

- **original_behavior**: NoticeBar.vue 源码含 role=status、aria-live=polite 与 aria-label='关闭提示'
- **presets**: `fe_notice_dismiss`
- **preset** `fe_notice_dismiss`：命中改写标题 `dismiss` → `src/components/__tests__/NoticeBar.spec.ts::NoticeBar status and dismiss behavior (Spec 053) > exposes status live region, tone and message, and emits dismiss on button click`
- **red_after**（1 条）: `src/components/__tests__/NoticeBar.spec.ts::NoticeBar status and dismiss behavior (Spec 053) > exposes status live region, tone and message, and emits dismiss on button click`

## 3. 结论

- T043 / SC-016 满足：`delete` 条目 99/99 有 DeletionRecord 且 `verdict=safe`、替代守卫真实变红、无缩小；`rewrite` 条目 31/31 注入故障后改写行为测试真实变红。
- 全部测试数据来自真实 `unittest` / `Vitest` 进程运行；沙箱仅在临时目录运行，未改动主工作区产品文件。
