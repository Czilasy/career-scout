# Implementation Plan: 结果页与灵动岛 22 项一致性修复（049）

**Branch**: `049-result-island-fixes` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/049-result-island-fixes/spec.md`

## Summary

在一个 049 大 Spec 下交付 22 个相互关联的结果页与灵动岛一致性修复（`FR-001`–`FR-022` 对应修复 1–22）。技术主线是收敛四件事的口径来源：

1. **判定与导出同源**：`mismatch` 统一归一为 `not_match`（FR-022），CSV 导出改由后端新纯函数模块按真实判定分四段并补齐判定列与原因，补 `scraped_only`/`done` 白名单，前端按当前平台筛选传单个 `run_id`。
2. **结果状态与完整性只由后端派生**：新增后端整轮汇总规则模块，为 `/api/flows/<flow_id>/results` 提供整轮 `result_status`（既有五值词表）与整轮 `integrity`（完整 `IntegritySnapshot` 字典，比 `conclusion` 取最坏），前端只读整轮字段并正确传入快照状态。
3. **重抓、恢复、回最新走同一事实链**：`isRecrawlableJob` 单一可重抓判定供按钮、重抓计数、弹窗、发起共用；`recrawl_target_resolved` 改为 `verdict` 优先、`jd` 兜底；`fetchMergedLatestResult` 拆四类判别返回并同步全部调用点与类型声明；恢复入口两处（初始挂载与画像切换）统一 Flow 归属，旧单轨轮询不抢跳、04 刷新不拉回 03。
4. **灵动岛通知与展示有唯一口径**：胶囊进度接 Flow 聚合事实，纯提示支持 `target:"none"` 不跳转不锁推进，未读角标恒等于面板未读，事件级去重与显式 `kind/round` 消除双胞胎，绿/琥珀芯片与文案由树干纯函数同源派生；最后由独立末批（修复 18）收拢状态源、通知产生器与落点三处唯一。

## Technical Context

**Language/Version**: Python 3.11+（项目 `pyproject.toml` 锁定版本）、TypeScript / Vue 3（`<script setup>`）

**Primary Dependencies**: Flask（后端 HTTP 路由，`webui/*_api.py`）、SQLite store mixin 体系（`webui/store_*`）、Vue 3 Composition API、Pinia/组合式响应式（现有 composables）、Vitest（前端测试）、Python `unittest`（后端测试）

**Storage**: 本地 SQLite（正式运行库在用户数据目录；测试一律用临时目录隔离库，不改 schema、不做迁移、不动正式库）

**Testing**: `uv run python -m unittest <module>`（后端聚焦与最终一次全量 `discover -s tests`）；在 `webui/` 下 `npm test`（Vitest 聚焦文件与最终一次全量）、`npm run build`（含 `vue-tsc` 类型检查与生产构建）

**Target Platform**: Windows / macOS 桌面端（WebUI 桌面浏览器与桌面壳；不含手机端适配）

**Performance Goals**: 不新增轮询频率与数据库 N+1 查询；回填标记批量预取（沿用 `list_jobs_by_ids` 批量查询，禁止逐条 `get_job`）；灵动岛派生为纯内存计算

**Constraints**: Python ≤800 行、Vue ≤1200 行；超预警线（Python 600 / Vue 900）文件净行数 ≤0；超 800 红线文件不追加新逻辑；树干无平台名特例；结果状态只由后端 `result_status` 派生；未授权不 commit / push / 发布 / 重启服务；测试输出写 `$env:TEMP`

**Scale/Scope**: 22 个修复项，8 个用户故事阶段，涉及 27 个既有产品文件修改（后端 8 个、前端 19 个）、3 个新后端模块、3 个新后端聚焦测试文件，以及后端 10 个与前端 19 个既有测试文件的定点更新（另 `.specify/memory/constitution.md` 仅允许在实施对应任务内追加 3 行模块地图）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 宪法原则 | 门禁要求 | 本计划设计核对 | 结论 |
|---|---|---|---|
| I. 职责分层 | 路由/API 只做参数校验与响应组装；业务逻辑在 service/业务模块；数据访问在 store | 导出分组、整轮汇总、反馈回填分别抽入独立业务模块（`result_export.py`、`flow_result_summary.py`、`result_feedback_backfill.py`），API 文件只保留白名单校验与一行调用/合并 | PASS |
| II. 单文件尺寸边界 | Python ≤800，Vue ≤1200；超限文件未拆分前普通功能不得追加新逻辑 | `recrawl_task.py`（810 行）仅在 `recrawl_target_resolved` 函数内调换判断顺序并等量改 docstring，净行数 ≤0 不追加逻辑；`results_api.py` 外移代码后行数下降；Vue 超线/预警文件全部净行数 ≤0 | PASS |
| III. 引用方向 | `api → service → store`；`view → composables → api client`；store 不反向 import api/app | 新后端 helper 只 import `workbench`/`whitebox`/logging 等下层或公共服务，不 import 任何 `*_api.py`；store mixin 只改自身 SQL/参数不 import helper 上层模块；前端 `discovery.ts` 不 import composable/Vue | PASS |
| IV. 拆分与重构纪律 | 重构/拆分单独 Spec；不借修复顺手重构；行为变化由失败测试先行定义 | 本特性不做大文件拆分重构（拆分属独立 `047-large-file-followup` 等范畴）；所有行为变化均先写失败测试确认 RED；修复 18 按用户拍板单独末批做收敛 | PASS（见 Complexity Tracking 中关于修复 18 收敛范围的说明） |
| V. 验证门禁 | 开发只跑聚焦；同一交付链收敛后一次全量；失败禁止无改动重跑 | `tasks.md` 中 T001–T022 全部只配聚焦命令，仅 T023–T026 安排一次最终全量/前端全量/构建/卫生检查 | PASS |
| VI. 模块地图与落位规则 | 查模块地图落位；新文件在同一批次登记模块地图；600/900 预警线分流；门面禁改 | 新模块落位见 `File Boundaries → New files`；创建新模块的任务内同步向 `constitution.md` 模块地图追加对应行（SPEC 阶段不动宪法文件）；`app.py`/`store.py`/`flow_service.py` 等列入禁改 | PASS |
| AGENTS 树干/树枝 | 树干无平台名/平台特例；结果状态只后端派生；同一件事一处实现 | `result_export.py`、`flow_result_summary.py`、`result_feedback_backfill.py` 及 `discovery.ts` 新增函数均按通用轨道/岗位列表迭代，不写死平台名；`isRecrawlableJob`、`normalizeResultVerdict`、文案函数均单一实现多处引用 | PASS |

## File Boundaries

*GATE: Must be completed before `/speckit-tasks`. 用户已明确指令“做完前置内容、审查没问题后再等命令实施”，故文件边界在本计划中完整冻结，由用户在实施前统一审阅确认，Phase 0 不在中途另起确认轮。*

### Allowed files（允许修改的既有产品文件 — 精确白名单）

除下表列出的既有文件外，**只允许创建下方 `New files` 列出的新文件**；未列出的任何产品源文件一律禁止修改。

#### 后端产品文件（既有）

| 文件路径 | 允许修改的修复编号与限定范围 | 行数硬门禁（当前实测基线） |
|---|---|---|
| `webui/results_api.py` | 修复 1：最新结果 `run_id` 白名单（:343 附近）补 `done`；导出接口（`/api/pipeline-result/export.csv`）两处状态白名单（:546、:583 附近）加 `scraped_only`（或复用可见轮集合），导出分组与行序列化改调 `result_export.py`；修复 19：:374-435 回填块替换为 `result_feedback_backfill.py` 一行调用（URL 归一逻辑随之移出本文件） | 基线 654 → **≤654，目标 ≤600** |
| `webui/runners/recrawl_task.py` | 修复 2：**仅限** `recrawl_target_resolved`（:23-33）函数体内 `verdict`/`jd` 判断优先级调整及对应 docstring 如实更新。重抓流程其余任何行禁止动 | 基线 810（已超红线）→ **≤810（净行数 ≤0，不新增函数/分支块）** |
| `webui/pipeline_jobs_api.py` | 修复 3：**仅限** `pipeline_job_refetch_jd`（:341-346）的 docstring 改为如实描述共享重抓（补 JD + AI 重判及暂停告警），409 校验与业务调用不动 | 基线 681 → **≤681（净行数 ≤0）** |
| `webui/flow_api.py` | 修复 6：`flow_results`（:125-140）在 `service.get_flow_results(...)` 返回后合入 `summarize_flow_results(ctx.store, results)` 的整轮字段；修复 19：同一响应返回前对 `results["jobs"]` 与各 `track["jobs"]` 调 `apply_job_feedback_marks(ctx.store, profile_id, ...)` | 基线 237 → **≤260** |
| `webui/result_history_api.py` | 修复 19：`result_history_detail`（:68-76）在 `service.get_round` 成功后，对详情 `result.jobs`（与 `dropped` 按契约处理）调回填 helper。**注意本文件作用域内 store 变量名是 `store`，画像参数函数是 `_profile_id_arg()`，没有 `ctx` 变量** | 基线 128 → **≤150** |
| `webui/store_flow_results.py` | 修复 9：`archive_flow_results`（:77-104）归档集合扩充为「绑定 `result_run_id` + 本 Flow 各轨 `scrape_run_id` 派生且未绑定到任何 `result_run_id` 的 `scraped_only` 快照」，限定同 `profile_id` 与未归档条件；`derive_result_status` 与轨道 `status` 不改 | 基线 276 → **≤320** |
| `webui/result_rounds.py` | 修复 9：`save_scraped_only_round` 及内部查重 helper（:214-299 附近）防重覆盖同来源/流程所有可见轮类型（不只未筛轮） | 基线 318 → **≤350** |
| `webui/store_scrape_only_mixin.py` | 修复 9：未筛快照落库 `created_at` 写真实抓取时间（优先显式 `created_at`，否则用该轮真实 `started_at`），不再用补存当下时间；`started_at`/`finished_at` 不变 | 基线 340 → **≤360** |

#### 前端产品文件（既有）

| 文件路径 | 允许修改的修复编号与限定范围 | 行数硬门禁（当前实测基线） |
|---|---|---|
| `webui/src/discovery.ts` | 修复 22：`partitionPipelineResult` 等用唯一归一纯函数 `normalizeResultVerdict`；修复 14/15：绿/琥珀/结论与面板共用文案纯函数（读 `integrity.conclusion`）；修复 21：流程卡多轨状态合成纯函数 `flowCardResultStatus`（输出喂现有 `flowResultBearingStatus`，不新造标签字面）；修复 12：`noticeDedupeKey`；修复 16：`islandCompletedTitle`（签名与 `data-model.md` 一致）。树干无平台名 | 基线 446 → **≤570** |
| `webui/src/types.ts` | 修复 10/12/16：新增导出 `NoticeTarget = "task" \| "results" \| "attention" \| "reminders" \| "none"`；`Notice` 加可选 `target?: NoticeTarget`、`kind?: string`、`round?: string \| number \| null`（不加 `eventKey`）；不改 `IslandNavTarget` | 基线 625 → **≤660** |
| `webui/src/views/DiscoveryView.vue` | 修复 3：补抓按钮 `v-if` 改 `!historyMode && !isScrapedOnly && isRecrawlableJob(job)`（合并解构行）；修复 8：混合轨未筛标注（复用 `:1036` `command-note` 提示样式区，不新增 `<style>` CSS）；修复 20：:1003 `has-pending-capsule` 改用 `recrawlableUncertainCount`；修复 19：:1093 `rejectedIds.has(jobId(job))` 同行替换为 `isJobRejectedMarked(job)` | 基线 1199 → **≤1199（净行数 ≤0）** |
| `webui/src/App.vue` | 修复 10：`showNotice` 按「显式 target 优先；未传时 info/success → `none`、warning/error → `task`」归一并写入 `content.target`（保留琥珀色调映射）；修复 11：全部已读/关闭标已读回调内同步调 `clearInterruptQueue()`（合并行）；修复 12：10 秒去重键改用 `noticeDedupeKey`；修复 13：缓冲判定扩 `historyMode` 且 `:129-136` flush watch 同时监听 `historyMode`；修复 16：`<DynamicIsland>` 标签已有属性行透传当前轮 token | 基线 943 → **≤943（净行数 ≤0）** |
| `webui/src/components/DynamicIsland.vue` | 修复 10：`onRowClick` 首行 `target === "none"` 只 `requestClose()` 返回；修复 11：角标只取面板未读数删去加轮播队列长度项；修复 14/15：改调 `discovery.ts` 共享文案纯函数（保留合并 key）；修复 16：接收可选 `currentRoundToken` 并向 `<IslandNoticePanel>` 合并行透传；修复 17：lane 容器改 `<TransitionGroup>` 或加布局过渡属性 | 基线 1051 → **≤1051（净行数 ≤0）** |
| `webui/src/components/IslandNoticePanel.vue` | 修复 16：props 加可选 `currentRoundToken?: string`，completed 标题调 `islandCompletedTitle`；修复 17：同 `kind` 按 `at` 倒序，不动 `KIND_ORDER`、不加条数上限 | 基线 272 → **≤300** |
| `webui/src/components/ResultHistoryDrawer.vue` | 修复 21：`flowTrackStatus` 与 `flowCardStatus` 传给现有 `flowResultBearingStatus` 的第一状态参数改按结果轮状态取值/合成（`flowTrackHistoryItem(track)?.status` 优先），复用既有 `flowStatusLabel` 字面 | 基线 1159 → **≤1159（净行数 ≤0）** |
| `webui/src/components/JobWorkspace.vue` | 修复 22：`mismatch` 经 `normalizeResultVerdict` 归一显示「不匹配」徽章 | 基线 856 → **≤856** |
| `webui/src/composables/useDiscoveryState.ts` | 修复 3/8：定义并导出唯一 `isRecrawlableJob`，`recrawlableUncertainCount` 与 `uncertainByPlatform` 共用；修复 4：新增 `flowIslandTracks` 与 `setFlowIslandTracks`（重置处清空）并在 `roundStatusPayload` 按 `attention > running > completed` 消费；修复 13：`historyMode` meta 补传（如缺）；修复 19：`rejectedIds` 保持 `Set<string>` 类型不变；修复 22：`resultCountsFromPipeline` 用 `normalizeResultVerdict` 并修注释。顶部 `historyStatusText`（:601-603）不改 | 基线 2160 → **≤2240** |
| `webui/src/composables/useDiscoveryResults.ts` | 修复 1：`exportResultCsv` 单平台单 `run_id` 与过滤后 `missing_tracks`；修复 3：:1157 `uncertain` 不误显不匹配；修复 6：拉取器类型扩 `result_status`/`integrity`、写整轮字段与快照、`syncRestoredRoundCounts` 保留 `integrity`；修复 7：`FetchLatestOutcome` 四类返回与回最新分支、`resultRunIds` 恢复；修复 8：:283 改读 `newer.data.result_status` 判未筛、:636-637 透传 `result_status`；修复 12：白名单内代表普通提示（收藏/导出）经 `notify` 第三参传业务 `kind`；修复 19：复合键读写与 `isJobRejectedMarked` 及三处重置 | 基线 1238 → **≤1300** |
| `webui/src/composables/useDiscoveryTasks.ts` | 修复 5：`pollTask` screen Flow 归属特判与 `restoreRunningTask` 可选参数；修复 7：适配全部 `fetchMergedLatestResult` 调用（保留 T008 的 `preservePresentation` 第二参）；修复 8：:230 改读 `result_status`；修复 12：删 :272-277、:305、:320 三处状态跃迁重复 `deps.notify`（保留相邻副作用与 `showLoginGuide`）；修复 20：重抓弹窗与发起统一 recrawlable，`chooseRecrawlPlatform` 不改；修复 21：:915 带 `{ preservePresentation: true }`、历史模式经 `deps` 重载入口原地刷新历史轮（:917-924 提示已按 `partial` 分支不改） | 基线 1282 → **≤1330** |
| `webui/src/composables/useDiscoveryExecution.ts` | 修复 5：:208-210 与 :561 已有结果不 `enterScreenStep` 拉回 03；修复 12：删 :1155-1158 完成提示（保留 :1160 异常提示） | 基线 1345 → **≤1370** |
| `webui/src/composables/useDiscoveryFlowCoordinator.ts` | 修复 4：新并行轮启动调 state setter 清旧 `pipelineResult`/`resultLoaded`；:320 旁 watch 轨道实时列表调 `state.setFlowIslandTracks`；修复 5：`restoreRunningTask` 类型可选参数与画像切换 `flow` 时传 `{ flowRestore: true }`；修复 12：`options.notify` 类型如需同步可选第三参 `meta` | 基线 864 → **≤905** |
| `webui/src/composables/useDiscoveryParallelFlow.ts` | 修复 5：初始挂载 :1159-1162 按 `status` 传 `{ flowRestore: true }`；修复 6：`FlowResultsProjection` 补 `result_status?`/`integrity?` 字段 | 基线 1183 → **≤1210** |
| `webui/src/composables/discoveryDeps.ts` | 修复 7：`fetchMergedLatestResult` 返回类型改 `FetchLatestOutcome`；修复 12：`notify`（:72）加可选第三参 `meta?: Partial<Notice>`；修复 21：:135 `setPipelineResult` 补可选第二参 `opts?: { preservePresentation?: boolean }`（按 key 接线自动透传），并把历史轮重载方法接入 Tasks 消费接口与 `wireDiscoveryDeps`（合并行） | 基线 293 → **≤325** |
| `webui/src/composables/useDiscoveryWorkflow.ts` | 修复 12：**仅限** `notify`（:448-450）加可选第三参 `meta?: Partial<Notice>` 单行透传进 `deps.emit`（其余不动） | 基线 479 → **≤485（净行数 ≤0）** |
| `webui/src/composables/useIslandNotices.ts` | 修复 10：`IslandNoticeTarget = NoticeTarget`，`sinkInterrupt`/`pushNotice` 的 `round` 改 `notice.round \|\| currentRound()`；修复 11：非 idle→idle 才 `clearAll`、离开 attention 再进入重置未读（旧行不删）；修复 12：状态层跃迁照常出一行（`completed` `read:true` 不变）；修复 13：:157 缓冲判定扩 `historyMode`；修复 15：降级/`scraped` 详情走共享文案纯函数（正常完成字面不动）；修复 16：`IslandNoticesApi` 增导出 `currentRoundToken` | 基线 287 → **≤340** |
| `webui/src/composables/useIslandCarousel.ts` | 修复 10：`IslandInterruptContent.target` 对齐 `NoticeTarget`；修复 11：`badgeCount` 实现不动只改注释，新增 `clearInterruptQueue()` 清未沉入队列（不动主 lane 语义）；修复 17：状态机到点立即移除队列不变（防抽动在视图层布局过渡） | 基线 223 → **≤250** |
| `webui/src/composables/useDiscoveryIslandBridge.ts` | 修复 10：对 `"none"` 显式短路返回（局部类型允许），保留 `"task"` 兼容与全部旧映射 | 基线 89 → **≤105** |

#### 允许修改的既有测试文件（精确白名单）

后端测试：
- `tests/webui_app/test_webui_app_taskrun.py`（修复 1 更新 :1152-1169 标题断言与相关导出用例、新增 `done` run_id/`scraped_only` 导出断言；回归补抓 `/jd` 既有用例——只允许按新契约改点名断言与新增用例，不得放松其它断言）
- `tests/test_b096_flow_api.py`（修复 1 更新 :349-377 相关用例；修复 6 补 HTTP 层整轮 `result_status`/`integrity` 用例；修复 19 补 Flow 结果回填用例）
- `tests/test_recrawl_task.py`（修复 2 新增 `jd`+`uncertain` 用例；:204-219、:315-373 保持通过）
- `tests/test_b096_flow_history.py`（修复 9 扩充 :98-121 归档用例；修复 19 流程历史详情相关回填用例）
- `tests/test_result_rounds.py`（修复 9 防重覆盖可见轮类型用例）
- `tests/test_scrape_only.py`（修复 9 补存时间/导出可见性回归与新增用例）
- `tests/test_scrape_only_store.py`（修复 9 `created_at` 真实抓取时间口径与防重用例）
- `tests/test_result_history.py`（修复 19 历史详情回填与取消后重拉用例）
- `tests/test_b096_flow_store.py`（修复 6/9/19 所需 store 层数据准备与相邻回归；不删除既有保护断言）
- `tests/healthy_pipeline/test_pipeline_convergence_unified.py`（修复 3 相邻回归 :86-94 验证，**默认不改此文件**；仅当确需补充共享重抓断言时允许只追加用例不改旧断言）

前端测试：
- `webui/src/__tests__/discovery.spec.ts`
- `webui/src/__tests__/App.spec.ts`（含修复 11 点名 :683、:972-1011 同步更新）
- `webui/src/components/__tests__/DynamicIsland.spec.ts`（说明书点名 :136-147、:149-159、:188-196、:660-681、:708-737 保持通过的约束见 tasks 各条验收说明）
- `webui/src/components/__tests__/IslandNoticePanel.spec.ts`
- `webui/src/components/__tests__/ResultHistoryDrawer.spec.ts`
- `webui/src/components/__tests__/JobWorkspace.spec.ts`
- `webui/src/composables/__tests__/useDiscoveryResults.spec.ts`（含修复 1 :1223-1254 更新、`fetchMergedLatestResult` :1302/:1336 断言适配）
- `webui/src/composables/__tests__/useDiscoveryState.spec.ts`（含修复 22 点名 :162-176 期望 pending 2→1 并写明依据）
- `webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`（`fetchMergedLatestResult` mock 适配四类返回结构）
- `webui/src/composables/__tests__/useDiscoveryExecution.spec.ts`
- `webui/src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts`
- `webui/src/composables/__tests__/useDiscoveryParallelFlow.spec.ts`
- `webui/src/composables/__tests__/discoveryResultSource.spec.ts`（修复 8 补 SC-001.4 结构测试）
- `webui/src/composables/__tests__/useDiscoveryIslandBridge.spec.ts`（:49-63 旧映射测试保持通过）
- `webui/src/composables/__tests__/useIslandNotices.spec.ts`（:27-44、:88-105、:521-535 保持通过的约束见契约）
- `webui/src/composables/__tests__/useIslandCarousel.spec.ts`（`:130-156` 与 `:130-172` 均原样保持通过，不修改）
- `webui/src/views/__tests__/DiscoveryView.spec.ts`（:6252-6265 保持通过；新增按钮可见性/混合轨标注/重抓口径用例）
- `webui/src/views/__tests__/DiscoveryHistoryMode.spec.ts`（:133-137 保持通过；新增失败保留现场用例）
- `webui/src/views/__tests__/DiscoveryScrapeOnly.spec.ts`（未筛与混合轨回归保护）

**测试文件受控兜底白名单（仅限类型编译适配）**：若 `npm run build`（`vue-tsc`）或聚焦 Vitest 因本 Spec 明确变更的导出类型签名（仅 `fetchMergedLatestResult` 返回类型、`Notice` 新可选字段、`FlowResultsProjection` 新可选字段、`restoreRunningTask` 可选参数）报错而上述列表未覆盖某个 `webui/src/**/__tests__/*.spec.ts` 或 `webui/src/**/*.test.ts` 文件，允许对该测试文件做**最小类型桩适配**（例如把 `fetchMergedLatestResult` 的 mock 返回值包成 `{ kind: "ok", value: ... }`），**严禁借此修改任何业务断言期望**；每发生一次必须在当条汇报中列出文件与原因。后端测试不适用此兜底，后端白名单外的测试若失败必须先停下分析原因并报告用户。

### Forbidden files（禁止修改文件）

- 门面与超限禁扩文件：`webui/app.py`、`webui/store.py`、`webui/source.py`、`scripts/boss_cdp_raw.py`、`webui/flow_service.py`（593 行接近 600 预警线，本特性零修改）、`webui/exec_search_api.py`、`webui/pipeline_exec_details.py`、`webui/pipeline_exec_search.py`、`webui/task_continue_api.py`、`webui/updater.py`、`scripts/maintenance/historical_recovery.py`。
- 指定不动的业务/展示文件：`webui/src/components/ParallelPlatformProgress.vue`（03 分轨卡片不动）、`webui/store_pipeline_results.py`（后端 mismatch 归一与 done 重算不改）、`webui/task_continue_results.py`、`webui/runners/ai_screen_task.py`、`webui/flow_track_operations.py`、`webui/store_flow_core.py`（后端 Flow 状态机与 interrupted 迁移不改）、`webui/whitebox.py`、`webui/whitebox_rules.py`。
- 文档、治理与版本收口文件（实施阶段禁止改，除非用户单独授权）：`AGENTS.md`、`README.md`、`CHANGELOG.md`、`pyproject.toml`、`webui/package.json`、`webui/package-lock.json`、`uv.lock`、`scripts/release_check.ps1`。例外：`.specify/memory/constitution.md` **仅允许**在创建 3 个新后端模块的对应实施任务内，向「模块地图」小节各追加一行登记（共 3 行，其它任何字不动）；在 **SPEC 前置阶段严禁改 `constitution.md`**。
- Git 与钩子配置：`hooks/pre-commit`、`hooks/pre-push`、`tests/test_repo_hygiene.py`、`.gitignore`、`.git/config` 均禁止修改。禁止 `git commit` / `git push`（实施阶段除非用户单独明确授权）。
- 历史规格与冒烟测试：`specs/` 下除 `specs/049-result-island-fixes/` 外的所有目录；`tests/test_e2e_smoke.py`（不修改、不拿它冒充真实 E2E）。
- 正式运行数据：`~/.career-scout/` 下的正式库与任何项目内 `.webui-state` 运行库；禁止运行正式历史删除或数据修补脚本。

### New files（允许新增文件 — 精确清单与职责）

| 新文件路径 | 一句话职责（登记模块地图用文案） | 预计行数 / 硬上限 |
|---|---|---|
| `webui/result_export.py` | 结果 CSV 导出分组与行序列化纯规则：按判定四段（含 mismatch 归一）或 010 两段输出标题、判定列与原因 | 预计 110–150 行 / 硬上限 ≤800 |
| `webui/flow_result_summary.py` | 单流程整轮结果状态与完整性汇总规则：从各轨 `result_status` 派生整轮状态、按 `conclusion` 最坏优先级聚合完整性快照 | 预计 80–110 行 / 硬上限 ≤800 |
| `webui/result_feedback_backfill.py` | 岗位反馈标记回填共享服务：按画像批量预取收藏/不感兴趣/已投递关系并幂等回填 `_marked`/`_applied`（先清旧残留） | 预计 90–120 行 / 硬上限 ≤800 |
| `tests/test_result_export.py` | `result_export.py` 纯规则与导出边界单元测试（四段/两段、verdict 列、reason 映射） | 预计 120–200 行 |
| `tests/test_flow_result_summary.py` | `flow_result_summary.py` 整轮 `result_status` 真值表与 `integrity.conclusion` 优先级全分支测试 | 预计 100–180 行 |
| `tests/test_result_feedback_backfill.py` | `result_feedback_backfill.py` 回填幂等、清除旧标记、取消后重拉一致性与三入口集成测试 | 预计 120–200 行 |

**模块地图登记要求（宪法 VI）**：上述 3 个产品新模块分别在 T002（`result_export.py`）、T004（`flow_result_summary.py`）、T021（`result_feedback_backfill.py`）创建时，在同一任务内把上表「路径 + 一句话职责」各一行追加到 `.specify/memory/constitution.md` 的「模块地图」列表末尾（不动模块地图已有行）。除上述 6 个新文件外，**禁止新增任何其它文件**（特别是禁止在仓库根目录建临时脚本/日志；需要一次性补丁脚本时写入 `$env:TEMP` 并在当轮删除）。

### Reference direction（引用方向）

- **后端**：`api 层（results_api / flow_api / result_history_api / pipeline_jobs_api） → 业务规则与服务层（result_export / flow_result_summary / result_feedback_backfill / whitebox） → store 层（ctx.store 公开方法）`。
  - `result_feedback_backfill.py` 通过传入的 `store` 参数调用公开 store 方法（`get_profile`、`list_screening_interested`、`list_profile_jobs`、`list_jobs_by_ids`），URL 归一引用 `from webui.workbench import normalize_job_link`；不 import 任何 `*_api`。
  - `flow_result_summary.py` 对有结果轮的轨调用 `WhiteboxService(store).integrity_for_result(...)` 读取结果快照完整性，对无结果轮但有运行的轨调用 `WhiteboxService(store).report(...)` 读取 task-state 同源报告完整性；不 import `flow_api` / `flow_service`（避免反向依赖与 593 行文件膨胀）。
  - `result_export.py` 纯函数不读库（输入已取出的岗位行与轮状态即可），如需可见状态集合常量由 `results_api` 传入或从 store/常量下层模块引用（禁止引用 API 层）。
  - store mixin（`store_flow_results` / `result_rounds` / `store_scrape_only_mixin`）内部只用 `self` 的 store 方法与 SQL，不 import 上述新 helper，也不 import `whitebox.py` 服务层（避免跨层反向引用）。
- **前端**：`views / components → composables → 树干纯函数（discovery.ts）/ types.ts / api client`。
  - `discovery.ts` 只依赖类型与其它纯函数，不 import 任何 `.vue` 或 composable。
  - `isRecrawlableJob` 唯一实现放 `useDiscoveryState.ts`（或委托 `discovery.ts` 纯函数薄封装，对外只从 `useDiscoveryState` 暴露一个入口），`DiscoveryView.vue`、`useDiscoveryResults.ts`、`useDiscoveryTasks.ts` 均引用该同一函数/同源派生，禁止各自重写判断条件。
  - 灵动岛点击落点继续走 `DynamicIsland` → `App` 导航信号 → `useDiscoveryIslandBridge` → `useIslandNavigation`，`"none"` 在进入 `requestCapsuleNavigation` 之前或桥接第一行被短路，不产生手动停留锁副作用。

### Line gate（汇总红线表）

- 超 800 红线 Python 文件：`webui/runners/recrawl_task.py` ≤810（目标净行数 ≤0，仅改函数内判断顺序）。
- 超 600 预警线 Python 文件：`webui/results_api.py` ≤654（目标 ≤600）、`webui/pipeline_jobs_api.py` ≤681（净行数 ≤0）；新增 Python 模块全部 ≤800。
- Vue 红线 1200：`DiscoveryView.vue` ≤1199（净行数 ≤0）、`ResultHistoryDrawer.vue` ≤1159（净行数 ≤0）；其余被改 Vue 文件均 <900 或保持净行数 ≤0（`DynamicIsland.vue` ≤1051、`App.vue` ≤943 净行数 ≤0，`JobWorkspace.vue` ≤856）。
- 每条任务完成后用行数统计自检对应修改文件，超本表门禁即判当条未通过，必须先压缩/下沉再汇报。

### Rationale（为什么这样落位而不是直接往原文件塞）

1. `results_api.py` 已 654 行超预警线，若内联写四段 CSV 分组会进一步膨胀并违反「同一件事一处实现」；抽到 `result_export.py` 纯函数模块既让分组/原因/mismatch 映射可独立单测，又让 `results_api.py` 净减行。
2. `flow_service.py` 已 593 行，离 600 预警线仅 7 行；整轮汇总若加在 `flow_service.py` 会立即破预警线。放在 `flow_api.py` 调 `flow_result_summary.py` 汇总函数合入响应，既不碰 `flow_service.py` 也不改 store 分层依赖（store 不需要 import `WhiteboxService`），且 `service.get_flow_results` 原样透传使改动面最小。
3. 三个回填消费方（最新结果、Flow 结果、历史详情）分属不同路由模块，抽成独立 `result_feedback_backfill.py` 并接收 `store` 参数可跨三个路由共用，符合宪法 I/III，同时把 `results_api.py` 内 60 余行内联回填搬出，给 654 行文件减负。
4. `fetchMergedLatestResult` 的 4 类返回改动会影响 `useDiscoveryTasks.ts` 5 个调用点（含一处显式 `MergedLatestResult | null` 标注）和 `discoveryDeps.ts` 接口，必须列入同一白名单并明确 T010 适配 T008 新增的调用，防止漏改导致 `vue-tsc` 失败。

## Verification Gate

*GATE: Must be completed before `/speckit-tasks`.*

- 开发、调试和返修只安排聚焦测试、原失败用例与直接受影响回归；不得为每个 Task、子 Spec 或前置拆分重复安排后端全量。
- 同一用户目标的所有前置与实现收敛后，最终门禁才运行一次干净的后端全量、前端测试、`npm run build` 和仓库卫生检查。
- 全量失败后先按失败清单做聚焦返修；没有相关改动禁止重跑全量，修复并重新收敛后才允许下一次最终全量确认。
- 收口发布任务（版本提升、打包、提交、推送、Release）：不要求全量测试；按根 `AGENTS.md` 收口规则执行卫生测试、hooks、`git diff --check`、`git status` 和 `scripts/release_check.ps1`（若存在）。
- 只有 Spec 明确写入或用户明确要求时，收口任务才执行全量测试。
- 本特性补充：
  - **T001–T022 每条修复必须 RED → GREEN**：先写/改失败测试并运行确认失败原因是目标缺陷（不是语法错误或环境错误），再最小实现确认 GREEN，再跑直接相邻回归（命令清单见 `tasks.md` 每条与 `quickstart.md`）。测试输出统一重定向到 `$env:TEMP` 下带任务号的日志文件，当轮检查汇报后清理或留在系统临时目录，严禁写入项目根目录。
  - **SPEC 前置阶段（当前阶段）**：只运行 Spec Kit 自带检查脚本与 `tests.test_repo_hygiene`（只读卫生检查），不运行产品实现测试，不宣称任何修复已生效。

## Project Structure

### Documentation (this feature)

```text
specs/049-result-island-fixes/
├── spec.md                       # 049 大规格（US1–US8，FR-001–FR-025，禁止改动清单）
├── plan.md                       # 本实施计划（文件边界、引用方向、行数门禁）
├── research.md                   # Phase 0：决策与源码核对依据（含 046 v3 D-15 结论）
├── data-model.md                 # Phase 1：领域模型、词表、真值表与返回类型
├── quickstart.md                 # 实施与聚焦验收运行指南
├── checklists/
│   └── requirements.md           # specify 阶段需求质量核对清单（已过）
├── contracts/
│   ├── http-api.md               # 后端 HTTP 接口与字段契约
│   └── ui-and-island.md          # 页面/灵动岛交互、文案、排序与落点契约
└── tasks.md                      # T001–T022 修复任务 + T023–T026 最终收敛门禁（/speckit-tasks 输出）
```

### Source Code (repository root)

```text
webui/
├── results_api.py                # 改：导出/最新结果白名单与调用 helper（净减行）
├── flow_api.py                   # 改：/api/flows/<id>/results 合入整轮汇总 + 反馈回填
├── result_history_api.py         # 改：历史详情结果回填
├── pipeline_jobs_api.py          # 改：补抓 docstring（仅注释）
├── result_export.py              # 新：CSV 分组与行序列化纯规则
├── flow_result_summary.py        # 新：整轮 result_status 与 integrity 汇总规则
├── result_feedback_backfill.py   # 新：三入口共用的岗位反馈回填服务
├── result_rounds.py              # 改：未筛快照防重覆盖所有可见轮
├── store_flow_results.py         # 改：archive_flow_results 收编本 Flow 游离未筛快照
├── store_scrape_only_mixin.py    # 改：未筛快照 created_at 用真实抓取时间
├── runners/
│   └── recrawl_task.py           # 改：仅 recrawl_target_resolved 判定顺序（净行数 ≤0）
└── src/
    ├── App.vue                   # 改：纯提示去向、事件去重键、历史期缓冲判定（净行数 ≤0）
    ├── types.ts                  # 改：Notice 可选事件/去向/轮次字段
    ├── discovery.ts              # 改：mismatch 归一、芯片/文案/历史标签/去重键纯函数
    ├── views/
    │   └── DiscoveryView.vue     # 改：补抓按钮引用、未筛标注、胶囊类表达式（净行数 ≤0）
    ├── components/
    │   ├── DynamicIsland.vue     # 改：无去向点击、角标、共享文案芯片（净行数 ≤0）
    │   ├── IslandNoticePanel.vue # 改：同 kind 时间倒序、旧轮标题渲染派生
    │   ├── ResultHistoryDrawer.vue # 改：标签投影纯函数（净行数 ≤0）
    │   └── JobWorkspace.vue      # 改：mismatch 徽章归一
    └── composables/
        ├── useDiscoveryState.ts      # 改：isRecrawlableJob、岛聚合进度、rejectedIds 键、计数
        ├── useDiscoveryResults.ts    # 改：导出筛选、整轮字段、4 类返回与回最新、重抓可见判定消费
        ├── useDiscoveryTasks.ts      # 改：pollTask Flow 归属、restoreRunningTask 参数、重抓发起/完成
        ├── useDiscoveryExecution.ts  # 改：04 不拉回 03、动作层重复事件提示收敛
        ├── useDiscoveryFlowCoordinator.ts # 改：新并行轮清旧结果、画像切换 flowRestore 传参
        ├── useDiscoveryParallelFlow.ts    # 改：初始挂载 flowRestore 传参、FlowResultsProjection 类型
        ├── discoveryDeps.ts          # 改：fetchMergedLatestResult 返回类型
        ├── useIslandNotices.ts       # 改：未读三件套、事件去重、历史缓冲、文案与 round 写入
        ├── useIslandCarousel.ts      # 改：target:"none"、badge 注释/口径、sink 防抽动
        └── useDiscoveryIslandBridge.ts # 改：无去向短路（保留 task 映射）

tests/
├── test_result_export.py             # 新
├── test_flow_result_summary.py       # 新
├── test_result_feedback_backfill.py  # 新
└── （白名单内既有后端测试的定点更新，见 Allowed files）
```

**Structure Decision**: 采用项目现有单体 WebUI 结构（Flask `webui/` + Vue `webui/src/` + 根 `tests/`）。业务汇总与纯规则按宪法 VI 落位到独立小模块，避免向超预警线/红线文件追加逻辑；前端通用纯函数集中落 `webui/src/discovery.ts`，状态与副作用留在既有 composables 域内，不新建额外 composable 文件。

## Phase 0 / Phase 1 产出索引与执行顺序说明

- **Phase 0**：见 [research.md](./research.md)。所有技术未知项与说明书标注「待核对/未验证」项（046 v3 D-15、`integrity` 数据结构、`fetchMergedLatestResult` 全调用点、回填键结构）均已给出 Decision / Rationale / Alternatives considered，无遗留 `NEEDS CLARIFICATION`。
- **Phase 1**：见 [data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)、[contracts/ui-and-island.md](./contracts/ui-and-island.md)、[quickstart.md](./quickstart.md)。
- **Agent context 说明**：工作区未初始化带 `<!-- SPECKIT START -->` 标记的上下文文件（`.trae/rules/project_rules.md` 不存在），故按「不擅自新建非必要文件、不改动受版本控制的 AGENTS.md」原则不新建本地规则文件；Spec Kit 后续命令统一由 `.specify/feature.json`（`feature_directory = "specs/049-result-island-fixes"`）定位本计划与任务。
- **串行执行总顺序**：严格按 `tasks.md` 中 T001 → T022 编号递增串行执行（对应 US1 → US8，其中修复 18 为 T022 独立最后一批），随后执行 T023–T026 一次性最终收敛门禁。**22 个修复项与任务号对照**如下（便于按「修复编号」核对交付）：

| 任务号 | 对应修复编号 | 所属故事 | 核心主题 |
|---|---|---|---|
| T001 | 修复 22 | US1 | `mismatch` 归一（前端分桶/徽章/计数） |
| T002 | 修复 1 | US1 | CSV 四段导出 + 白名单 + 平台筛选导出（依赖 T001） |
| T003 | 修复 2 | US2 | 重抓 `jd`+`uncertain` 不假成功 |
| T004 | 修复 6 | US2 | 后端整轮 `result_status`/`integrity` 与前端读取 |
| T005 | 修复 3 | US2 | 共享 `isRecrawlableJob` 首建 + 补抓按钮/注释/兜底文案 |
| T006 | 修复 8 | US2 | 轨道 `result_status` 判未筛 + 混合轨四桶单独标注（复用 T005 helper） |
| T007 | 修复 20 | US2 | 重抓按钮/弹窗/发起三口径统一 + `has-pending-capsule` |
| T008 | 修复 21 | US2 | 重抓保 tab + 历史轮重抓刷新 + 历史标签投影 |
| T009 | 修复 9 | US2 | 未筛快照防重覆盖可见轮 + `created_at` 真实抓取时间 + 游离未筛快照随 Flow 归档（纯后端，独立插槽） |
| T010 | 修复 7 | US3 | `fetchMergedLatestResult` 四类返回 + 回最新保留现场/`resultRunIds`（含适配 T008 新调用） |
| T011 | 修复 5 | US3 | 并行 screen 恢复不抢跳 + 04 刷新留 04 + 两处恢复入口 Flow 归属 |
| T012 | 修复 4 | US4 | 灵动岛接 Flow 聚合进度/终态/落点/清旧成绩/筛选计数 |
| T013 | 修复 10 | US4 | 纯提示 `target:"none"` 不跳转不锁 manual hold |
| T014 | 修复 13 | US4 | 历史期按 `historyMode` 缓冲打断提醒 |
| T015 | 修复 11 | US5 | 未读三件套（idle 跃迁清池、角标=面板未读、再入 attention 重置） |
| T016 | 修复 12 | US5 | 双胞胎通知合并与事件级去重键 |
| T017 | 修复 16 | US5 | 跨轮旧 completed 标题渲染期派生 |
| T018 | 修复 14 | US6 | 绿=匹配、琥珀=待确认两色芯片独立 |
| T019 | 修复 15 | US6 | 胶囊与面板文案同源、scraped 结论优先 |
| T020 | 修复 17 | US6 | 轮播 sink 防抽动 + 面板同 kind 时间倒序 |
| T021 | 修复 19 | US7 | 三入口反馈回填共享 helper + `rejectedIds` 平台+轮次键 |
| T022 | 修复 18 | US8 | 灵动岛三源收拢（方向性收敛，独立最后一批） |
| T023–T026 | 最终门禁 | 收敛 | 一次后端全量、前端 `npm test`、`npm run build`、仓库卫生与 `git status` |

## Complexity Tracking

*仅记录宪法门禁表面紧张、但已在边界中给出受控约束而不需另立拆分 Spec 的点：*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| 修改已超 800 红线的 `webui/runners/recrawl_task.py`（810 行） | 用户说明书修复 2 明确要求改 `recrawl_target_resolved` 的 `verdict`/`jd` 优先级；本次拆分该文件不在用户范围 | 另立拆分 Spec 会把简单顺序调换扩大成结构重构，违背「只改清单内的事」；受控方案为只在原函数体内调换两段判断顺序并净行数 ≤0，零新增逻辑行，不违反宪法 II「不得追加新逻辑」 |
| 修复 18 涉及灵动岛多模块通知/导航收拢，与宪法 IV「重构单独 Spec」的关系 | 用户已明确拍板「049 一个大 Spec 含 22 个任务，修复 18 作为其中独立最后一批（T022）」 | 拆成第 050 个独立 Spec 违背用户最新明确指令；受控方案为 T022 独立成 Phase/US8、独立测试与验收，且排在所有行为修复之后单独执行与汇报 |
| `DiscoveryView.vue`（1199 行）等超预警文件需修改 | 按钮显隐、未筛标注、胶囊类绑定必须落在 04 页面模板对应锚点 | 为此拆分 04 视图属大型结构重构（`047-large-file-followup` 既有专项范畴），不能混入；受控方案为只替换模板表达式、脚本合并既有解构行，严格净行数 ≤0 |
