# Phase 0 Research: 049 结果页与灵动岛 22 项一致性修复

**日期**: 2026-12-28 | **分支**: `049-result-island-fixes` | **状态**: 全部技术未知项已解决，无 `NEEDS CLARIFICATION`

> 本文记录 SPEC 阶段为把边界与契约写准所做的最小只读核对结论（不重新做全库缺陷审计、不推翻说明书的审查结论）。所有决策均服务于实施时「照单实现不卡壳」。

## R1. Spec 目录结构、编号与 Spec Kit 对接

- **Decision**: 采用 Spec Kit 原生平铺目录 `specs/049-result-island-fixes/`（`spec.md` / `plan.md` / `tasks.md` 直接在根下），编号取 `049`（`specs/` 现存最大数字前缀为 `048`），短名 `result-island-fixes` 与已建 git 分支 `049-result-island-fixes` 同名；用官方脚本 `create-new-feature.ps1 -Number 49 -ShortName result-island-fixes` 创建并通过 `setup-plan.ps1`、`setup-tasks.ps1`、`check-prerequisites.ps1` 驱动。
- **Rationale**:
  - `create-new-feature.ps1` 是工作区定制版：只创建目录、模板并写 `.specify/feature.json`，**不执行任何 git 分支或提交命令**；git 分支 `049-result-island-fixes` 已于前置阶段建好并处于检出状态，正好对应 Spec Kit「目录名与分支名相互独立、可一致」的约定。
  - 047/048 的 `v1/` 子目录是多版本归档的手工目录约定，但 `common.ps1` 的 `Get-FeaturePathsEnv` 完全以 `feature.json` 的 `feature_directory` 为根；平铺目录与 `spec-template` / `plan-template` / `tasks-template` 默认路径完全一致，Spec Kit 所有脚本零适配通过。
- **Alternatives considered**: 手工建 `specs/049-result-island-fixes/v1/`（需要额外维护 `INDEX.md` 并人工改 `feature.json`，偏离标准 `speckit-specify` 流程）；按说明书字面建 22 个独立目录（违背用户“一个大 Spec”拍板，且违反宪法 V 全量验证纪律）。

## R2. 规格粒度与任务组织：一个大 Spec、22 个任务、修复 18 独立末批

- **Decision**: `FR-001`–`FR-022` 与「修复 1」–「修复 22」固定一一对应；归入 8 个优先级递减的用户故事（US1–US4 为 P1，US5–US8 为 P2），任务号 T001–T022 按无冲突依赖顺序串行排列，每个任务项就是一条修复任务（任务内强制执行 RED → GREEN → 聚焦回归 → 汇报）；修复 18 单独排为 T022（US8，独立 Phase）；T023–T026 统一放最终一次性全量门禁。
- **Rationale**:
  - 22 条之间存在硬共享逻辑与文件依赖（22→1 的 mismatch 映射；6→8 的整轮字段与轨道 `result_status`；3→8→20 的 `isRecrawlableJob` 与 `uncertainByPlatform`；14→15 的共享文案函数；7 与 21 都改 `useDiscoveryTasks.ts` 的 `fetchMergedLatestResult` 调用）。按 T 编号递增串行可保证「先落共享定义、后被引用」，且所有任务不标 `[P]`。
  - 宪法 V 规定同一用户目标的交付链收敛后只跑一次全量；一个大 Spec 对应一个最终全量批次最契合。
- **Alternatives considered**: 按修复编号 1→22 机械排序（会让修复 1 先于修复 22 写 mismatch 映射、修复 8 先于修复 6 读不到整轮 `result_status`、修复 3 与 8 互相覆盖 `isRecrawlableJob`）；每个修复拆成独立 Spec 或拆成两个独立 T 编号任务（违背用户「这 22 条是 22 条修复任务」的拍板）。

## R3. 整轮 `result_status` 词表与派生位置（修复 6 / 8）

- **Decision**: 整轮 `result_status` 严格复用 `store_flow_results.py:8` 已定义的 `RESULT_STATUS_VALUES = ("done", "partial", "scraped_only", "missing", "unknown")`，派生顺序固定为：全 `done`→`done`；全 `scraped_only`→`scraped_only`；任一 `partial`→`partial`；任一 `missing`/`unknown`（含空轨道、词表外异常值）→`unknown`；其余混合（`done`+`scraped_only`）→`partial`。派生逻辑放在新后端模块 `flow_result_summary.py`，由 `flow_api.py` 的 `flow_results` 在 `service.get_flow_results` 之后合入返回 dict 顶层。
- **Rationale**:
  - 说明书说「任一 missing/unknown → 未完成」，而既有词表中不代表完成也不代表部分完成（前端 `useDiscoveryResults.ts:304-310` 只把 `done`/`scraped_only` 映射为 `completed`、`partial` 映射为 `completed_with_pending`，其余全部落入 `unknown`）的值就是 `unknown`。用 `unknown` 表示「未完成且不可当完成结论」不会发明词表外新词，也不会让前端误判为完成。
  - 轨道级 `result_status` 已在 `store_flow_results.py:250` 由 `derive_result_status` 算好放在每个 track 上，`flow_result_summary.py` 直接读 `track["result_status"]` 汇总即可，不重复查库。
  - 放在 `flow_api.py` 调用新模块而非 `flow_service.py` 或 `store_flow_results.py`：因为 `flow_service.py` 已 593 行（加代码会破 600 预警线），且 store 层不应反向依赖 service 层的 `WhiteboxService`。
- **Alternatives considered**: 返回 `"incomplete"` 字符串（不在 `RESULT_STATUS_VALUES` 中，破坏 SC-001.4 词表唯一）；修改 `store.get_flow_results` 在 store 层查 `WhiteboxService`（store 反向依赖公共服务层且混合查询职责）；改 `flow_service.get_flow_results`（使 593 行文件越过 600 预警线）。

## R4. `integrity` 的数据结构与整轮最坏聚合（修复 6 / 14 / 15）

- **Decision**: `integrity` 在前端类型中为 `IntegritySnapshot`（`types.ts:123-132`：`{ conclusion, label, degraded?, evidence_complete?, primary_code?, ... }`），**不是字符串**。整轮 `integrity` 返回「`conclusion` 最坏的那一条 `IntegritySnapshot` 完整 dict」；全部轨道无有效结论时返回 `None`（JSON `null`）。优先级按 `conclusion` 比较：`failed > unverifiable > interrupted > partial > empty > succeeded`（`partial` 与 `empty` 显式拆序消除并列歧义；空串/未知 `conclusion` 视为无效不参与；`degraded` 等字段原样保留在最坏那条快照上）。来源（两类并齐，与说明书「task-state/结果快照」一致）：① 有 `result_run_id` 的轨调 `WhiteboxService(store).integrity_for_result(str(result_run_id), ...)`；② 无 `result_run_id` 但有 `screen_run_id`/`scrape_run_id` 的轨调 `WhiteboxService(store).report(owner_kind, owner_id)["integrity"]`（有 `screen_run_id` 用 `screening` 否则 `scrape`，与任务状态白箱报告同源，异常留 debug 日志后跳过）。两类统一按 `conclusion` 取最坏。前端 `fetchCurrentFlowResult` 把整轮 `integrity` 写入 `newer.data.integrity` 与 `merged.integrity`，经 `applyFetchedLatestResult`（:328/:335）落入 `scrapeSnapshot`/`screenSnapshot` 的 `integrity`，最终供 `DynamicIsland` 的 `props.status?.integrity?.conclusion` 与通知详情读取。
- **Rationale**:
  - 源码核实 `whitebox.py:192-214` `integrity_for_result` 返回的就是 `IntegritySnapshot` dict（内部取对应 `result_snapshot` 关联的 screening/scrape 白箱报告 `['integrity']`），与历史详情 `result_history.py` 的白箱读取同源，且封装了按来源找筛选报告的逻辑，优于自己裸拼 task-state。
  - `DynamicIsland.vue:68-69` 明确读 `props.status?.integrity?.conclusion`；若整轮返回字符串会导致前端全部判空失效，因此必须保留完整 dict 结构。
- **Alternatives considered**: 只返回 `conclusion` 字符串（破坏 `IntegritySnapshot` 契约和前端 `.conclusion` 读取）；自写 SQL 查白箱表拼 dict（重复 `WhiteboxService` 已有实现，违反「同一件事只有一处实现」）。

## R5. CSV 导出四段 / 两段与参数互斥规则（修复 1）

- **Decision**: 新建 `webui/result_export.py` 纯函数模块，暴露构建 CSV 行序列的纯函数（输入 jobs、dropped、是否未筛选轮标志），已筛选轮按「匹配 / 不匹配 / 待确认 / 已筛除」输出分组标题行，匹配 `verdict=match`，不匹配含 `not_match`/`mismatch`，待确认含 `uncertain`/空，已筛除为 `dropped`；新增 `verdict` 列，`reason` 取 `verdict_reason`（`dropped` 段取该行 `reason`）。未筛选轮复用同一模块输出的两段旧格式（分组标题文案保持 010 原字面不变，`results_api.py:624-638` 现有标题文本作为基准，不新造标题字面）。`results_api.py` 的 `run_id` 与 `run_ids` 两个导出白名单分支均加 `scraped_only`，`/api/latest-pipeline-result` `run_id` 白名单加 `done` 保留 `succeeded`。
- **Rationale**: 说明书验收要求更新 `test_webui_app_taskrun.py:1152-1169` 精确标题断言。实测现有两段标题字面为不带数量后缀的 `"匹配："` 与 `"不匹配："`（全角冒号、写在 `title` 列）。故已筛选轮四段固定写 `"匹配："`、`"不匹配："`、`"待确认："`、`"已筛除："`；未筛选轮两段严格保留 `"匹配："`、`"不匹配："` 与原两段行构造及 reason 口径（仅表头新增 `verdict` 列），见 `contracts/http-api.md` §1.3。
- **Alternatives considered**: 前端导出后自己分组（违反 SC-006 同源与后端 CSV 权威）；把 `scraped_only` 也强套四段（说明书明确禁止，违背 010）。

## R6. 重抓解决判定与 `isRecrawlableJob` 唯一入口（修复 2 / 3 / 8 / 20）

- **Decision**:
  - `recrawl_target_resolved(update)`：先取 `v = update.get("verdict")`（需 `verdict` 键存在且 `str(v).strip()` 非空）：若 `str(v).strip()` 在 `("match", "not_match", "mismatch")` 返回 `True` 否则返回 `False`；若键不存在或值为 `None`/空串（含纯空白），回退 `bool(str(update.get("jd") or "").strip())`。原函数 `return str(update.get("verdict") or "") in _RESOLVED_RECRAWL_VERDICTS` 逻辑被新分支替代，docstring 同步改准确且函数总行数不增。
  - `isRecrawlableJob(job)` 定义在 `useDiscoveryState.ts`（composable 内）并导出（或经 `useDiscoveryResults` 透传给视图），判定条件固定为：
    1. 当前非 `scraped_only` 结果轨（该岗位所属轨/当前结果的轨道 `result_status` 不是 `"scraped_only"`，整页 `isScrapedOnly` 为 false 时按岗位所属来源/平台结果状态判断）；
    2. 岗位位于当前待确认桶（`partition` 归一后的 `uncertain`）；
    3. 岗位归属结果 run（`job._result_run_id` 或所属轨绑定结果 run，实施时先 Read `recrawlableUncertainCount` 现有 owner 比较字段保持完全一致）严格等于 `resultRunIds[platform]`。
  - `recrawlableUncertainCount`、`uncertainByPlatform`（用于重抓弹窗）、`DiscoveryView` 补抓按钮可见性、重抓发起过滤**全部**复用这一个判定结果；未筛轨岗位因此被自动排除在待确认重抓计数与弹窗之外（但仍留在 `groups.uncertain` 桶列表中？**注意**：说明书修复 8 说「保持四类分桶，只单独标注未筛平台为待筛选；未筛轨岗位从待确认计数与重抓入口拆出」——**这里必须区分两个“待确认”概念**：视觉分桶 `groups.uncertain`（页面四桶之一）与重抓/计数口径的待确认。若把未筛轨岗位留在 `groups.uncertain` 视觉桶里，四桶保持且未筛岗位仍可见；只是 `recrawlableUncertainCount` / 重抓弹窗 `uncertainByPlatform` / 发起集合不含它们，同时顶部「待确认」计数如何显示？说明书原句是「未筛轨岗位从待确认计数与重抓入口拆出（recrawlableUncertainCount / uncertainByPlatform 口径同改）」，括号明确点名了 `recrawlableUncertainCount` 与 `uncertainByPlatform` 这两个计数口径，而视觉四桶 `groups` 不变！因此：**视觉四桶 `groups` 不动，重抓相关计数（`recrawlableUncertainCount`、`uncertainByPlatform`）排除未筛轨，并在混合轨提示条单独显示「未筛平台待筛选 N」**。若 `resultCountsFromPipeline` 的 `pending` 用于胶囊待确认数，保持与 `groups` 视觉桶一致，避免同一屏两个互相矛盾的待确认数字）。
- **Rationale**: 区分「页面四桶视觉分桶」与「可重抓计数口径」，能同时满足说明书「保持四类分桶不塌缩」「recrawlableUncertainCount / uncertainByPlatform 口径同改」和「未筛岗位不整页塞进匹配/不匹配」，避免为拆计数而把未筛岗位藏没或改乱四桶。该区分在 `contracts/ui-and-island.md` 中配具体数字例子写死，实施零歧义。
- **Alternatives considered**: 把未筛岗位从 `groups.uncertain` 移到第五桶（违背「保持四类分桶」与 B-06 展示层不动）；沿用 `track.status` 判未筛（track.status 永远不是 `scraped_only`，说明书已证伪）。

## R7. `fetchMergedLatestResult` 四类返回与全部调用点（修复 7）

- **Decision**: 定义并导出判别联合类型 `FetchLatestOutcome`：
  - `{ kind: "ok"; value: MergedLatestResult }`
  - `{ kind: "empty" }`（真实无结果：`/api/latest-pipeline-result` 明确返回 `has_result: false` 或无 `result`，且 Flow 路径无 payload 的情况按下面细分）
  - `{ kind: "failed" }`（请求异常 catch、网络/服务失败）
  - `{ kind: "stale" }`（主动作废或过期：`requestEpoch !== workflowEpoch`、`scrapeBusy/screenBusy/recrawlBusy` 为 true、活体任务 scrape_task_id 不一致、平台非法、Flow 响应 `flow_id` 不匹配/过期/无 tracks 与 jobs payload 等——**严格按说明书修复 7① 括号列举的分类**：说明书把「Flow 过期或无 payload」明确归入「主动作废或过期」，所以 Flow 路径 `!payload` 或 `flow_id` 不匹配归入 `stale`，而不是 `empty`！）。
  - `fetchCurrentFlowResult` 保持原返回类型还是改？`loadLatestResult`（:215-219）同时调用 `fetchCurrentFlowResult` 和 `fetchMergedLatestResult`，统一让两者内部产出 `FetchLatestOutcome`（`fetchCurrentFlowResult` 的 `catch` 返回 `{ kind: "failed" }` 并保留原有的「同一流程只警告一次」提示行为吗？——说明书修复 7① 规定「主动作废=放弃不弹重试错误；只有请求失败保留现场并提示重试」。`fetchCurrentFlowResult` 现有 `catch` 里已有 `notify("这次的结果没能载入，请稍后重试", "warning")`，保留该处原提示不变，返回 `{ kind: "failed" }` 后由 `returnToLatest` 对 `failed` 分支再做保留现场与重试提示时**避免重复弹两条相同 warning**（契约写死：`returnToLatest` 收到 `failed` 时若 `fetchMergedLatestResult` 内部已提示过则不重复 notify，通过内部标记或让 `returnToLatest` 统一提示而 fetch 层不弹——选定：**fetch 层保持现有 catch 提示行为不动，`returnToLatest` 对 `failed` 不再额外重复弹同文案提示，只保留现场不清空**；若历史/非 Flow 路径原 catch 只 notify 了一次（:565-568），同样复用那次提示，满足「保留现场并提示重试」且不双弹！）。
  - 所有调用点适配：`useDiscoveryResults.ts`（:215-223 `loadLatestResult`、:852 `returnToLatest`）、`useDiscoveryTasks.ts`（:226、:411、:909、:1056、:1081）与 `discoveryDeps.ts:136` 签名；非「回最新」调用点只把原来的 `if (!fetched) return` / `if (fetched)` 改为 `outcome.kind === "ok"` 判断并取 `outcome.value`，其余业务分支原样保留。`DiscoveryView.vue:378` 只是解构未调用，不需改行。
- **Rationale**: 彻底消除「`null` 同时代表无结果/失败/过期」的歧义，同时通过只改 `kind === "ok"` 判断保护其它 6 处调用方的既有行为不被意外改变。
- **Alternatives considered**: 保持 `MergedLatestResult | null` 返回再用模块级变量记录上次失败原因（隐式状态、并发/嵌套调用不安全，且不满足「返回态拆 4 类」契约）。

## R8. 恢复路径与 046 v3 D-15 核对结论（修复 5）

- **Decision**:
  - 给 `restoreRunningTask` 增加可选参数 `{ flowRestore?: boolean }`：当 `flowRestore === true` 时，`restoreRunningTask` 内部只执行恢复进度面板快照所需的水合，但禁止 `pollTask`/完成分支直接 `navigateStep`、禁止弹整轮完成通知、禁止非 `preservePresentation` 的 `setPipelineResult` 覆盖（或由 `pollTask` 中已有的 Flow 归属判断统一接管：`restoreRunningTask` 恢复出并行/Flow 轨道任务时直接走 `attachFlowScreen` / Flow 投影刷新路径，不启动 legacy 独占轮询）。
  - 调用入口两处都改：`useDiscoveryFlowCoordinator.ts:778`（画像切换，`status==="flow"` 传 `{ flowRestore: true }`）和 `useDiscoveryParallelFlow.ts:1160`（初始挂载，`status==="flow"` 传 `{ flowRestore: true }`）；`status==="empty"` 两处均照旧不传参走原 legacy 恢复。
  - `useDiscoveryTasks.ts` `pollTask` 的 screen 分支（:222-278）增加与 scrape 分支（:172-177, :218-221）同构的 Flow 归属特判：Flow 归属的 screen 任务轮询完成后调用 Flow 结果合并/投影刷新，不直接 `setPipelineResult`（或带 `preservePresentation`）、不 `navigateStep("results", { source: "system" })`、不发「AI 筛选完成」整轮通知（这类整轮推进交给 Flow 投影 `useDiscoveryFlowPresentation` / `useIslandNotices` 统一处理）。
  - `useDiscoveryExecution.ts` :208-210 与 :561：当 `resultsPageSeen` / 当前已在 `results` 步且已有 `pipelineResult`（已有结果现场）时，即便有活体 screen 任务也不调 `enterScreenStep()`；由 Flow 投影按解锁水位决定后续原地合流或阶段显示。
- **Rationale**: 源码核实 `restoreRunningTask` 在初始挂载（`useDiscoveryParallelFlow.ts:1160`）和画像切换（`useDiscoveryFlowCoordinator.ts:778`）**两处**都会被调用，只改一处必留另一条抢跳路径；把 `flowRestore` 参数收敛到 `restoreRunningTask` 单一函数内处理，符合「同一件事只有一处实现」。
- **D-15 源码核对证据**（对应 046 v3 spec:207-212 要求）：
  - `interrupted` 词表：`useDiscoveryParallelFlow.ts:74` `UNFINISHED_ROUND_FLOW_STATUSES` 含 `interrupted`，`:79` `NEW_ROUND_LOCKING_FLOW_STATUSES` 仅 `queued/running/paused` 不含 `interrupted`；`discovery.ts:88` `TRACK_PROBLEM_STATUSES = ["failed", "interrupted", "unavailable"]`；`store_flow_core.py:103-109` 注释明确 `interrupted` 无活体工人、有独立汇总分支不冒充 `queued`。
  - 冷启动：`collapseFinishedRoundOnColdStart`（`useDiscoveryFlowCoordinator.ts:727-735`）遇本地有现场/`flow.hasUnfinishedRound`（含 `interrupted`）/任一轨在 `TRACK_PROBLEM_STATUSES`（含 `failed`、`interrupted`）/无轨绑定 `result_run_id` 时全部提前 return 不动；与单平台 `maybeAutoStartNewRound`（`useDiscoveryTasks.ts:1035-1090`）在「有活体/暂停锁新轮、已完成有结果优先原地恢复 04 不自动开新轮」上口径一致，Flow 额外保护「有绑定结果轮且无问题态才归档回 01」。结论：D-15 无需改状态机与冷启动谓词，只需修掉恢复链中 legacy `restoreRunningTask` 与 `pollTask` 的抢跳副作用。
- **Alternatives considered**: 在 coordinator 完全不调 `restoreRunningTask`（会导致 03 进度面板缺少水合快照）；用 `watch` 在跳页后再跳回 04（闪烁且触发 manual hold 锁，副作用大）。

## R9. 收藏/反馈回填与 `rejectedIds` 键结构（修复 19）

- **Decision**:
  - 新建 `webui/result_feedback_backfill.py`：`apply_job_feedback_marks(store, profile_id, jobs) -> None`（原地幂等修改传入的 job dict 列表）。
    - 前置校验与现有一致：`profile_id` 非空且 `store.get_profile(profile_id)` 存在（捕获 `KeyError` 视为无效画像直接返回不报错），`jobs` 为非空 list。
    - **先对每个 dict `job.pop("_marked", None)` 和 `job.pop("_applied", None)` 清理旧值**（关键防残留：原岗位对象若曾被标过 `_marked="interested"`，取消收藏后重拉若不清除会再次带上旧标记或保留旧 dict 引用上的字段——虽然新读 DB 一般是新 dict，但 Flow 投影/缓存场景显式清理最稳妥）。
    - 按现有 `results_api.py:381-435` 完全相同的批量预取（`list_screening_interested`、`list_profile_jobs`、`list_profile_jobs(status="deleted")`、`list_jobs_by_ids`）与匹配键规则（**库侧**取 `stored.get("canonical_url")` 规范化 URL 与去 `.html`/`.htm` 后缀的 slug 集合；**岗位侧**取 `item.get("source_url") or item.get("job_link")` 规范化 URL 比对，或 `str(job_id)` 命中 slug 集合）写入：命中 interested → `job["_marked"] = "interested"`；否则命中 rejected → `job["_marked"] = "rejected"`；命中 applied → `job["_applied"] = True`（`_marked` 与 `_applied` 可同时存在，保持原 `if/elif` + 独立 `if` 语义）。
    - 注释通用化：不写平台品牌名（去掉原 :399 注释里的平台名称，只写「常见网页后缀」），`.html`/`.htm` 通用后缀常量保留；用 `logging_setup.get_logger` 记录非预期异常并返回（不裸 `except: pass`）。
  - 三个入口接入：
    - `results_api.py`（:374-435 原块替换为一行调用，传入该路由原有的 `jobs` 列表变量——保持原接口回填范围完全一致）；
    - `flow_api.py` `flow_results`（`profile_id` 已强制非空；对 `results["tracks"]` 每个 `track["jobs"]` 与 `track.get("dropped", [])` 调用，或直接对 `results["jobs"]` 调用？注意 `store_flow_results.py:57-66` 中 `results["jobs"]` 是各 `track["jobs"]` 的**同一 dict 引用去重拼接**，但 `dropped` 不在 `results["jobs"]` 里——为完整覆盖四桶卡片上的收藏状态，对每个 `track` 分别传 `track["jobs"]` 与 `track.get("dropped")`，重复 dict 幂等无副作用）；
    - `result_history_api.py` `result_history_detail`（`payload` 的 `result` 字段内含 `jobs` 与 `dropped`，见 `result_history.py:213-238`；取 `profile_id = _profile_id_arg()`，对 `payload.get("result", {}).get("jobs")` 与 `dropped` 调 `apply_job_feedback_marks(store, profile_id, ...)`）。
  - 前端 `rejectedIds` 改按「平台 + 轮次」隔离：
    - 保持 `rejectedIds` 在 state 中仍为 `Set<string>` 形态以减少模板 `.has()` 改动面，但 **Set 元素改为复合键 `rejectedKey(platform, resultRunId, jobId)`**（如 `${platform}::${resultRunId}::${jobId}`，由唯一纯函数 `makeRejectedKey` 生成）；或者改为 `Set` 存复合键并提供 `hasRejected(job)` / `toggleRejected` 统一走该纯函数。`DiscoveryView.vue:1093` 模板里有 `rejectedIds.has(jobId(job))` 表达式——为守住 `DiscoveryView.vue` 净行数 ≤0 且不改动 API 语义，**最优契约**：保留 state 的 `rejectedIds: Ref<Set<string>>`，新增 composable 方法 `isJobRejectedMarked(job): boolean`（内部用复合键查 `rejectedIds`），`DiscoveryView.vue:1093` 原表达式 `(rejectedIds.has(jobId(job)) || job._marked === "rejected")` 单行替换为 `isJobRejectedMarked(job) || job._marked === "rejected"`（同行替换、行数不变！）。`jobId(job)` 函数本身一行不改。
    - 复合键里的「轮次」取值优先级：`job._result_run_id || resultRunIds[platform] || (historyMode ? historyRound?.run_id : "") || "current"`（与后端结果归属一致，确保不同轮次不互串）；平台取 `job.platform || resultPlatformFilter`（非法/空平台不串）。
    - 在 `loadLatestResult`（成功应用新轮时）、`enterHistoryRound`（进入历史轮前/后）、`returnToLatest`（真实无结果清空分支与成功切换轮次分支）显式清空/重置 `rejectedIds`（说明书修复 19 明确要求这三处补重置；清空即清空 `rejectedIds.value` 为空 Set，最简且彻底防跨轮误伤）；保留开新一轮（`useDiscoveryTasks.ts:1197`）、切画像（`useDiscoveryState.ts:1343`）、简历分析完成（`useDiscoverySearch.ts:318`）的既有清空点——注意：`useDiscoverySearch.ts:318` 若因改动 `rejectedIds` 类型而不兼容需检查，因我们保持 `rejectedIds` 类型为 `Set<string>` 不变，**`useDiscoverySearch.ts` 完全不需要改**！
- **Rationale**: 保持 `rejectedIds` 的 `Set<string>` 类型不变，可以避免波及 `useDiscoverySearch.ts` 等不在白名单里的文件，也避免大范围改测试 mock；复合键 + 统一 `isJobRejectedMarked` + 三处清空既实现平台+轮次隔离又改动最小。`useDiscoverySearch.ts` 加入核对说明但不列入必改产品文件。
- **Alternatives considered**: 把 `rejectedIds` 改成 `Set` 里嵌套对象或 `Record<platform, Set>`（类型全变，波及 `useDiscoverySearch.ts` 与大量测试 mock）；改 `jobId()` 返回复合 id（说明书明确禁止，会破坏后端 pending 查表）。

## R10. 灵动岛角标、未读与 sink 防抽动的精确语义（修复 11 / 17）

- **Decision（未读与角标）**：界面角标与面板未读唯一来源 = `useIslandNotices` 已导出的 `unreadCount`。打断展示 2.2s 后才 sink 成未读；未沉入打断不计角标。`useIslandCarousel.badgeCount` **保留内部队列长度实现不动**（只改注释说明不再叠加到角标），因此 `useIslandCarousel.spec.ts:130-156` 原样通过；「角标=面板未读」在 `DynamicIsland`/`App` 测试中锁定界面角标，`App.spec.ts` 点名处若断言旧叠加值则按 037 FR-005 更新期望。`clearInterruptQueue()` 只清未沉入队列（不动 `activeLaneIndex`），在全部已读/关闭标已读时同步调用防红点复活。idle 仅非 idle→idle 跃迁清池（自存前态字符串快照）。离开 attention 只清活跃标记不删行，再进同 kind 时重置未读。
- **Decision（sink 防抽动，只采用方案 B）**：队列状态到点立即移除（`activeLaneIndex` 与队列语义不变，`useIslandCarousel.spec.ts:130-172` 原样通过）；视觉位移补偿放在 `DynamicIsland.vue` 渲染层用 `<TransitionGroup>` 或 `motion-v` 布局过渡属性完成。
- **Rationale**: 角标只读 `unreadCount` 既满足 037 FR-005 又不与内部队列测试冲突；状态机不动只加视图布局过渡最稳。
- **Alternatives considered**: 改 `badgeCount` 语义引发 `:130-156` 与 `:130-172` 互斥；sink 延时删队列项影响索引语义。

## R11. 芯片文案、面板文案与去重键的精确统一（修复 12 / 14 / 15 / 16）

- **Decision（芯片与文案）**：`discovery.ts` 共享纯函数读取 `integrity?.conclusion`（`integrity` 为 `IntegritySnapshot` 对象）：
  - 降级态（`conclusion` 非空且非 `succeeded`）：只显示结论文字（沿用既有 label 映射，缺映射用 `integrity.label`），不显示第二颗琥珀芯片，保持非绿样式类（现有 `c-amber` 绑定不动）。
  - 正常完成：胶囊绿芯片 `匹配 M`、琥珀芯片在 `pending>0` 时独立 `待确认 P`；`scraped` 无降级结论时 `待筛选 N` 且 N 取 `results.matched`。
  - 面板 `completedDetail`：正常完成（非降级非未筛）保持原字面不动（`useIslandNotices.spec.ts:27-60` 原样通过不改期望）；降级/`scraped` 结论态走共享结论优先文案。
- **Decision（去重与双胞胎，按说明书字面）**：`paused`/`error`/`completed` 等有状态行的跃迁只由状态层出一行（`completed` `read:true`），**动作层不再发同事件提示**（删 `useDiscoveryTasks.ts` :272-277、:305、:320 与 `useDiscoveryExecution.ts` :1155-1158 的提示调用）。因此无需 `eventKey` 跨类别合并，`IslandNotice.kind` 保持原五种值。`037 FR-009` 由正常发出的普通提示（收藏/导出/保存等）照常入队沉未读继续满足。`Notice` 加可选 `kind`/`round`/`target`（不加 `eventKey`），`noticeDedupeKey` 生成 `kind:round:target`（有 `kind`）或 `tone:message`（无 `kind` 兼容回退）作 10 秒窗口键；普通提示经 `notify` 可选第三参携带 `kind`。
- **Decision（跨轮标题）**：`islandCompletedTitle(input: { kind: string; title: string; round?: string }, currentRoundToken: string): string` 放 `discovery.ts`；当前轮 token 来自 `useIslandNotices` 新导出的 `currentRoundToken`（`sceneStore.roundEpoch`），非当前轮返回 `"上一轮任务已完成"`，当前轮返回 `"本轮任务已完成"`，不改存储 `title`。

## R12. 历史标签投影与重抓保留 tab（修复 21）

- **Decision**: 标签字面严格复用现有词表函数（不新造「待筛选」「未完成」标签）：
  - 抽屉轨道行 `flowTrackStatus` 把传给原 `flowResultBearingStatus` 的第一个参数改为 `(flowTrackHistoryItem(track)?.status || track.result_status || track.status)`（`flowTrackHistoryItem` 用 `track.result_run_id` 查得 `HistoryRoundItem.status`）；流程卡 `flowCardStatus` 第一参数改调 `discovery.ts` 新纯函数 `flowCardResultStatus`（多轨结果轮状态合成规则见 `data-model.md` §2.4）。最终标签仍由现有 `flowStatusLabel`/`historyStatusLabel` 输出（「完成」「部分结果」「已抓取，未筛选」）。
  - 顶部 `historyStatusText`（`useDiscoveryState.ts:601-603`）本就已用 `historyStatusLabel(historyRound.status, ...)` 显示正确结果状态标签，**保持不改**。
  - 重抓完成（`useDiscoveryTasks.ts:915`）非历史分支调 `deps.setPipelineResult` 传 `{ preservePresentation: true }`（先在 `discoveryDeps.ts:135` 补第二参类型，本体 `useDiscoveryResults.ts:130` 已支持该参数）；`historyMode` 下经 `deps` 的历史详情重载入口（在 `discoveryDeps.ts` 接入并接线）原地刷新当前历史轮，不退出历史模式。
- **Rationale**: 复用现有 `historyStatusLabel`/`flowStatusLabel` 遵守 017「标签只有三种」契约且与详情顶部天然同字面；后端轨道 `status` 不改符合 046 B-05。
- **Alternatives considered**: 自造新标签函数造新词（违背 017 词表且与顶部不一致）；改后端轨道 `status`（违背契约）。
