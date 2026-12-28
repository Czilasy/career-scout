---
description: "Task list for 049 结果页与灵动岛 22 项一致性修复"
---

# Tasks: 结果页与灵动岛 22 项一致性修复（049）

**Input**: Design documents from `/specs/049-result-island-fixes/`（`spec.md`、`plan.md`、`research.md`、`data-model.md`、`contracts/`、`quickstart.md`）

**Prerequisites**: `plan.md`（含 File Boundaries 与行数门禁）、`spec.md`（US1–US8、FR-001–FR-025、禁止改动清单）、`research.md`、`data-model.md`、`contracts/http-api.md`、`contracts/ui-and-island.md`

**Tests**: 本特性明确要求 TDD（先写失败测试确认 RED → 最小实现确认 GREEN → 聚焦与相邻回归），每条修复任务内部强制执行测试先行，不另拆成独立的重复 T 编号任务（遵守用户拍板「这 22 条是 22 条修复任务」）。

**Organization**: 按 `spec.md` 的 8 个用户故事（US1–US8）分 Phase 组织，任务号严格按执行顺序递增。每个用户故事完成后即具备独立可测的用户价值切片。

## 全局执行纪律（适用于所有任务）

1. **串行顺序**：严格按 T001 → T002 → … → T022 → T023–T026 顺序执行，不跳号、不并行改代码；T022（修复 18）必须在 T001–T021 全部完成并聚焦验收后单独执行与汇报。
2. **有效测试计数防假绿**：每条后端 `unittest` 命令输出必须含 `Ran <N> tests` 且 `N > 0`；前端 Vitest 输出必须显示 `Tests` 通过数 `> 0`。跑 0 个测试不算 GREEN。
3. **输出重定向位置**：测试日志一律写到系统临时目录（如 `Join-Path $env:TEMP "cs049-T001.log"`），禁止在项目根目录生成任何 `.log` 或临时文件。
4. **文件与行数门禁**：只允许修改 `plan.md` `Allowed files` 与 `New files` 列出的文件；禁止触碰 `plan.md` `Forbidden files`；每次汇报前实测改动文件行数，不得超过 `tasks.md` 每条给定的行数上限。
5. **禁止改动清单保护**：`spec.md` 中「Protected Boundaries（禁止改动清单）」的有意设计绝不当缺陷修改。凡说明书写明「保持通过」的既有测试，实施时**先 Read 原断言**：若与新契约兼容则不改断言且必须全绿；若发现原断言与契约新口径存在说明书未授权的冲突，**立即停下向用户报告冲突点，不静默修改测试断言，也不擅改契约**。只有说明书/本 tasks 明确点名「允许更新期望」的测试才允许改期望值，且必须在注释或汇报中写明依据。
6. **用户故事与修复编号对照**：`FR-0xx` 与说明书「修复 x」一一对应（如 `FR-022` = 修复 22）。每条完成后向用户汇报：任务号 + 对应修复编号、改动文件清单、RED 证据、GREEN 与相邻回归命令及结果（含 Ran N 数）、行数门禁结果、剩余风险。

## File Boundaries

Resolve from `plan.md`（此处为摘要，精确文件级责任与行数以 `plan.md` `File Boundaries` 为准）：

- **Allowed files**: 仅限 `plan.md`「Allowed files（允许修改的既有产品文件）」表格中的 27 个既有产品文件（后端 8 个、前端 19 个）、「允许修改的既有测试文件」列出的后端 10 个/前端 19 个测试文件（外加仅限类型桩适配的受控测试兜底）、以及「New files」表格中的 6 个新文件；实施创建 3 个新后端模块的对应任务内额外允许向 `.specify/memory/constitution.md`「模块地图」末尾各追加 1 行登记。
- **Forbidden files**: `webui/app.py`、`webui/store.py`、`webui/source.py`、`scripts/boss_cdp_raw.py`、`webui/flow_service.py`、`webui/src/components/ParallelPlatformProgress.vue`、`webui/store_pipeline_results.py`、`webui/task_continue_results.py`、`webui/store_flow_core.py`、`webui/whitebox.py`、`webui/whitebox_rules.py`、`AGENTS.md`、`README.md`、`CHANGELOG.md`、版本号文件、`hooks/*`、`tests/test_repo_hygiene.py`、其它 `specs/*` 目录、正式数据库等（完整清单见 `plan.md`）。
- **New files**:
  - `webui/result_export.py`（CSV 分组与行序列化纯规则，T002 创建并在同任务登记模块地图）
  - `webui/flow_result_summary.py`（整轮 `result_status`/`integrity` 汇总规则，T004 创建并在同任务登记模块地图）
  - `webui/result_feedback_backfill.py`（岗位反馈回填共享服务，T021 创建并在同任务登记模块地图）
  - `tests/test_result_export.py`（T002 新建）
  - `tests/test_flow_result_summary.py`（T004 新建）
  - `tests/test_result_feedback_backfill.py`（T021 新建）
- **Reference direction**: 后端 `api → 业务规则/helper → store`（store 不 import helper/api/服务层；`result_feedback_backfill` 接 `store` 参数与 `webui.workbench.normalize_job_link`；`result_export` 由调用方注入 `csv_safe_cell`；`flow_result_summary` 在 API 层调用合入响应）；前端 `views/components → composables → discovery.ts/types.ts/api`。
- **Line gate**: Python ≤800（超线 `recrawl_task.py` 净行数 ≤0 保持 ≤810）；Vue ≤1200（`DiscoveryView.vue` ≤1199、`ResultHistoryDrawer.vue` ≤1159、`DynamicIsland.vue` ≤1051、`App.vue` ≤943，均净行数 ≤0；`pipeline_jobs_api.py` ≤681 净行数 ≤0；`results_api.py` ≤654 目标 ≤600；其余见 `plan.md` 行数表）。

## Verification Gate (task-type aware)

- 开发、调试和返修任务只运行聚焦测试、原失败用例和直接受影响回归；T001–T022 **禁止生成或执行后端全量 `discover`**。
- 同一用户目标的整条交付链全部收敛后，只执行一次最终后端全量（T023），其后依次执行前端全量测试（T024）、`npm run build`（T025）与仓库卫生检查（T026）。
- 最终全量失败后必须保存失败清单（日志在 `$env:TEMP`），只重跑失败用例与受影响范围做聚焦返修；没有相关改动不得再次生成全量任务，重新收敛后才允许最终确认。
- 本特性当前只执行到前置文档与审查，**所有 T001–T026 均保持 `- [ ]` 未勾选状态**，勾选必须发生在真实实施并验证通过之后。

---

## Phase 1: Setup (Shared Infrastructure)

前置初始化已在 SPEC 阶段完成并核实，无新增产品初始化任务：

- 本地主题分支 `049-result-island-fixes` 已创建并处于检出状态（基线 `main` `4776ca3`，分支上无额外提交）。
- Spec Kit 目录 `specs/049-result-island-fixes/` 与 `.specify/feature.json`（`feature_directory = "specs/049-result-island-fixes"`）已由 `create-new-feature.ps1` 配置完成。
- 新模块边界、模块地图待登记文案与行数基线已冻结在 `plan.md`。

---

## Phase 2: Foundational (Blocking Prerequisites)

本特性不设独立的大前置重构批次。被多条共用的基础纯函数/类型各自在其**最早消费的用户故事任务内首建**，后续任务直接引用（避免另起一次性前置批次触碰无关文件）：

- `normalizeResultVerdict`（`webui/src/discovery.ts`）在 T001 首建 → T002（导出）、JobWorkspace 徽章、计数共用。
- 后端整轮 `flow_result_summary.py` 在 T004 首建 → 前端整轮字段读取与 T006 未筛轨道状态判断共用。
- 前端 `isRecrawlableJob` 在 T005 首建于 `useDiscoveryState.ts` → T006（未筛拆出）、T007（重抓三口径）与补抓按钮共用。
- `discovery.ts` 文案/标签纯函数分别在 T008（历史标签）、T018/T019（芯片与文案）首建 → 组件只引用。
- 用户故事之间唯一跨故事代码依赖：T008（US2 修复 21）若在重抓完成处调用 `fetchMergedLatestResult`，T010（US3 修复 7）**必须同步适配该新调用点**（已列入 T010 检查项）；T021（US7 修复 19）改 `results_api.py`/`flow_api.py` 时在 T002/T004 已落代码基础上追加，不覆盖前序改动。

---

## Phase 3: User Story 1 - 导出与结果分桶判定同源 (Priority: P1) 🎯 MVP

**Goal**: 页面 `mismatch` 不再误入待确认，CSV 导出四段与 04 真实判定一致，未筛轮可导出且保留两段文案，`done` 轮可按 run_id 查询，按平台筛选只导出当前平台。

**Independent Test**: 用含 `match`/`not_match`/`mismatch`/`uncertain`/`dropped` 的快照和 `done`/`scraped_only` 状态轮，验证分桶、徽章、计数、四段 CSV、`scraped_only` 导出、`done` 查询与单平台导出参数。

### 本故事任务

- [x] T001 [US1] 修复 22：前端 `mismatch` 归一（修改 `webui/src/discovery.ts`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/components/JobWorkspace.vue`，更新 `webui/src/composables/__tests__/useDiscoveryState.spec.ts`、`webui/src/__tests__/discovery.spec.ts`、`webui/src/components/__tests__/JobWorkspace.spec.ts`）
  - **RED**：在 `webui/src/__tests__/discovery.spec.ts` 补 `mismatch` 进 `unmatched` 分桶断言，在 `useDiscoveryState.spec.ts` 更新 :162-176 期望（`pending` 由 2 改为 1，注释写明依据：`store_pipeline_results.py:47-49` 与 `task_continue_results.py:45-46` 均把 `mismatch` 当 `not_match` 历史别名），在 `JobWorkspace.spec.ts` 补 `mismatch` 显示「不匹配」徽章用例。先运行确认 RED：
    - `Push-Location webui; try { npm test -- src/__tests__/discovery.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts src/components/__tests__/JobWorkspace.spec.ts } finally { Pop-Location }`（预期新断言失败，`Tests` 执行数 >0）
  - **GREEN 要点**：
    - `webui/src/discovery.ts` 新增导出纯函数 `normalizeResultVerdict(v)`（`"mismatch"` → `"not_match"`，其余原样返回），`partitionPipelineResult`（:234-247）用 `normalizeResultVerdict(job.verdict)` 分支（`not_match` 与 `mismatch` 均入 `unmatched`）；检查 `discovery.ts` 内其它按 `verdict` 判标签/分类处一并走归一函数，不重复写第二份映射。
    - `webui/src/composables/useDiscoveryState.ts` `resultCountsFromPipeline`（:2154-2157）与相关 pending 统计调用 `normalizeResultVerdict`，使 `pending` 排除 `mismatch`；同步修正 :2119 附近注释为「pending 排除 mismatch（mismatch 归一 not_match）」。行数 ≤2240。
    - `webui/src/components/JobWorkspace.vue`（:508-511 附近）徽章条件用 `normalizeResultVerdict` 归一后走 `not_match` 徽章分支（import 合并进既有行，行数 ≤856）。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/__tests__/discovery.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts src/components/__tests__/JobWorkspace.spec.ts } finally { Pop-Location }`（全绿，注意 `useDiscoveryState.spec.ts` 中除 :162-176 外的既有用例全部原样通过）
    - 行数检查：`discovery.ts` ≤570、`useDiscoveryState.ts` ≤2240、`JobWorkspace.vue` ≤856。

- [x] T002 [US1] 修复 1：CSV 导出分组 + 白名单补全 + 平台筛选导出（新建 `webui/result_export.py`、`tests/test_result_export.py`，修改 `webui/results_api.py`、`webui/src/composables/useDiscoveryResults.ts`、`.specify/memory/constitution.md` 仅模块地图 1 行，更新 `tests/webui_app/test_webui_app_taskrun.py`、`tests/test_b096_flow_api.py`、`webui/src/composables/__tests__/useDiscoveryResults.spec.ts`）
  - **RED**：
    - 新建 `tests/test_result_export.py` 覆盖 `result_export` 纯规则：四段标题顺序 `匹配：`/`不匹配：`/`待确认：`/`已筛除：`、含 `verdict` 列、`reason` 取 `verdict_reason`（筛除段取 `reason`）不清空、`mismatch` 归 `not_match`、未筛两段保持 `"匹配："`/`"不匹配："`。
    - 在 `tests/webui_app/test_webui_app_taskrun.py` 新增 `done` 状态 `run_id` 查询 `/api/latest-pipeline-result` 用例、`scraped_only` 轮导出返回 200 且为两段标题用例；更新 :1152-1169 `titles` 精确断言为新四段预期（含 fixture 实际岗位落位，先 Read fixture 确认 `匹配岗`/`淘汰岗` 的 verdict 与所在列表）；在 `tests/test_b096_flow_api.py` 更新 :349-377 相关导出断言并补 `scraped_only` / 单 `run_id` 不冲突用例。
    - 在 `webui/src/composables/__tests__/useDiscoveryResults.spec.ts` 更新 :1223-1254 导出用例并补：`resultPlatformFilter !== "all"` 非历史时请求只带单个 `run_id`（不带多 `run_ids`/`platform` 叠加）、`missing_tracks` 按过滤后集合；`filter="all"` 与历史模式维持原多 run 导出。
    - 先运行确认 RED：
      - `uv run python -m unittest tests.test_result_export tests.test_b096_flow_api`（跑目标测试模块属单文件聚焦测试，必须 `Ran N>0` 且新用例失败）
      - `uv run python -m unittest tests.webui_app.test_webui_app_taskrun`（含新用例 RED）
      - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts } finally { Pop-Location }`（新导出断言 RED）
  - **GREEN 要点**：
    - 新建 `webui/result_export.py`（≤800，预计 110–150 行，无平台名）：`build_export_csv(payloads, *, all_scraped_only, safe_cell) -> str` 返回不带 BOM 的 CSV 字符串；表头 `["title","company","salary","location","experience","degree","verdict","reason","job_link"]`，每段无条件写 `title` 为分组标题的行，规则严格按 `contracts/http-api.md` §1.3；`job_link` 取 `canonical_url or source_url`；所有值过 `safe_cell`。
    - `webui/results_api.py`：导入并调用 `build_export_csv`，响应保留 `"\ufeff"` BOM 与 `Content-Disposition` 文件名规则（`results_api.py` 净减行，≤654 目标 ≤600）；导出两处白名单（:546、:583）加 `scraped_only`；`/api/latest-pipeline-result` `run_id` 白名单（:343）加 `done` 保留 `succeeded`。不改 `_integrity_for_run`。
    - 同步在 `.specify/memory/constitution.md`「模块地图」末尾追加一行：`- webui/result_export.py — 结果 CSV 导出分组与行序列化纯规则：按判定四段（含 mismatch 归一）或 010 两段输出标题、判定列与原因（049）`（只追加这 1 行，其它不动）。
    - `webui/src/composables/useDiscoveryResults.ts` `exportResultCsv`（:914-952）：非 `historyMode` 且 `resultPlatformFilter !== "all"` 时取当前平台对应 `resultRunIds[resultPlatformFilter]` 传单个 `run_id`，`missing_tracks` 按过滤后展示集合（`filteredPipelineResult` / 当前展示 parts）计算；`resultPlatformFilter === "all"` 与 `historyMode` 维持原 URL 构造（注意 `DiscoveryView.spec.ts:4003` 既有 URL 断言保持通过）。
  - **GREEN 与聚焦回归**：
    - `uv run python -m unittest tests.test_result_export tests.webui_app.test_webui_app_taskrun tests.test_b096_flow_api`（全部 `OK`，新用例全过）
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`（全绿；T010 未做前 `fetchMergedLatestResult` 测试保持原样）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 行数检查：`results_api.py` ≤654（目标 ≤600）、`DiscoveryView.vue` 未动仍为 1199、`useDiscoveryResults.ts` ≤1300。

**Checkpoint**: US1 独立完成，导出与页面判定 100% 同源，`mismatch` 不再被当待确认。建议向用户做 US1 批次汇报并暂停确认（或按用户指定节奏继续）。

---

## Phase 4: User Story 2 - 待确认、未筛选与重抓全链路一致 (Priority: P1)

**Goal**: 重抓结果不假成功；整轮状态与完整性只由后端派生；补抓按钮只露给可重抓待确认；未筛轨用 `result_status` 识别且混合轨不塌缩、单独标注；重抓入口/弹窗/发起同源；重抓保 tab、历史重抓刷新且历史标签一致；后端未筛快照防重、时间真实且随本 Flow 归档不串流程。

**Independent Test**: 跑 `tests.test_recrawl_task`、`tests.test_flow_result_summary`、`tests.test_b096_flow_api`、`tests.test_result_rounds`、`tests.test_scrape_only_store`、`tests.test_b096_flow_history` 与前端 `useDiscoveryResults`/`useDiscoveryState`/`useDiscoveryTasks`/`DiscoveryView`/`discoveryResultSource` 等 spec，覆盖说明书修复 2/6/3/8/20/21 与修复 9 的全部验收场景。

### 本故事任务

- [x] T003 [US2] 修复 2：重抓 `jd`+`uncertain` 不假成功（仅修改 `webui/runners/recrawl_task.py` 的 `recrawl_target_resolved` 函数体与 docstring，测试改 `tests/test_recrawl_task.py`）
  - **RED**：在 `tests/test_recrawl_task.py` 新增用例：重抓返回 `{"jd": "非空 JD", "verdict": "uncertain"}` 时 `recrawl_target_resolved` 为 `False`、任务汇总 `recrawl_status == "partial"` 且消息含「重抓完成，但仍有 1 个岗位待确认」（复用现有 :315-373 测试夹具构造方式）；补 `verdict=""`/`None` 且 `jd` 非空仍返回 `True` 用例。运行 `uv run python -m unittest tests.test_recrawl_task -v`（确认 `Ran N>0` 且新用例因断言失败而 RED）。
  - **GREEN 要点**：只改 `webui/runners/recrawl_task.py` `recrawl_target_resolved`（:23-33）函数体与 docstring，**模块顶部常量等其它任何行一律不改**（已核实 `_RESOLVED_RECRAWL_VERDICTS` 常量含解决值集合，直接复用）：`raw_verdict = update.get("verdict")`；若 `raw_verdict is not None and str(raw_verdict).strip() != ""`，返回 `str(raw_verdict).strip() in _RESOLVED_RECRAWL_VERDICTS`；否则回退 `bool(str(update.get("jd") or "").strip())`。docstring 改为如实说明判定优先级。函数与全文件净行数 ≤0（文件 ≤810 行）。
  - **GREEN 与聚焦回归**：
    - `uv run python -m unittest tests.test_recrawl_task -v`（全部通过，含 :204-219 与 :315-373）
    - 检查 `git diff -- webui/runners/recrawl_task.py` 仅含该函数改动，行数 ≤810。

- [x] T004 [US2] 修复 6：整轮 `result_status` 与 `integrity` 后端派生、前端只读整轮字段（新建 `webui/flow_result_summary.py`、`tests/test_flow_result_summary.py`，修改 `webui/flow_api.py`、`webui/src/composables/useDiscoveryResults.ts`、`webui/src/composables/useDiscoveryParallelFlow.ts`、`.specify/memory/constitution.md` 仅模块地图 1 行，更新 `tests/test_b096_flow_api.py`、`webui/src/composables/__tests__/useDiscoveryResults.spec.ts`、`webui/src/composables/__tests__/useDiscoveryParallelFlow.spec.ts`）
  - **RED**：
    - 新建 `tests/test_flow_result_summary.py` 覆盖：① 整轮 `result_status` 五条优先级全部组合分支（全 done、全 scraped_only、含 partial、含 missing/unknown、空轨道、done+scraped_only、partial+missing）；② 整轮 `integrity` **两类来源**：有结果轮取结果快照完整性 + **无结果轮但有 `screen_run_id`/`scrape_run_id` 的失败/中断轨的 task-state 同源白箱报告完整性（如 `failed`/`interrupted`）也计入并压过兄弟轨 `succeeded`**；优先级 `failed > unverifiable > interrupted > partial > empty > succeeded`；返回完整 `conclusion`/`label` dict；全无效返回 `None`。
    - 在 `tests/test_b096_flow_api.py` 新增 HTTP `/api/flows/<flow_id>/results` 返回顶层 `result_status` 与 `integrity`（dict 含 `conclusion`）断言。
    - 在 `useDiscoveryResults.spec.ts` 补整轮字段只读后端整轮值（不被单轨代表）、快照 `integrity` 不为 `null`、`syncRestoredRoundCounts` 读 task-state 后不丢 `integrity` 用例。运行确认 RED：
      - `uv run python -m unittest tests.test_flow_result_summary`（`Ran N>0`，新用例失败）
      - `uv run python -m unittest tests.test_b096_flow_api`（新 HTTP 断言失败）
      - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryParallelFlow.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - 新建 `webui/flow_result_summary.py`（≤800、无平台名、不 import 任何 `*_api`/`flow_service`）：`derive_round_result_status(statuses)` 纯函数、`pick_worst_integrity(integrities)` 纯函数、`summarize_flow_results(store, results)`。收集完整性：有 `result_run_id` 调 `WhiteboxService(store).integrity_for_result(...)`；无 `result_run_id` 但有 `screen_run_id`/`scrape_run_id` 调 `WhiteboxService(store).report(owner_kind, owner_id)["integrity"]`（有 `screen_run_id` 用 `"screening"` 否则 `"scrape"`），异常用 `get_logger(__name__).debug` 留痕后跳过不裸吞。
    - `webui/flow_api.py` `flow_results`（:125-140）：`results = {**results, **summarize_flow_results(ctx.store, results)}` 后返回（兼容后续 T021 回填叠加）。
    - `.specify/memory/constitution.md` 模块地图末尾追加 `flow_result_summary.py` 1 行（与 `plan.md` 文案一致）。
    - `useDiscoveryParallelFlow.ts`：`FlowResultsProjection`（:54-63）补 `result_status?: string; integrity?: IntegritySnapshot | null`；先 Read :691-706 确认 `fetchFlowResults` 完整返回 `results` dict（若只挑字段则补上这两键）。
    - `useDiscoveryResults.ts`：`CurrentFlowResultsFetcher`（:63-69）与默认 `apiRequest` 内联类型（:582-589）补 `result_status?`/`integrity?`；`fetchCurrentFlowResult` 把整轮 `payload.result_status` 与 `payload.integrity` 写入 `newer.data.result_status`/`newer.data.integrity` 与 `merged.integrity`（供 :304 与 :328/:335 读取）；`metadataPart`（:673-684）不再用单轨代表整轮状态；`syncRestoredRoundCounts`（:365-456）拉取 task-state 后把 `integrity` 写回对应快照不丢弃。
  - **GREEN 与聚焦回归**：
    - `uv run python -m unittest tests.test_flow_result_summary tests.test_b096_flow_api tests.test_b096_flow_store`
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryParallelFlow.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 行数检查：`flow_api.py` ≤260、`useDiscoveryResults.ts` ≤1300、`useDiscoveryParallelFlow.ts` ≤1210。

- [x] T005 [US2] 修复 3：共享 `isRecrawlableJob` 首建 + 补抓注释、按钮可见性与兜底文案（修改 `webui/pipeline_jobs_api.py`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/composables/useDiscoveryResults.ts`、`webui/src/views/DiscoveryView.vue`，测试改 `webui/src/composables/__tests__/useDiscoveryState.spec.ts`、`webui/src/composables/__tests__/useDiscoveryResults.spec.ts`、`webui/src/views/__tests__/DiscoveryView.spec.ts`，回归 `tests/healthy_pipeline/test_pipeline_convergence_unified.py` 与 `tests/webui_app/test_webui_app_taskrun.py`）
  - **RED**：
    - 在 `useDiscoveryState.spec.ts` 新增 `isRecrawlableJob` 与 `recrawlableUncertainCount` 用例：归属 run 等于 `resultRunIds[platform]` 且在待确认桶、非 `scraped_only` → true 且计数包含；只读轨（owner 不等）/非待确认/未筛轨 → false 且不计入。
    - 在 `DiscoveryView.spec.ts` 新增补抓按钮可见性用例：只读轨/非待确认岗位隐藏按钮，有结果轮的可重抓待确认岗位显示按钮。
    - 在 `useDiscoveryResults.spec.ts` 针对 :1157 同步兜底分支补 `uncertain` 不显示为「不匹配」的用例（先 Read :1145-1170 定位该分支所属函数，按该函数现有测试构造输入）。
    - 运行 `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryState.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }` 确认新用例 RED（执行 Tests >0）。
  - **GREEN 要点**：
    - `webui/pipeline_jobs_api.py:342-346` docstring 改为如实描述「为当前待确认岗位走共享重抓任务（补抓 JD 并触发 AI 重判；无 AI 或画像为空时按共享重抓逻辑暂停并告警），不跨 tab，与 /api/job-detail 共用 ctx.job_detail_lock 串行化」（docstring 总行数不增，文件 ≤681 行）；接口与 409 代码零改动。
    - `webui/src/composables/useDiscoveryState.ts` 定义并导出 `isRecrawlableJob(job)`（唯一实现，条件严格按 `contracts/ui-and-island.md` §1：当前非历史只读、有归属结果 run、`owner === resultRunIds[platform]`、verdict 归一为 `uncertain`、非 `scraped_only` 轨；owner 字段名先 Read 现有 `recrawlableUncertainCount` 比对字段保持一致）；`recrawlableUncertainCount`（:1217-1222）改为基于同一判定过滤计数。行数 ≤2240。
    - `webui/src/views/DiscoveryView.vue` 从 `useDiscoveryState` 既有解构行合并取出 `isRecrawlableJob`，将 :1095 补抓按钮 `v-if` 单行替换为 `!historyMode && !isScrapedOnly && isRecrawlableJob(job)`（不含 `!job.jd`，净行数 0，文件 ≤1199 行）。
    - `webui/src/composables/useDiscoveryResults.ts` 修正 :1157 同步兜底分支：`uncertain` 不再落入显示「不匹配」分支（按 verdict 精确映射 match→匹配 / not_match、mismatch→不匹配 / uncertain→待确认）。行数 ≤1300。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryState.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`
    - `uv run python -m unittest tests.healthy_pipeline.test_pipeline_convergence_unified tests.webui_app.test_webui_app_taskrun`（验证补抓 409 pending-only :86-94 与既有 `/jd` 用例通过；`Ran N>0`）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T006 [US2] 修复 8：聚合页「待筛选」改读 `result_status`、混合轨四桶+单独标注、拆出未筛重抓计数（修改 `webui/src/composables/useDiscoveryResults.ts`、`webui/src/composables/useDiscoveryTasks.ts`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/views/DiscoveryView.vue`，测试改 `webui/src/composables/__tests__/useDiscoveryResults.spec.ts`、`webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/composables/__tests__/discoveryResultSource.spec.ts`、`webui/src/views/__tests__/DiscoveryView.spec.ts`，回归 `webui/src/views/__tests__/DiscoveryScrapeOnly.spec.ts`）
  - **RED**：
    - 新增混合轨测试（一轨 `result_status="done"`、另一轨 `result_status="scraped_only"` 且 `status="done"`）：断言页面保持四类分桶（不整页塌缩成单一「待筛选」页）、未筛平台出现单独标注文案「<平台显示名>待筛选 N，去筛选」、`recrawlableUncertainCount` 与重抓 `uncertainByPlatform` 不含未筛轨岗位、失败轨仅有抓取岗位（B-04 #2）仍留在待确认视觉桶。
    - 在 `discoveryResultSource.spec.ts`（现有 :73-79 测试旁）补 SC-001.4 结构断言：源码扫描生产代码（排除 `__tests__`/`*.spec.ts`），断言 `useDiscoveryResults.ts` 与 `useDiscoveryTasks.ts` 中判断未筛的分支不再读取 `data.status === "scraped_only"` 或 `track.status` 推结果状态（按改造后的具体行/表达式写稳健的 AST 或正则断言，避免误伤无关合法 `status` 读取）。
    - 运行 `Push-Location webui; try { npm test -- src/composables/__tests__/discoveryResultSource.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryScrapeOnly.spec.ts } finally { Pop-Location }` 确认新用例 RED。
  - **GREEN 要点**：
    - `useDiscoveryResults.ts` :283 与 `useDiscoveryTasks.ts` :230 判断 `scraped_only` 改用轨道 `result_status === "scraped_only"`（字段若来自 `newer.data` 或 track 投影，取该对象已有的 `result_status` 字段，先 Read 上下文确认）；`useDiscoveryResults.ts:636` 不再把 `track.status` 塞进结果状态语义字段，`status` 与 `result_status` 各归其位，整轮状态只读 T004 后端整轮 `result_status`。全轨 `scraped_only`（或单平台未筛）才走 B038 单一「待筛选」页。
    - `useDiscoveryState.ts` 让 `uncertainByPlatform`（:1207-1213，重抓弹窗分组）也基于 `isRecrawlableJob` 过滤（与 T005/T007 同一函数，不在本任务复制第二份条件；`useDiscoveryTasks.ts` 重抓弹窗若另传原始待确认列表，在本任务或 T007 统一对齐为 recrawlable 列表，保持 T007 完成后三处完全一致）。`isRecrawlableJob` 对「非 scraped_only 轨」的判断改为读轨道 `result_status`（而非旧 `status`），使 T005 的 helper 与新口径天然一致。
    - `DiscoveryView.vue`：复用结果页现有提示条/工具行 DOM 与类名（不新增 `<style>` 规则），在检测到混合轨（存在 `result_status==="scraped_only"` 轨且同时存在其它非 `scraped_only` 轨）时渲染 `<平台显示名>待筛选 <N>，去筛选` 提示与去筛选动作；脚本变量合并进既有解构行，**净行数 ≤0，文件 ≤1199 行**。平台显示名复用既有平台名映射，不在模板/树干写死特例分支。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/discoveryResultSource.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryScrapeOnly.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 行数检查：`DiscoveryView.vue` ≤1199、`useDiscoveryResults.ts` ≤1300、`useDiscoveryTasks.ts` ≤1330、`useDiscoveryState.ts` ≤2240。

- [x] T007 [US2] 修复 20：重抓按钮/弹窗/发起三套口径统一 + `has-pending-capsule`（修改 `webui/src/composables/useDiscoveryTasks.ts`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/views/DiscoveryView.vue`，测试改 `webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/composables/__tests__/useDiscoveryState.spec.ts`、`webui/src/views/__tests__/DiscoveryView.spec.ts`）
  - **RED**：构造说明书验收场景「一个平台有只读待确认（无结果轮/owner 不匹配）、另一平台有可重抓待确认」：断言 `recrawlableUncertainCount`、重抓弹窗使用的平台分组计数与实际发起提交的 job id 集合三者数量与成员完全一致（只含可重抓集合，不含只读岗位）；断言 `has-pending-capsule` 类名绑定依据 `recrawlableUncertainCount`。运行前端三个 spec 确认 RED：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - `useDiscoveryTasks.ts` 重抓弹窗分组（:763-768）与发起过滤（:774-789）统一使用 recrawlable 集合（直接消费 `isRecrawlableJob` / `uncertainByPlatform` 过滤后的 recrawlable 分组，保证弹窗数 = 发起数）；**保留 `chooseRecrawlPlatform`（:834-838）原样不改**。
    - `useDiscoveryState.ts` 若 `uncertainByPlatform` 在 T006 未完全切到 recrawlable 口径，在此任务统一收口到 `isRecrawlableJob`，保证只有一处可重抓过滤实现。
    - `DiscoveryView.vue:1003` `'has-pending-capsule'` 改为 `!historyMode && resultLoaded && !isScrapedOnly && recrawlableUncertainCount > 0`（单行替换，净行数不变，≤1199）。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T008 [US2] 修复 21：历史标签一致、重抓保 tab、历史模式重抓后刷新（修改 `webui/src/discovery.ts`、`webui/src/components/ResultHistoryDrawer.vue`、`webui/src/composables/useDiscoveryTasks.ts`、`webui/src/composables/discoveryDeps.ts`，测试改 `webui/src/__tests__/discovery.spec.ts`、`webui/src/components/__tests__/ResultHistoryDrawer.spec.ts`、`webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/views/__tests__/DiscoveryView.spec.ts`；顶部 `historyStatusText` 本已正确只回归不改）
  - **RED**（一次按正确词表写死，GREEN 后绝不回改 RED 期望）：
    - `discovery.spec.ts` 测 `flowCardResultStatus` 合成状态值（全 `done`→`"done"`、含 `partial` 或混合→`"partial"`、全 `scraped_only`→`"scraped_only"`、无结果轮轨→`fallbackFlowStatus`），并测现有 `historyStatusLabel` 词表不变（`done`→`"完成"`、`partial`→`"部分结果"`、`scraped_only`→`"已抓取，未筛选"`）。
    - `ResultHistoryDrawer.spec.ts` 补：轨道 `track.status="done"`、其绑定结果轮 `flowTrackHistoryItem(track)` 的 `status="partial"` 时，轨道行与流程卡标签显示 **`"部分结果"`**（与点进详情后顶部标签字面一致）而非「完成」。
    - `useDiscoveryTasks.spec.ts` 补：非历史模式重抓完成调用 `deps.setPipelineResult` 第二参带 `{ preservePresentation: true }`（保留当前 `activeCategory`）；`historyMode=true` 时重抓完成调用 `deps` 历史详情重载入口原地刷新当前历史轮且不退出 `historyMode`。
    - 运行 `Push-Location webui; try { npm test -- src/__tests__/discovery.spec.ts src/components/__tests__/ResultHistoryDrawer.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }` 确认新用例 RED（执行 `Tests` 数 >0）。
  - **GREEN 要点**：
    - `discovery.ts` 新增 `flowCardResultStatus(tracks, fallbackFlowStatus)`（规则见 `data-model.md` §2.4，输出喂现有 `flowResultBearingStatus`，不自造标签文字）。文件 ≤570。
    - `ResultHistoryDrawer.vue`：`flowTrackStatus`（:247-249）传给原 `flowResultBearingStatus` 的第一参数改为 `(flowTrackHistoryItem(track)?.status || String(track.result_status || "") || track.status)`（`FlowHistoryTrack` 若未声明 `result_status` 用类型断言读取，不新增 import 行），其余两个参数与外层调用原样不动；`flowCardStatus`（:253-260）第一参数改调 `flowCardResultStatus(...)`，输出仍交 `flowResultBearingStatus`/`flowStatusLabel` 渲染。import 合并既有行、模板不动，**净行数 ≤0（≤1159 行）**。
    - `discoveryDeps.ts`：① :135 `setPipelineResult` 签名改为 `(result: PipelineResult, opts?: { preservePresentation?: boolean }) => void`（按 key 绑定函数引用，类型放宽即透传，`setPipelineResult` 本体已支持该参数）；② 在 Tasks 消费接口加入当前历史轮重载入口（复用 Results 的 `enterHistoryRound` 或其无参包装）并在本文件 `wireDiscoveryDeps` **合并既有行接线**（先 Read 接口与接线段确认名称，文件 ≤325 行）。本任务不改 `notify` 类型（T016 处理）。
    - `useDiscoveryTasks.ts`（:909-916）：非历史分支 `deps.setPipelineResult(fetched.merged, { preservePresentation: true })` 保留 `activeCategory`；`historyMode` 为 true 时调 `deps` 历史详情重载入口刷新 `historyRound`/`historyDetail`（顶部 `historyStatusText` 随之自动更新），不退出 `historyMode`、不重置页签。本处 `fetchMergedLatestResult` 返回值处理由 T010 统一适配。文件 ≤1330。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/__tests__/discovery.spec.ts src/components/__tests__/ResultHistoryDrawer.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`（含 `DiscoveryView.spec.ts:6252-6265` 通过）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`


- [x] T009 [US2] 修复 9：未筛快照防重、真实 `created_at` 与 Flow 游离未筛归档（修改 `webui/result_rounds.py`、`webui/store_scrape_only_mixin.py`、`webui/store_flow_results.py`，测试改 `tests/test_result_rounds.py`、`tests/test_scrape_only.py`、`tests/test_scrape_only_store.py`、`tests/test_b096_flow_history.py`）
  - **改前只读确认（不重新审计）**：先 Read `webui/result_rounds.py:200-310` 与 `webui/store_scrape_only_mixin.py:40-100` 确认未筛快照写入/查重函数签名、可见轮类型集合与来源抓取 run 关联列名（`scrape_run_id` 或来源列），再按实际列名写 SQL/查询条件，不猜字段名。
  - **RED**：
    - 在 `tests/test_result_rounds.py` 新增：同来源/流程已存在精筛完成可见轮（或部分完成可见轮）时再次补存 `scraped_only` 不新增重复可见轮（防重覆盖所有可见轮类型，不只查未筛轮）；既有纯重复未筛补存幂等测试保持通过。
    - 在 `tests/test_scrape_only_store.py`（或 `tests/test_scrape_only.py`）新增：补存发生在抓取结束之后若干时间时，落库行的 `created_at` 等于该轮真实抓取时间（`started_at`/传入真实抓取时间），不等于补存当下 `_now()`。
    - 扩充 `tests/test_b096_flow_history.py:98-121` 归档用例：**只新增**「本 Flow 某轨 `scrape_run_id` 派生、未绑定到任何 `result_run_id` 的游离 `scraped_only` 快照在 `archive_flow_results` 后一并归档」断言；保留原有「绑定 `result_run_id` 快照归档」断言与「别的 Flow 快照不归档」断言不动；另加一条「未绑定但属于别的 Flow 抓取 run 的 `scraped_only` 快照不被本 Flow 归档」反向断言。
    - 运行确认 RED（新防重/时间/归档断言失败，且原有归档保护断言仍绿）：
      - `uv run python -m unittest tests.test_result_rounds tests.test_scrape_only_store tests.test_scrape_only tests.test_b096_flow_history`（确认 `Ran N>0` 且新用例失败）
  - **GREEN 要点**：
    - `webui/result_rounds.py` `save_scraped_only_round` 及其查重 helper（:214-299 附近）：把防重查询的可见轮过滤条件从「仅未筛状态」扩为「该来源/流程所有可见轮状态集合」（复用文件内已有可见状态常量或集合，不硬编码第二份冲突词表）；返回结构与幂等语义保持调用方兼容；文件 ≤350 行。
    - `webui/store_scrape_only_mixin.py`（:40-100 未筛写入处）：`created_at` 使用显式传入的 `created_at` 或该轮真实 `started_at`（真实抓取时间），不再使用补存时刻 `_now()`；`started_at`/`finished_at` 不变；文件 ≤360 行。
    - `webui/store_flow_results.py` `archive_flow_results`（:77-104）：在原 `result_ids`（各轨绑定 `result_run_id`）之外，查询 `profile_id` 相同、`record_kind` 为未筛结果快照、`status` 为 `scraped_only`、`archived_at IS NULL` 且来源抓取 run 落在本 Flow 各轨 `scrape_run_id` 集合内、且该快照 id 未出现在任何轨道 `result_run_id` 中的游离未筛快照，并入 `result_ids` 后走原有 `UPDATE screening_runs SET archived_at = ?, updated_at = ? ...` 统一归档逻辑（一条流程只归档自己的快照）；不修改历史数据列与 schema；文件 ≤320 行。全部修改只在 store 层用 `self` 方法/SQL，不 import 任何 API 或 service 模块。
  - **GREEN 与聚焦回归**：
    - `uv run python -m unittest tests.test_result_rounds tests.test_scrape_only_store tests.test_scrape_only tests.test_b096_flow_history tests.test_b096_flow_store`（全部 `OK`，`Ran N>0`）
    - 行数检查：`result_rounds.py` ≤350、`store_scrape_only_mixin.py` ≤360、`store_flow_results.py` ≤320。

**Checkpoint**: US2 完成，待确认/未筛/重抓全链路一致。向用户汇报 US2（T003–T009）并核对 `git diff --stat` 确认无禁改文件。

---


---

## Phase 5: User Story 3 - 回最新与刷新/冷启动恢复不丢现场 (Priority: P1)

**Goal**: `fetchMergedLatestResult` 返回 4 类可判别状态，回最新只在真实无结果时清空落 01，失败/作废保留现场，成功后 `resultRunIds` 完整恢复；并行 screen 恢复不抢跳，04 刷新不被拉回 03，两处恢复入口统一 Flow 归属。

**Independent Test**: `useDiscoveryResults.spec.ts`、`DiscoveryHistoryMode.spec.ts`、`useDiscoveryTasks.spec.ts`、`useDiscoveryExecution.spec.ts`、`useDiscoveryFlowCoordinator.spec.ts`、`useDiscoveryParallelFlow.spec.ts` 全部通过新增恢复/回最新场景与原锁定用例。

### 本故事任务

- [x] T010 [US3] 修复 7：`fetchMergedLatestResult` 拆 4 类返回 + `returnToLatest` 保留现场/`resultRunIds` 恢复（修改 `webui/src/composables/useDiscoveryState.ts`、`webui/src/composables/useDiscoveryResults.ts`、`webui/src/composables/useDiscoveryTasks.ts`、`webui/src/composables/discoveryDeps.ts`，测试改 `webui/src/composables/__tests__/useDiscoveryResults.spec.ts`、`webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/views/__tests__/DiscoveryHistoryMode.spec.ts`）
  - **RED**：
    - 在 `useDiscoveryResults.spec.ts` 补：`fetchMergedLatestResult` 对真实无结果（`has_result:false`）返回 `{ kind: "empty" }`、接口 reject 返回 `{ kind: "failed" }`、epoch 变化/busy/平台非法/Flow 无 payload 返回 `{ kind: "stale" }`、正常返回 `{ kind: "ok", value }`；`returnToLatest` 遇到 `failed` 保留当前历史 `pipelineResult`/`historyMode` 且不落 01（`activeStep` 不变）、`stale` 静默保持现场、`empty` 清空落 01、成功恢复双平台 `resultRunIds`（使重抓 `recrawlableUncertainCount` 与双平台导出 run 标识恢复）。
    - 更新 `useDiscoveryResults.spec.ts:1302`、:1336 现有 `fetchMergedLatestResult()` 返回断言以匹配新返回类型（契约字段结构变化，属允许适配）。
    - 同步把 `useDiscoveryTasks.spec.ts` 中所有 `fetchMergedLatestResult: vi.fn(async () => null)` 与返回对象的 mock 更新为对应 `{ kind: "empty" }` 或 `{ kind: "ok", value: ... }` 类型（先改测试桩使其类型符合新契约但断言保持原业务期望，再观察新功能用例 RED）。`DiscoveryHistoryMode.spec.ts:133-137` 原用例保留作为 `empty` 锁定。
    - 运行确认 RED（新 4 类分支与保留现场断言失败）：
      - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - `webui/src/composables/useDiscoveryState.ts`：在 `MergedLatestResult`（:2068）旁导出 `FetchLatestOutcome` 判别联合（类型按 `data-model.md` §3.1）。
    - `webui/src/composables/discoveryDeps.ts:136`：`fetchMergedLatestResult` 返回类型改为 `Promise<FetchLatestOutcome>`（type import 合并进既有行）。
    - `webui/src/composables/useDiscoveryResults.ts`：
      - `fetchMergedLatestResult`（:463 起）与内部 Flow 分支返回值按 `data-model.md` §3.2 精确分类（Flow 路径由 `fetchCurrentFlowResult` 提供或包装成 `FetchLatestOutcome`：`!payload`/`flow_id` 不匹配/过期为 `stale`，`catch` 为 `failed` 且保留原有同流程只 warning 一次提示，成功为 `ok`；单平台接口 `!data?.has_result || !data.result` 为 `empty`，其余 epoch/busy/活体 scrape_task 不一致/平台非法为 `stale`，`apiRequest` catch 为 `failed`）。
      - `loadLatestResult`（:215-223）只在 `outcome.kind === "ok"` 时取 `outcome.value` 继续原校验与 `applyFetchedLatestResult`；导出返回处的 `fetchMergedLatestResult` 导出类型同步。
      - `returnToLatest`（:847-898）：先保留 `liveStep` 现有判断；仅 `kind === "empty"` 走原清空并落 01；`kind === "failed"` 保留现场返回（fetch 层已提示的沿用原提示，不重复弹第二条同文案，若无提示则补一条重试提示）；`kind === "stale"` 直接 return 保持现场；`kind === "ok"` 先拉后清并应用，应用前后通过既有唯一 `setResultRunId` helper 确保 `resultRunIds` 写回（如 `applyFetchedLatestResult` 内已写回则核验其覆盖当前 `fetched.value` 两平台，若因先 `resetResultRunIds` 后未触发写回导致缺失，在 apply 后用 `setResultRunId` 显式恢复对应平台 run id）。
    - `webui/src/composables/useDiscoveryTasks.ts` 适配全部调用点（:226、:411（去掉旧的 `(fetched: MergedLatestResult | null)` 显式标注或改为 `FetchLatestOutcome` 推断）、:909、:1056、:1081）以及 T008 在重抓完成（:909-915）或历史刷新中新增/改过的 `fetchMergedLatestResult` 调用点：统一 `if (outcome.kind !== "ok") ...` 走原 `!fetched` 分支，`const fetched = outcome.value` 继续原逻辑，**且必须保留 T008 已加的 `{ preservePresentation: true }` 第二参不丢失**，其余分支行为零外溢。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts src/views/__tests__/DiscoveryView.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`（若报出受控兜底白名单内其它测试文件的 `fetchMergedLatestResult` mock 类型错误，仅做 `{ kind: ... }` 桩包装适配并在汇报中逐文件列出，不改业务断言）

- [x] T011 [US3] 修复 5：并行恢复不抢跳、04 刷新留 04、两处恢复入口 Flow 归属（修改 `webui/src/composables/useDiscoveryTasks.ts`、`webui/src/composables/useDiscoveryExecution.ts`、`webui/src/composables/useDiscoveryFlowCoordinator.ts`、`webui/src/composables/useDiscoveryParallelFlow.ts`，测试改 `webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/composables/__tests__/useDiscoveryExecution.spec.ts`、`webui/src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts`、`webui/src/composables/__tests__/useDiscoveryParallelFlow.spec.ts`）
  - **RED**：补以下用例并确认 RED：
    1. `pollTask` 恢复一个归属当前 Flow 的 `screen` 任务并跑到完成：不直接调用不带 `preservePresentation` 的 `setPipelineResult`、不调用 `navigateStep("results", { source: "system" })`、不发「AI 筛选完成」整轮通知，而是触发 Flow 投影/合并结果刷新。
    2. `restoreRunningTask({ flowRestore: true })` 恢复 screen 任务时只水合进度快照，不触发上述跳页/整轮通知。
    3. 04 已有 `resultLoaded`/`resultsPageSeen` 且活体筛选任务存在时走 `useDiscoveryExecution` 恢复路径，不调用 `enterScreenStep`（不回到 `screen` 步）。
    4. `useDiscoveryParallelFlow` 初始挂载恢复 `status==="flow"` 时调 `restoreRunningTask` 携带 `{ flowRestore: true }`，`status==="empty"` 时不传参；`useDiscoveryFlowCoordinator` 画像切换恢复 `status==="flow"` 时同样携带 `{ flowRestore: true }`。
    - 运行 `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryExecution.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts src/composables/__tests__/useDiscoveryParallelFlow.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - `useDiscoveryTasks.ts`：`pollTask` screen 分支（:222-278）补齐与 scrape 分支同构的 Flow 归属特判（复用/对齐现有 `flowOwnedScrape`/`attachFlowScreen` 判断模式）：Flow 归属下完成只刷新 Flow 投影与合并结果，不直接跳 `results`、不发整轮完成 notify；非 Flow 单平台恢复保持原逻辑。`restoreRunningTask` 增加可选参数 `{ flowRestore?: boolean }`：`flowRestore` 为 true 时水合面板进度快照但不走会抢跳的跳页/通知副作用，配合 `pollTask` 的 Flow 归属特判保证双重防护。
    - `useDiscoveryExecution.ts`（:208-210 与 :561 附近）：当用户已在结果页/已有结果现场（`resultsPageSeen`/`resultLoaded` 且 `pipelineResult` 存在或 `activeStep === "results"`）时，不因活体 screen 任务调 `enterScreenStep()` 拉回 03；由 Flow 投影正常解锁/原地合流；领先轨完成提前进 04（046 v2 D-08）逻辑不动。
    - `useDiscoveryFlowCoordinator.ts`：`options.restoreRunningTask` 类型（:81）改为 `(opts?: { flowRestore?: boolean }) => Promise<unknown>`；:777-779 改为 `options.restoreRunningTask(status === "flow" ? { flowRestore: true } : undefined)`。
    - `useDiscoveryParallelFlow.ts`：`deps` 类型声明中 `restoreRunningTask` 签名同步可选参数；:1159-1162 改为 `await deps.restoreRunningTask(status === "flow" ? { flowRestore: true } : undefined)`。
    - 冷启动收场（`collapseFinishedRoundOnColdStart`）与 D-15 状态谓词**不改**（按 T011 核对已满足口径）。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryExecution.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts src/composables/__tests__/useDiscoveryParallelFlow.spec.ts src/composables/__tests__/useDiscoveryFlowPresentation.spec.ts } finally { Pop-Location }`（`useDiscoveryFlowPresentation.spec.ts` 为只读相邻回归，不修改该文件）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 行数检查：`useDiscoveryFlowCoordinator.ts` ≤905、`useDiscoveryParallelFlow.ts` ≤1210、`useDiscoveryTasks.ts` ≤1330、`useDiscoveryExecution.ts` ≤1370。

**Checkpoint**: US3 完成，回最新不丢现场、恢复不抢跳。向用户汇报 T010–T011。

---

## Phase 6: User Story 4 - 灵动岛实时进度与提示跳转边界 (Priority: P1)

**Goal**: 灵动岛进度/终态/失败落点/计数接 Flow 聚合事实，新并行轮清旧成绩；纯提示点击不跳转不锁 manual hold；历史期后台有活任务时提醒按 `historyMode` 缓冲。

**Independent Test**: `useDiscoveryState.spec.ts`、`useIslandNotices.spec.ts`、`App.spec.ts`、`DynamicIsland.spec.ts`、`useDiscoveryIslandBridge.spec.ts` 与 coordinator spec 通过下列新用例与旧锁定测试。

### 本故事任务

- [x] T012 [US4] 修复 4：灵动岛接 Flow 聚合进度与终态/落点/计数（修改 `webui/src/composables/useDiscoveryState.ts`、`webui/src/composables/useDiscoveryFlowCoordinator.ts`（仅新并行轮清旧结果与实时轨道投影 watch，不改通知池结构），测试改 `webui/src/composables/__tests__/useDiscoveryState.spec.ts`、`webui/src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts`；`useIslandNotices.spec.ts` 只读回归）
  - **RED**：在 `useDiscoveryState.spec.ts` 通过 `state.setFlowIslandTracks(...)` 注入实时轨道事实补：
    - 一轨 `status="done"` 一轨 `status="running"` → 胶囊 running（非 completed），`done` 为 active 轨之和、所有 active 轨 `total` 均有效时 `total` 为 active 轨之和（部分 total 缺失只显 done），active 轨有筛选阶段则 phase `screening` 否则 `scraping`；
    - **一轨 `status="failed"` 另一轨 `status="running"`（active）→ 胶囊仍为 `attention`**（不被 active 吞掉）；`paused` 同理；同时有 failed 与 paused 优先 failed；
    - 失败轨 `stage="scrape"` → `stuckAt` 为 `"scrape"`（落 02）；`stage="screen"` → `"screen"`（落 03）；`stage` 缺省但 `hasScreenRun=true` → `"screen"` 否则 `"scrape"`；
    - 全部轨道终态且无 failed/paused 才 completed，且计数与当前平台筛选后结果一致。
    - 在 `useDiscoveryFlowCoordinator.spec.ts` 补新并行轮启动清旧 `pipelineResult`/`resultLoaded`（保留草稿）与实时轨道 watch 投影调用用例。运行 `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryState.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }` 确认 RED。
  - **GREEN 要点**：
    - `useDiscoveryState.ts`：按 `contracts/ui-and-island.md` §5.1 新增 `flowIslandTracks` ref、`setFlowIslandTracks` setter（挂入返回对象并在重置 `flowLiveWorker` 处同步清空）；`roundStatusPayload` 在 `flowIslandTracks.value.length > 0` 时严格按 **`attention（failed 优先于 paused，不被 active 吞）> running（active 聚合进度与 phase）> completed（全终态、过滤后计数）`** 派生（去掉兄弟轨 active 对失败的阻断），`stuckAt` 按 §5.2 `stage`/`hasScreenRun` 规则传入 `capsuleNavigationMeta`（去硬编码 `"screen"`）。树干无平台名；不改 036 实时优先于历史顺序；无 `flowIslandTracks` 事实时走原单平台分支不动。行数 ≤2240。
    - `useDiscoveryFlowCoordinator.ts`：新并行轮启动处（:665-689 附近）调用 state setter 清 `pipelineResult`（置 null）与 `resultLoaded`（置 false，若缺公开 setter 在 `useDiscoveryState.ts` 允许行数内补设并导出）；在 :320 `flowLiveWorker` watch 旁新增 watch 把 `flowPresentation` 暴露的实时轨道列表映射为 `FlowIslandTrackFact[]` 调 `state.setFlowIslandTracks`（字段映射按契约 §5.1，合并行控制增量）。行数 ≤905。本任务不改 `useIslandNotices.ts` 与标题/未读逻辑。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryState.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts src/composables/__tests__/useIslandNotices.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/__tests__/App.spec.ts } finally { Pop-Location }`（后三个测试文件只读回归）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T013 [US4] 修复 10：纯提示 `target:"none"` 不跳转、不锁自动推进（修改 `webui/src/types.ts`、`webui/src/composables/useIslandCarousel.ts`、`webui/src/composables/useIslandNotices.ts`（仅 `IslandNoticeTarget` 别名与 `round` 不覆盖规则）、`webui/src/App.vue`、`webui/src/components/DynamicIsland.vue`、`webui/src/composables/useDiscoveryIslandBridge.ts`，测试改 `webui/src/__tests__/App.spec.ts`、`webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/composables/__tests__/useDiscoveryIslandBridge.spec.ts`）
  - **RED**：
    - `App.spec.ts` **走两参通知真实链路**（如触发 `toggleInterest` 发出的 `deps.notify("已取消收藏", "info")` 等价入参）：断言未传 `target` 的 `info`/`success` 提示归一为 `target:"none"`，未传 `target` 的 `warning`/`error` 归一为 `"task"`，显式 `target` 优先；点击面板中该无去向行后未发出导航请求且 `navigationManualHold` 未置 true。
    - `DynamicIsland.spec.ts` 点击 `target:"none"` 的 `IslandNotice` 行：断言 **DynamicIsland wrapper 未 emit `"navigate"`** 且触发关闭请求；`useDiscoveryIslandBridge.spec.ts` 补 `"none"` 短路用例，:49-63 旧映射测试不动且通过。
    - 运行 `Push-Location webui; try { npm test -- src/__tests__/App.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useDiscoveryIslandBridge.spec.ts } finally { Pop-Location }` 确认新用例 RED（**不在 `IslandNoticePanel.spec.ts` 断言 `navigate`**，该组件只 emit `row-click`）。
  - **GREEN 要点**：
    - `types.ts`：导出 `NoticeTarget = "task" | "results" | "attention" | "reminders" | "none"`；`Notice` 加可选 `target?: NoticeTarget`、`kind?: string`、`round?: string | number | null`（不加 `eventKey`）；不改 `IslandNavTarget`。文件 ≤660。
    - `useIslandNotices.ts`：`IslandNoticeTarget`（:62）改为 `export type IslandNoticeTarget = NoticeTarget;`（type import `NoticeTarget` 合并既有行），使 `IslandNotice.target` 支持 `"none"` 且与 `Notice.target` 同源；`sinkInterrupt`（:265）与 `pushNotice`（:274）的 `round` 改 `notice.round || currentRound()`（`currentRoundToken` 留 T017 加）。文件 ≤340。
    - `useIslandCarousel.ts`：`IslandInterruptContent.target`（:48）改 `NoticeTarget`（或同一联合字面，type import 合并），注释说明 `"none"` 无去向；`badgeCount` 注释留 T015。文件 ≤250。
    - `App.vue` `showNotice`：计算 `const target = next.target ?? (next.tone === "info" || next.tone === "success" ? "none" : "task");` 并把 :561 `content` 中 `target: "task"` 改为 `target`（必须在 :553-554 覆盖 `tone` 变量之前用 `next.tone` 判定或直接用 `next.tone`，确保琥珀映射规则不变的情况下拿到正确目标）；合并行保持 `App.vue` **净行数 ≤0（≤943）**。
    - `DynamicIsland.vue` `onRowClick`（:406-412）首行加 `if (notice.target === "none") { requestClose(); return; }`（紧凑写法净行数 ≤0，≤1051），非 `"none"` 走原逻辑。
    - `useDiscoveryIslandBridge.ts`：入口对 `"none"` 显式短路返回（局部参数类型允许 `"none"`），保留 `"task"` 与全部旧映射，文件 ≤105。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/__tests__/App.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useDiscoveryIslandBridge.spec.ts src/components/__tests__/IslandNoticePanel.spec.ts src/composables/__tests__/useDiscoveryState.spec.ts } finally { Pop-Location }`（后两个 spec 只读回归不改）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T014 [US4] 修复 13：历史期灵动岛缓冲判定扩 `historyMode`（修改 `webui/src/App.vue`、`webui/src/composables/useIslandNotices.ts`、`webui/src/composables/useDiscoveryState.ts`（仅在 `historyMode` meta 需补传时），测试改 `webui/src/__tests__/App.spec.ts`、`webui/src/composables/__tests__/useIslandNotices.spec.ts`）
  - **RED**：补用例：`historyMode === true` 且后台有活任务导致 capsule `scope` 为 `"platform"` 时，push 新打断进入缓冲队列 `historyPendingInterrupts` 而非立即弹出；随后 **`scope` 保持 `"platform"` 不变、仅 `historyMode` 从 `true` 变为 `false`** 时也必须触发 flush 把缓冲项逐条放出（专测 `App.vue:129-136` 只 watch `scope` 导致不 flush 的漏洞）；同时验证 `scope === "history"` 旧路径仍缓冲、`historyMode === false` 实时轮正常弹出。运行：
    - `Push-Location webui; try { npm test -- src/__tests__/App.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - `App.vue` `pushInterruptOrDefer`（:121-127）与 `useIslandNotices.ts`（:154-159）：入队缓冲判定改为 `Boolean(historyMode) || scope === "history"`（`useIslandNotices` 从已携带的 `capsuleNavigationMeta` / payload `historyMode` 读取，先 Read 确认 meta 字段名，若缺 `historyMode` 才在 `useDiscoveryState.ts:1065-1071` meta 对象中补 `historyMode: historyMode.value` 同名字段）。**同时必须改 `App.vue:129-136` 的 flush watch**：watch 源改为同时监听 `scope` 与 `historyMode`（如 `() => [roundStatus.value?.scope, historyModeValue]`），回调内若 `(scope === "history" || 当前 historyMode)` 或缓冲为空则 return，否则照常 flush——保证 `historyMode` true→false 即使 `scope` 不变也立即 flush。上述改动合并进既有行/去掉多余空行抵消，`App.vue` 保持净行数 ≤0。
    - `roundStatusPayload` 派生顺序不改（036 SC-010 保留）。行数：`App.vue` ≤943（净行数 ≤0）、`useIslandNotices.ts` ≤340、`useDiscoveryState.ts` ≤2240。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/__tests__/App.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

**Checkpoint**: US4 完成。向用户汇报 T012–T014。

---

## Phase 7: User Story 5 - 灵动岛未读、去重与跨轮标题 (Priority: P2)

**Goal**: idle 只在跃迁时清池；角标恒等于面板未读、dismiss 后不复活；离开 attention 再进入重新提醒；双胞胎通知删除动作层重复提示（状态层出一行），不同事件同文案不互吞；跨轮旧 completed 标题显示上一轮。

**Independent Test**: `useIslandNotices.spec.ts`、`useIslandCarousel.spec.ts`、`App.spec.ts`、`DynamicIsland.spec.ts`、`IslandNoticePanel.spec.ts` 新旧用例按契约通过。

### 本故事任务

- [x] T015 [US5] 修复 11：未读提醒三件套（修改 `webui/src/composables/useIslandNotices.ts`、`webui/src/composables/useIslandCarousel.ts`、`webui/src/components/DynamicIsland.vue`、`webui/src/App.vue`（仅在 dismiss 清理需接线时），测试改 `webui/src/composables/__tests__/useIslandNotices.spec.ts`、`webui/src/__tests__/App.spec.ts`、`webui/src/components/__tests__/DynamicIsland.spec.ts`）（`webui/src/composables/__tests__/useIslandCarousel.spec.ts` 为只读回归文件不修改）
  - **RED**：
    - 补「非 idle→idle 跃迁清池，但连续 idle→idle（仅切平台/改筛选改变 capsule 引用）不清池、不丢未读」用例。
    - 角标等式测试写在 `DynamicIsland.spec.ts` 与 `App.spec.ts`（断言界面角标值 == 面板未读数）：展示中未沉入项不计角标、沉入未读计入角标、全部已读/关闭标已读后角标为 0，且残余未沉入打断稍后不 sink 出红点复活。说明书点名的 `App.spec.ts:683`、:972-1011 若断言旧「含队列长度」角标期望，按新等式更新其角标期望并注释 037 FR-005；`useIslandCarousel.spec.ts:130-156` 因 `badgeCount` 保持内部队列语义而**原样通过不改**。
    - 补「error/paused 出现后离开 attention（恢复）再进入相同故障 → 重新未读提醒；而持续处于同一 attention 不重复刷未读；旧 error/paused 行保留并存不自动删（:88-105 测试保持通过）」用例。
    - 运行 `Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts src/__tests__/App.spec.ts src/components/__tests__/DynamicIsland.spec.ts } finally { Pop-Location }` 确认新断言 RED。
  - **GREEN 要点**：
    - `useIslandNotices.ts`：watch（:213-224）记录上一次 capsule.state（用模块闭包变量或 `watch` 第二参数 `oldVal`——注意 `watch` 源是 capsule 对象时 `oldVal` 可能是同一对象引用，所以**必须自己存上一次 `state` 字符串快照变量**，初始 `undefined` 首次不触发 idle 清池），仅 `prev === "idle"` 之外且当前为 `"idle"`（且保留原 `clearAll` 的跨轮/恢复既有豁免条件）时调用 `clearAll()`。upsert（:128-142）除内容比较外，维护 attention 活跃标记 Map：离开 `attention` 时标记非活跃但不删行，再次进入同 kind `attention` 时强制更新并把 `read` 重置为未读。导出供角标读取的未读计数（或复用已有未读派生）。
    - `useIslandCarousel.ts`：`badgeCount` **保持队列长度实现不动**，只把 :17-18 与 :64-65 注释改为「内部未沉入打断项数，不再叠加到界面角标（角标统一等于 `unreadCount`）」；新增 `clearInterruptQueue()`（只清未沉入打断队列，不动主 lane 与 `activeLaneIndex`）并导出。文件 ≤250。
    - `DynamicIsland.vue`：总未读/角标（:147-150 附近）去掉加轮播队列长度项，只等于面板未读条数（`unreadCount` 同源），**净行数 ≤0（≤1051）**。
    - `App.vue`：在全部已读与关闭面板标已读回调内合并既有表达式同步调 `clearInterruptQueue()`，净行数 ≤0（≤943），保证关闭后红点不复活。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts src/__tests__/App.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/components/__tests__/IslandNoticePanel.spec.ts } finally { Pop-Location }`（含 `useIslandNotices.spec.ts:88-105` 通过）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T016 [US5] 修复 12：双胞胎通知消除与事件级去重（修改 `webui/src/discovery.ts`、`webui/src/App.vue`、`webui/src/composables/useDiscoveryWorkflow.ts`（仅 `notify` 第三参透传）、`webui/src/composables/discoveryDeps.ts`（仅 `notify` 类型）、`webui/src/composables/useDiscoveryFlowCoordinator.ts`（仅 `options.notify` 类型如需）、`webui/src/composables/useDiscoveryTasks.ts`（删指定状态跃迁 `notify`）、`webui/src/composables/useDiscoveryExecution.ts`（删 :1155-1158 提示）、`webui/src/composables/useDiscoveryResults.ts`（代表普通提示传 `kind`），测试改 `webui/src/composables/__tests__/useIslandNotices.spec.ts`、`webui/src/__tests__/App.spec.ts`、`webui/src/composables/__tests__/useDiscoveryTasks.spec.ts`、`webui/src/composables/__tests__/useDiscoveryExecution.spec.ts`、`webui/src/composables/__tests__/useDiscoveryResults.spec.ts`）
  - **RED**：
    - 补「一次暂停只出一条」「完成不重复」端到端用例（驱动真实暂停/完成经过动作层与状态层后）：面板对应 `kind` 行**恰好 1 行**，且**没有因动作层状态提示产生额外轮播打断入队**（不只数面板行）。
    - 补「同文案不同事件不被吞」：10 秒内发两条 `message` 相同但 `kind` 不同（如 `"interest"` 与 `"export"`）的 `Notice`，断言两条均未被吞；发同 `kind` 同轮次重复提示在 10 秒内被去重。
    - 回归 `037 FR-009`（发出的普通 Notice 入队沉未读）既有用例全部通过。运行 `Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/App.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryExecution.spec.ts } finally { Pop-Location }` 确认新断言 RED。
  - **GREEN 要点**（严格按说明书「动作层不再发同事件提示」，不做轮播合并补丁）：
    - `discovery.ts` 新增 `noticeDedupeKey(n: Notice): string`（`n.kind` 非空 → `` `${n.kind}:${String(n.round ?? "")}:${String(n.target ?? "")}` ``；否则 `` `${n.tone}:${n.message}` ``）。文件 ≤570。
    - 动作层删除状态跃迁重复 `notify`（只删提示调用，保留相邻状态清理、`historyStore` 刷新与 `showLoginGuide` 等副作用）：① `useDiscoveryTasks.ts` 删 :272-277（完成提示）、:305（暂停提示）、:320（失败提示）三处 `deps.notify`；② `useDiscoveryExecution.ts` 删 :1155-1158 完成提示，保留 :1160 `catch` 异常提示。这些跃迁行统一由 `useIslandNotices` 状态层出（`completed` 保持 `read:true`）。
    - 普通提示去重元数据透传：`useDiscoveryWorkflow.ts:448` `notify` 单行加可选第三参 `meta?: Partial<Notice>` 透传 `{ message, tone, ...meta }`（净行数 ≤0，≤485）；`discoveryDeps.ts:72` 与 `useDiscoveryFlowCoordinator.ts:70` 的 `notify` 类型签名同步加可选第三参（合并行）；`useDiscoveryResults.ts` 代表普通提示（收藏 :1072、导出成功）调 `notify` 时传第三参 `{ kind: "interest" }` / `{ kind: "export" }`（不改这两处提示文案与 tone，文件 ≤1300）。
    - `App.vue` `showNotice` 10 秒去重键（:555）改调 `noticeDedupeKey(next)`（import 合并既有行，净行数 ≤0 ≤943）。
    - 测试调整规则：若 `useDiscoveryTasks.spec.ts`/`useDiscoveryExecution.spec.ts` 有专门断言上述被删 4 处旧动作层 `notify` 必发的旧期望，按说明书修复 12 明确改法同步更新为「动作层不发同事件提示、状态层出通知」并注释依据；`037 FR-009` 入队沉未读保护测试必须原样通过，若 FR-009 测试本身冲突无法由状态层满足则停下报告用户。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/App.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryExecution.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T017 [US5] 修复 16：跨轮旧 completed 标题渲染期派生（修改 `webui/src/discovery.ts`、`webui/src/composables/useIslandNotices.ts`、`webui/src/components/IslandNoticePanel.vue`、`webui/src/components/DynamicIsland.vue`、`webui/src/App.vue`（仅模板标签行尾透传属性与合并行），测试改 `webui/src/components/__tests__/IslandNoticePanel.spec.ts`、`webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/composables/__tests__/useIslandNotices.spec.ts`）
  - **RED**：
    - `IslandNoticePanel.spec.ts` 补：传 `{ kind: "completed", title: "本轮任务已完成", round: "round-old", ... }` 与 `currentRoundToken="round-new"` 时渲染标题为「上一轮任务已完成」；`round` 等于当前轮或缺省时为「本轮任务已完成」。`DynamicIsland.spec.ts` 补透传后同样正确。
    - `useIslandNotices.spec.ts` 补 `currentRoundToken` 与传入轮次 ref 同步断言；`:27-44` 与 :521-535 原断言不改。运行 `Push-Location webui; try { npm test -- src/components/__tests__/IslandNoticePanel.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }` 确认 RED。
  - **GREEN 要点**：
    - `discovery.ts` 导出纯函数（签名与 `data-model.md` 一字不差）：`islandCompletedTitle(input: { kind: string; title: string; round?: string }, currentRoundToken: string): string`——`input.kind === "completed" && input.round && currentRoundToken && input.round !== currentRoundToken` → `"上一轮任务已完成"`，否则 → `"本轮任务已完成"`。文件 ≤570。
    - `useIslandNotices.ts`：`IslandNoticesApi` 与返回对象增加 `currentRoundToken: computed(currentRound)`（内部复用 :112 `currentRound()` 即 `sceneStore.roundEpoch`；`completed` 行已有 `round: currentRound()` 不改）。文件 ≤340。
    - `IslandNoticePanel.vue`：props 加可选 `currentRoundToken?: string`（合并行），completed 标题渲染改调 `islandCompletedTitle(row, props.currentRoundToken ?? "")`，文件 ≤300。
    - `DynamicIsland.vue` 与 `App.vue`：经标签已有属性行与类型行合并透传当前轮 token（`DynamicIsland.vue` ≤1051、`App.vue` ≤943，均净行数 ≤0）。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/components/__tests__/IslandNoticePanel.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/App.spec.ts } finally { Pop-Location }`（`App.spec.ts` 只读回归）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`


**Checkpoint**: US5 完成。向用户汇报 T015–T017。

---

## Phase 8: User Story 6 - 灵动岛芯片文案与轮播面板 (Priority: P2)

**Goal**: 绿芯片只写匹配 M、琥珀芯片独立写待确认 P 且不重复；降级结论只显结论不染绿；胶囊与面板文案同源、scraped 不绕过结论；sink 不抽动、同 kind 新通知在上且不加条数上限。

**Independent Test**: `DynamicIsland.spec.ts`、`useIslandNotices.spec.ts`、`IslandNoticePanel.spec.ts`、`useIslandCarousel.spec.ts`、`discovery.spec.ts` 全部通过。

### 本故事任务

- [x] T018 [US6] 修复 14：两色芯片独立与结论降级（修改 `webui/src/discovery.ts`、`webui/src/components/DynamicIsland.vue`，测试改 `webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/__tests__/discovery.spec.ts`）
  - **RED**：
    - 在 `DynamicIsland.spec.ts` 新增两个用例：① `pending>0` 且 `integrity` 缺失时，页面只有 1 处「待确认 P」（琥珀芯片独立显示），绿芯片文本恰为「匹配 M」（不含「待确认」）；② `pending>0` 且 `integrity.conclusion="succeeded"` 时，绿芯片「匹配 M」与琥珀芯片「待确认 P」同时存在（修复琥珀消失）。
    - 补 `partial`/`unverifiable` 降级态只显示结论芯片且 class 不含 `c-green` 用例。
    - 在 `discovery.spec.ts` 补共享芯片文案纯函数单测。
    - 先 Read 说明书点名保持通过的 `DynamicIsland.spec.ts:136-147`、:149-159、:660-681、:708-737 原断言：确认哪些锁定合并 key/降级结论/两色结构；若其中有断言「无 integrity 时绿芯片含待确认」的旧错误字面（与新口径直接冲突且非说明书点名保留），先停下记录并在汇报中说明，不盲目硬凑。运行 `Push-Location webui; try { npm test -- src/components/__tests__/DynamicIsland.spec.ts src/__tests__/discovery.spec.ts } finally { Pop-Location }` 确认新用例 RED。
  - **GREEN 要点**：
    - `webui/src/discovery.ts` 新增共享芯片/文案派生纯函数（见 `research.md` R11 签名设计，接收 `integrity: IntegritySnapshot | null` 读 `conclusion`），返回绿文本、是否显示琥珀、琥珀文本、结论文字与是否降级。行数 `discovery.ts` ≤570。
    - `webui/src/components/DynamicIsland.vue`（:128-137 `completedSummary` 与 :587-599 模板）：用共享纯函数 computed 替代本地拼接，绿芯片文本只取匹配部分、琥珀芯片 `v-if` 条件改为非降级且 `pending>0`、文本取琥珀 `待确认 P`；保留 `completedValueTransition` 合并 key 绑定表达式不动；**净行数 ≤0（文件 ≤1051 行）**。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/components/__tests__/DynamicIsland.spec.ts src/__tests__/discovery.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T019 [US6] 修复 15：胶囊与面板文案同源、scraped 结论优先（修改 `webui/src/discovery.ts`、`webui/src/components/DynamicIsland.vue`、`webui/src/composables/useIslandNotices.ts`，测试改 `webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/composables/__tests__/useIslandNotices.spec.ts`、`webui/src/__tests__/discovery.spec.ts`）
  - **RED**：补同源测试：同一轮输入在降级（`partial`/`unverifiable`）时胶囊文本与面板 `completed` 详情都包含相同结论文案（如「部分完成」/「无法确认」），面板不再只显示「匹配 M · 待确认 P」；`scraped` 态在带降级 `integrity` 结论时胶囊与面板都显示结论文字而非硬编码「待筛选 N」，无降级结论时保持正常「待筛选 N」同源数字。运行确认 RED：
    - `Push-Location webui; try { npm test -- src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/discovery.spec.ts } finally { Pop-Location }`
  - **GREEN 要点**：
    - `webui/src/discovery.ts` 扩展现有共享文案纯函数（复用 T018 函数，不另建第二套文案映射）支持 `isScrapedOnly`/`phase` 与 pending 数字，保证胶囊与面板同调一处。
    - `DynamicIsland.vue` `completedSummary`/`scraped` 分支（:128-137、:587 附近）改读该纯函数结果，**净行数 ≤0（≤1051 行）**。
    - `useIslandNotices.ts`（:91-96 `completedDetail`）：**仅**在降级结论或 `scraped` 态时改用共享纯函数结论优先文案；正常完成（非降级、非未筛）详情保持原有字面不动，`useIslandNotices.spec.ts:27-60` **原样保持通过、不修改其期望**；`scraped` 无降级结论时显示「待筛选 N」且 N 取 `results.matched`（与面板现有取数完全一致）。行数 ≤340。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/discovery.spec.ts } finally { Pop-Location }`
    - 核对说明书点名 `DynamicIsland.spec.ts:188-196`、:660-681 与 `useIslandNotices.spec.ts:27-60` 结果并在汇报中逐项说明。
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

- [x] T020 [US6] 修复 17：轮播 sink 防抽动 + 面板同 kind 时间倒序（修改 `webui/src/components/DynamicIsland.vue`、`webui/src/components/IslandNoticePanel.vue`、`webui/src/composables/useIslandCarousel.ts`（仅当内部槽位注释需同步），测试改 `webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/components/__tests__/IslandNoticePanel.spec.ts`）（`webui/src/composables/__tests__/useIslandCarousel.spec.ts` 为只读回归不修改）
  - **RED**：
    - 在 `IslandNoticePanel.spec.ts` 构造两条同 `kind`（如两条 `error`）不同 `at`（旧的后 push 入数组或先 push 新的）通知，断言面板渲染顺序为 `at` 大者（新的）在上，且不同 `kind` 仍按 `KIND_ORDER` 排，且超过若干条（如 30 条）仍全部渲染无截断。
    - 在 `DynamicIsland.spec.ts` 补 lane 列表外层使用 `<TransitionGroup>`（或 motion-v `layout` 布局过渡）包裹以支持移除位移补偿的结构断言（不断言 jsdom 里无法测量的真实像素动画，只断言过渡容器/tag 与 key 稳定存在）。
    - 运行 `Push-Location webui; try { npm test -- src/components/__tests__/IslandNoticePanel.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts } finally { Pop-Location }` 确认 RED。
  - **GREEN 要点**：
    - `IslandNoticePanel.vue` 排序比较器（:43、:51-57 附近）增加同 `kind` 分支：`return Number(b.at || 0) - Number(a.at || 0)`；`KIND_ORDER` 顺序不动；不加 `slice` 上限。文件 ≤300 行。
    - `DynamicIsland.vue` lane 列表渲染（:619-632 附近）：把外层普通容器改为 `<TransitionGroup>`（保持原 tag/class，仅加过渡属性或 name）或给现有 motion 元素补布局过渡 prop（先 Read 模板现有标签选最小行数方案），利用 `motion-v` 或 Vue 内建过渡实现移除项时其余项平滑补位；队列 `sink` 在 `useIslandCarousel.ts` 保持到点立即移除（不改状态机与 `activeLaneIndex` 语义，`useIslandCarousel.spec.ts:130-172` 全部原样通过）。`DynamicIsland.vue` **净行数 ≤0（≤1051 行）**。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/components/__tests__/IslandNoticePanel.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts src/__tests__/App.spec.ts } finally { Pop-Location }`
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`

**Checkpoint**: US6 完成。向用户汇报 T018–T020。

---

## Phase 9: User Story 7 - 收藏与不感兴趣记忆、可撤销且不串平台 (Priority: P2)

**Goal**: 最新结果、Flow 结果、历史详情三处后端统一回填 `_marked`/`_applied`，取消收藏/撤销不感兴趣重拉不残留；前端合流不丢标记；`rejectedIds` 按平台+轮次隔离并在切轮/回最新重置，`jobId()` 语义不变。

**Independent Test**: 新建 `tests.test_result_feedback_backfill` 及 `tests.test_result_history`、`tests.test_b096_flow_api` 相关用例，与前端 `useDiscoveryResults.spec.ts`、`DiscoveryHistoryMode.spec.ts` 通过。

### 本故事任务

- [x] T021 [US7] 修复 19：三入口反馈回填共享 helper + `rejectedIds` 平台+轮次键（新建 `webui/result_feedback_backfill.py`、`tests/test_result_feedback_backfill.py`，修改 `webui/results_api.py`、`webui/flow_api.py`、`webui/result_history_api.py`、`.specify/memory/constitution.md` 仅模块地图 1 行，以及前端 `webui/src/composables/useDiscoveryResults.ts`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/views/DiscoveryView.vue`，测试改 `tests/test_result_history.py`、`tests/test_b096_flow_api.py`、`tests/webui_app/test_webui_app_taskrun.py`（仅新增用例）与 `webui/src/composables/__tests__/useDiscoveryResults.spec.ts`、`webui/src/views/__tests__/DiscoveryView.spec.ts`、`webui/src/views/__tests__/DiscoveryHistoryMode.spec.ts`）
  - **RED**：
    - 后端在 `tests/test_result_feedback_backfill.py`、`tests/test_result_history.py`、`tests/test_b096_flow_api.py` 补：
      1. 预置某岗位为收藏、另一岗位为不感兴趣（`status="deleted"`）、再一岗位 `applied_at` 非空：分别请求 `/api/latest-pipeline-result`、`/api/flows/<flow_id>/results`、`/api/result-history/<run_id>`，三者返回对应岗位 `_marked`/`_applied` 完全一致。
      2. 先收藏 → 读取确认 `_marked="interested"` → 调 `/api/pipeline/jobs/interest/cancel` 取消收藏 → 再读取最新/Flow/历史详情：`_marked` 不再是 `"interested"`（无残留）；撤销不感兴趣后重拉同理。
      3. 回填 helper 单元测试：传入已带旧 `item["_marked"]="interested"` 的 dict 但库内已取消收藏时，helper 清理旧键使其不再为 `"interested"`。
    - 前端在 `useDiscoveryResults.spec.ts` 补：后端返回 `_marked="interested"` 的岗位经合流替换后仍带 `_marked="interested"`，再点 `toggleInterest` 发出 `/interest/cancel` 请求（而非再次发 `/interest`）；`rejectedIds` 隔离用例：在平台 A 轮 R1 标某 `jobId` 不感兴趣后，`loadLatestResult`/`enterHistoryRound`/`returnToLatest` 会重置集合，且同字符串 `jobId` 在其它平台/轮次不被 `isJobRejectedMarked` 误判。
    - 运行确认 RED：
      - `uv run python -m unittest tests.test_result_feedback_backfill tests.test_result_history tests.test_b096_flow_api`（`Ran N>0`，新用例失败）
      - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts } finally { Pop-Location }`（新前端断言失败）
  - **GREEN 要点**：
    - 新建 `webui/result_feedback_backfill.py`（预计 90–120 行，≤800）：按 `data-model.md` §6 与 `contracts/http-api.md` §5 实现 `apply_job_feedback_marks(store, profile_id, jobs)`；先 `pop("_marked", None)`/`pop("_applied", None)` 再按 `results_api.py` 原批量预取与 URL/slug 匹配规则写入；`normalize_job_link` 用 `from webui.workbench import normalize_job_link`；注释通用化不出现平台品牌名；不裸 `except: pass`（异常用 `get_logger(__name__)` 留 debug/warning 痕迹并按原口径降级）。不 import 任何 `*_api`。
    - 接入三处：
      - `results_api.py`：原 :374-435 内联块替换为 `apply_job_feedback_marks(ctx.store, profile_id, jobs)`（传入原代码同一 `jobs` 列表变量，先 Read :310-340 确认 `jobs` 变量来源一致），文件净减行（≤654，目标 ≤600）；
      - `flow_api.py` `flow_results`：在 T004 合入整轮字段后，对 `results["tracks"]` 每项的 `track.get("jobs")`、`track.get("dropped")` 调用 helper（传 `ctx.store` 与已有 `profile_id`），并对 `results.get("jobs")` 兜底调用确保共享引用一致；`flow_api.py` ≤260；
      - `result_history_api.py` `result_history_detail`：取 `pid = _profile_id_arg()`，`payload` 非空时对其 `payload.get("result", {})` 的 `jobs` 与 `dropped` 调 `apply_job_feedback_marks(store, pid, ...)`（**用变量 `store` 不是 `ctx.store`**）；`result_history_api.py` ≤150。
    - `.specify/memory/constitution.md`「模块地图」末尾追加 `webui/result_feedback_backfill.py` 一行（按 `plan.md` 表格文案，只加 1 行）。
    - 前端：
      - `rejectedIds` 保持 `Set<string>` 类型不变（`useDiscoverySearch.ts` 既有清空 `.clear()`/赋空 Set 代码不受影响——先 Grep `rejectedIds` 全前端确认所有读写点均兼容 `Set<string>`，若有其它文件假设旧 `jobId` 语义做 `.has(jobId)` 须先评估并在白名单内调整或报告，**禁止改 `jobId()`**）。
      - 在 `useDiscoveryResults.ts` 定义唯一 `buildRejectedKey(job)` 纯函数（`platform::roundKey::jobId(job)`）与导出 `isJobRejectedMarked(job)`；`toggleRejected` 添加/删除、`toggleInterest` 联动删除（:1068-1070）全部用 `buildRejectedKey(job)`；在 `loadLatestResult` 成功切轮应用处、`enterHistoryRound` 进入历史轮处、`returnToLatest` 完成处理（`ok` 与 `empty` 分支）将 `rejectedIds.value` 重置为新空 `Set`。保留 `useDiscoveryTasks.ts:1197`、`useDiscoveryState.ts:1343`、`useDiscoverySearch.ts:318` 既有清空逻辑不动。
      - `DiscoveryView.vue:1093` 模板中 `(rejectedIds.has(jobId(job)) || job._marked === "rejected")` 同行替换为 `(isJobRejectedMarked(job) || job._marked === "rejected")`（`isJobRejectedMarked` 合并进既有解构行），**净行数 ≤0（文件 ≤1199 行）**。`useDiscoveryResults.ts` ≤1300、`useDiscoveryState.ts` ≤2240。
  - **GREEN 与聚焦回归**：
    - `uv run python -m unittest tests.test_result_feedback_backfill tests.test_result_history tests.test_b096_flow_api tests.test_b096_flow_history tests.webui_app.test_webui_app_taskrun tests.test_b096_flow_store`
    - `Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts src/composables/__tests__/discoverySubmission.spec.ts } finally { Pop-Location }`（`discoverySubmission.spec.ts` 为只读相邻回归，验证既有搜索域对 `rejectedIds` 清空兼容，不修改该测试文件）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 检查 `.specify/memory/constitution.md` `git diff`：确认仅新增 3 行模块地图条目、其它内容零改动。

**Checkpoint**: US1–US7（修复 1–17、19–22 共 21 条行为修复）全部落地。向用户做一次阶段汇总（列出各修复编号、测试与剩余风险），并明确提醒下一条 T022 是独立的修复 18 方向性收敛批次。

---

## Phase 10: User Story 8 - 灵动岛三源收拢（方向性收敛，独立末批，Priority: P2）

**Goal**: 单独一批完成灵动岛唯一状态源、唯一通知产生器、唯一落点通道，保留 037 三种呈现形态与 041 落点/历史规则，不与其它修复混做。

**Independent Test**: 新增结构测试通过 + 037/041 相关既有灵动岛测试文件全绿。

### 本故事任务

- [x] T022 [US8] 修复 18：灵动岛收拢三个唯一（独立批次）（修改范围严格限定在 `webui/src/App.vue`、`webui/src/components/DynamicIsland.vue`、`webui/src/composables/useIslandNotices.ts`、`webui/src/composables/useDiscoveryState.ts`、`webui/src/composables/useDiscoveryIslandBridge.ts`、`webui/src/discovery.ts` 中的灵动岛状态/通知/落点入口（`webui/src/composables/discoveryDeps.ts` 仅在通知工厂类型需透传时允许改），测试改 `webui/src/__tests__/App.spec.ts`、`webui/src/composables/__tests__/useIslandNotices.spec.ts`、`webui/src/composables/__tests__/useDiscoveryIslandBridge.spec.ts`、`webui/src/components/__tests__/DynamicIsland.spec.ts`、`webui/src/__tests__/discovery.spec.ts` 或 `webui/src/composables/__tests__/discoveryResultSource.spec.ts`（结构检查））
  - **RED**：
    - 先 Grep/Read 梳理当前生产源码中：① 投递提醒 watch（在 `App.vue` 或 composable 内，先定位）与 043 `pushNotice`（`run_notice` 前端入口）产生灵动岛提醒的位置；② 所有直接改通知数组或绕过统一导航信号发落点的位置（只限上述白名单文件内收敛；若发现有绕开的生产入口位于本白名单外文件，**先停下报告用户**申请扩充白名单，不擅自越界改文件）。
    - 新增结构测试（放 `discoveryResultSource.spec.ts` 或 `discovery.spec.ts`）：扫描生产源码（明确排除 `__tests__`、`*.spec.ts`、`tests/`、mock/fixture）断言：
      a. 通知对象生成统一经同一个 notice 归一/工厂函数，出口对象均含 `kind`、`round` 字段定义（缺省显式值）与明确 `target`（含 `"none"`）；
      b. 灵动岛点击跳转只通过桥接/统一导航请求出口发出，白名单组件内无直接调用 `router` 或直接改 `activeStep` 跳岛的第二通道；
      c. 结果状态读取只来自后端 `result_status`/Flow 投影字段，无 `track.status` 推结果状态表达式。
    - 运行相关灵动岛测试确认结构测试在收拢前 RED。
  - **GREEN 要点**：
    - 唯一状态源：确认/收口灵动岛胶囊与面板状态只消费 `roundStatus`（后端 `result_status` 与 Flow 投影派生），删除 T001–T021 后残留的任何前端轨道状态猜结果状态旁路。
    - 唯一通知产生器：在 `useIslandNotices.ts`（或 `discovery.ts` 纯归一函数 + `useIslandNotices` 唯一入池方法）提供统一的 notice 创建/入池函数，补齐业务 `kind`、`target`（含 `"none"` 归一）与轮次 `round`（`target` 缺省 `"none"` 纯提示或显式任务去向）；让 `useIslandNotices` 跃迁派生、`App.showNotice`、投递提醒 watch、043 `pushNotice` 入灵动岛处全部调用该同一函数。保留 `completed` 通知 `read:true` 直达结果页属性与 037 FR-009 普通 NoticeBar notice 入队沉未读。
    - 唯一落点：所有通知行/胶囊点击统一走 `useDiscoveryIslandBridge` → `useIslandNavigation`；保留 unread-gating（未读门槛）与历史退出回最新规则（041）；`"none"` 不进入落点通道（与 T013 一致）。
    - 呈现层保持胶囊 live、打断轮播、通知面板三种形态原样存在。
    - 行数上限：`App.vue` ≤943（净行数 ≤0）、`DynamicIsland.vue` ≤1051（净行数 ≤0）、`useIslandNotices.ts` ≤340、`useDiscoveryState.ts` ≤2240、`useDiscoveryIslandBridge.ts` ≤105、`discovery.ts` ≤570、`discoveryDeps.ts` ≤325。
  - **GREEN 与聚焦回归**：
    - `Push-Location webui; try { npm test -- src/__tests__/App.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/components/__tests__/IslandNoticePanel.spec.ts src/composables/__tests__/useIslandNotices.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts src/composables/__tests__/useDiscoveryIslandBridge.spec.ts src/composables/__tests__/useIslandNavigation.spec.ts src/composables/__tests__/discoveryResultSource.spec.ts src/__tests__/discovery.spec.ts } finally { Pop-Location }`（`useIslandNavigation.spec.ts` 为只读相邻回归，不改该测试文件）
    - `Push-Location webui; try { npx vue-tsc --noEmit } finally { Pop-Location }`
    - 单独向用户汇报修复 18 这一批的改动、测试与 037/041 规则保持情况，再进入全链最终门禁。

---

## Phase 11: Final Verification & Cross-Cutting Gate（整条交付链唯一一次全量门禁）

**Goal**: 在 T001–T022 全部收敛后，一次性验证全仓库后端、前端测试、生产构建与仓库卫生，确认无越界和临时残留。

**前置门禁**：T001–T022 全部 `- [x]` 完成；逐条聚焦测试全绿；行数门禁与 `npx vue-tsc --noEmit` 已通过；用户已确认可执行最终全量验证（按 AGENTS 验证节奏执行，收口无需 commit/push）。

### 本阶段任务（无 Story 标签，串行执行）

- [x] T023 运行全交付链唯一一次后端全量测试 `uv run python -m unittest discover -s tests`（测试范围 `tests/`，日志写 `$env:TEMP/cs049-final-backend-full.log`；测试文件入口 `tests/test_repo_hygiene.py` 包含在内）
  - 通过标准：`Ran N tests`（N > 0）且 `OK`（0 failures / 0 errors）。
  - 若失败：保存 `$env:TEMP` 日志中的失败清单；先只跑失败用例模块与直接相邻回归定位修复（允许为此修改对应失败产品文件所属的本 Plan Allowed files 及对应测试文件，禁止借机改无关功能）；没有相关改动禁止重跑全量；聚焦修复全绿并重新收敛后才允许重跑一次全量。
  - 若唯一失败为未跟踪新文件的卫生门禁（`test_no_untracked_non_ignored_files`）：核对是否为本特性新建但漏暂存的测试/模块文件；是否允许 `git add` 这些新代码文件须按用户当时授权执行（用户若只允许 SPEC 文档暂存而禁止代码文件暂存/commit，则如实记录「产品测试 0 失败，卫生未跟踪检查因新代码文件未暂存未过」并报告用户决定，绝不擅自 commit）。
- [x] T024 在 `webui/` 运行前端全量测试 `npm test`（脚本定义见 `webui/package.json` 第 12 行 `vitest run`，日志写 `$env:TEMP/cs049-final-frontend-test.log`）
  - 通过标准：Test Files 全部 passed、Tests 0 failed（退出码 0）。失败时只聚焦失败 spec 修复并重跑该 spec，收敛后重跑一次 `npm test` 确认。
- [x] T025 在 `webui/` 运行生产构建与类型检查 `npm run build`（脚本定义见 `webui/package.json` 第 11 行 `vue-tsc --noEmit && vite build`，日志写 `$env:TEMP/cs049-final-build.log`）
  - 通过标准：退出码 0（`vue-tsc` 与 `vite build` 均成功），产物 `webui/dist/` 为 `.gitignore` 忽略目录，不入库、不 `git add -f`。
- [x] T026 运行仓库卫生测试与状态/红线终检（`tests/test_repo_hygiene.py`，核对 `AGENTS.md` 文件边界与 `plan.md` `File Boundaries`）
  - 命令：`uv run python -m unittest tests.test_repo_hygiene`、`git diff --check`、`git status --short`。
  - 通过标准：卫生测试全 OK；无 whitespace 错误；`git status` 中除本特性 `plan.md` 允许的产品/测试文件、`specs/049-result-island-fixes/` 文档、`.specify/memory/constitution.md` 的 3 行模块地图追加外无其它改动（`webui/dist` 被忽略不显示）；无根目录 `.log`/临时脚本/数据库文件。
  - 核对 3 个新后端模块已登记进 `.specify/memory/constitution.md` 模块地图且各模块 ≤800 行；核对 `DiscoveryView.vue` ≤1199、`recrawl_task.py` ≤810 且只改 `recrawl_target_resolved`。
  - 完成后做零引用盘点（宪法/测试卫生「无孤儿代码」）：确认没有为本特性预留而未被调用的导出函数（尤其 `result_export.py`、`flow_result_summary.py`、`result_feedback_backfill.py` 的导出符号均有真实调用方或被测试直接覆盖的必要公开接口）。
  - 最终向用户输出完整交付报告（改动文件全表、22 条逐条状态、全量/构建/卫生结果、未执行的真实 E2E 或跳过项说明、剩余风险）。**不执行 commit、push、发布、重启服务。**

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1–2 (Setup / Foundational)**: 已在 SPEC 阶段完成环境/分支与共享契约冻结，无独立产品任务。
- **US1（Phase 3，T001–T002）**: 无前置代码依赖（基线 `049-result-island-fixes` 干净工作树）。T002 依赖 T001 的 `normalizeResultVerdict`。
- **US2（Phase 4，T003–T009）**: 依赖 US1 已完成（同改 `discovery.ts` / `useDiscoveryState.ts`，串行最稳）；内部严格 T003 → T004 → T005 → T006 → T007 → T008 → T009（T006 依赖 T004 后端整轮字段与 T005 的 `isRecrawlableJob`；T007 依赖 T005/T006 的可重抓分组口径；T009 修复 9 为纯后端未筛快照防重/时间/归档独立插槽，排在 US2 尾部不干扰前端 helper 链）。
- **US3（Phase 5，T010–T011）**: 依赖 US2 完成；T010 必须适配 T008 及 T009 之后所有 `fetchMergedLatestResult` 调用（含 T008 新增的调用点）；T011 依赖 T010 完成（两者同改 `useDiscoveryTasks.ts` 与恢复链）。
- **US4（Phase 6，T012–T014）**: 依赖 US3 完成（同改 `useDiscoveryFlowCoordinator.ts` / `useDiscoveryTasks.ts` / `App.vue`）；T013 在 T012 之后改 `DynamicIsland.vue`/`App.vue` 更稳；T014 在 T013 后改 `App.vue`/`useIslandNotices.ts`。
- **US5（Phase 7，T015–T017）**: 依赖 US4 完成（T013/T014 已动 `App.vue`、`useIslandNotices.ts`、`DynamicIsland.vue`）；内部 11 → 12 → 16 顺序锁定（T015 先定未读/清池，T016 在其上清理动作层重复状态提示并加普通提示去重，T017 最后加渲染标题派生避免与 T016 写 `round` 字段冲突）。
- **US6（Phase 8，T018–T020）**: 依赖 US5 完成；T019 复用 T018 在 `discovery.ts` 建的文案纯函数；T020 最后改面板排序与容器过渡（在 T017 排序函数基础上加同 kind `at` 倒序，不覆盖 T017 标题渲染）。
- **US7（Phase 9，T021）**: 依赖 US1/US2 完成后端文件状态稳定（在 T002 `results_api.py` 与 T004 `flow_api.py` 基础上改）；在 US8 之前做完整合反馈行为。
- **US8（Phase 10，T022，修复 18）**: **硬依赖 T001–T021 全部完成**。独立成批、独立测试、独立汇报。
- **最终门禁（Phase 11，T023–T026）**: **硬依赖 T001–T022 全部完成**。严格 T023 → T024 → T025 → T026。

### User Story Dependencies

- US1 → US2 → US3 → US4 → US5 → US6 → US7 → US8 全部按优先级与同文件耦合顺序**串行依赖推进**。虽然在理想无共享文件条件下各故事可独立测试，但本仓库 22 条修复集中在同一组 composable 与灵动岛组件，串行推进可保证每步都有干净的聚焦测试归因。

### Within Each Task (修复任务内强制顺序)

1. 读目标代码锚点（确认行号/字段名，不重新审计）→ 写/改测试与测试夹具；
2. 运行该条 **RED 命令**，确认新测试因目标行为失败（且测试计数 >0）；
3. 最小实现（含新模块同任务模块地图登记与行数自检）；
4. 运行 **GREEN 与聚焦相邻回归命令**及 `npx vue-tsc --noEmit`（涉及 TS 时）；
5. 更新 `tasks.md` 该条勾选为 `[x]` 并向用户汇报该条详情。

### Parallel Opportunities

**本特性代码修改任务一律不并行（全部不标 `[P]`）**。原因：

- 超过 60% 的任务共同修改 `useDiscoveryResults.ts`、`useDiscoveryState.ts`、`useDiscoveryTasks.ts`、`App.vue`、`DynamicIsland.vue` 或 `useIslandNotices.ts`；并行写同一文件必然产生覆盖冲突。
- 多条任务共享同一个 helper 或返回类型（先建后用），不满足 Spec Kit `[P]`「不同文件且无未完成依赖」的硬性定义。
- 用户明确要求逐条推进、逐条验收汇报。

#### Parallel / Serial Execution Example（串行执行示范）

下面以 US5 为例展示唯一允许的推进方式（串行链，而非并行 Task 调用）：

```powershell
# US5 串行顺序：T015 -> T016 -> T017（每条独立完成 RED -> GREEN -> 汇报后才进下一条）
# T015:
Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/composables/__tests__/useIslandCarousel.spec.ts src/__tests__/App.spec.ts } finally { Pop-Location }
# T016:
Push-Location webui; try { npm test -- src/composables/__tests__/useIslandNotices.spec.ts src/__tests__/App.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryExecution.spec.ts } finally { Pop-Location }
# T017:
Push-Location webui; try { npm test -- src/components/__tests__/IslandNoticePanel.spec.ts src/components/__tests__/DynamicIsland.spec.ts src/composables/__tests__/useIslandNotices.spec.ts } finally { Pop-Location }
```

仅允许并行的操作是**只读辅助核对**（例如同一任务内并行 Read 多个目标文件锚点、并行 Grep 字段引用点），不并行执行会写同一测试数据库或同一源文件的任务。

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. 完成 US1（T001–T002：mismatch 归一与 CSV 导出同源）；
2. 跑通 US1 全部聚焦测试与类型检查；
3. **STOP and VALIDATE**: 向用户展示导出新四段与单平台筛选效果及测试证据，确认后继续 US2。

### Incremental Delivery（本特性实际采用的用户确认节奏）

1. 按 US1 → US2 → … → US7 顺序推进，每个用户故事完成后汇报该故事下每条修复的证据与风险，按用户要求决定继续下一条还是停下等待指令；
2. US1–US7（共 21 条行为修复）完成后做一次中间完整性核对（非全量，只汇总各条聚焦测试覆盖）；
3. 单独执行 US8（T022 修复 18 方向性收敛），独立验收与汇报；
4. 最后一次性执行 Phase 11（T023–T026）全量门禁与仓库卫生核验，交付总结后停下，等待用户对 commit/推送/发布/重启的单独授权。

---

## Notes

- 所有任务严格为 `- [ ] Txxx [Story] ...`（最终门禁阶段无 `[Story]`）格式，包含明确文件路径。
- 行号（如 `:343`、`:1152-1169`）来自 2026-12-28 基线 `4776ca3` 实测；实施时因前序任务改动同一文件导致行号偏移属正常现象，用函数名/字符串锚点定位，不机械按旧行号盲改。
- 说明书原文中「046 v2 D-08」始终指 046 v2 的「04 提前展示」（领先轨完成先进 04），不要误解成 v3 的导出画像校验 D-08。
- 本特性只面向桌面端，不生成任何手机端/窄屏响应式适配任务。
- 说明书中「commit after each task」类模板建议**不适用于本仓库当前授权**：本项目 `AGENTS.md` 与用户均要求未获明确授权不 commit，故所有任务完成后**只做工作区改动与 `git add` 仅限文档（或按用户当时明确许可），不自动 git commit**。

---

## Requirements Traceability Matrix（FR / SC ↔ Tasks 对照）

| 需求编号 | 对应说明书项 | 覆盖任务（Tasks） | 主要验证证据 |
|---|---|---|---|
| FR-001 | 修复 1（CSV 导出/白名单/平台筛选） | T002 | `tests/test_result_export.py`、`test_webui_app_taskrun.py`、`test_b096_flow_api.py`、`useDiscoveryResults.spec.ts` |
| FR-002 | 修复 2（重抓 jd+uncertain 不假成功） | T003 | `tests/test_recrawl_task.py` |
| FR-003 | 修复 3（补抓注释/按钮可见/兜底文案） | T005（helper 与按钮），T006/T007（复用） | `useDiscoveryState.spec.ts`、`DiscoveryView.spec.ts`、`useDiscoveryResults.spec.ts` |
| FR-004 | 修复 4（岛接 Flow 聚合进度） | T012 | `useDiscoveryState.spec.ts`、`useIslandNotices.spec.ts`、`useDiscoveryFlowCoordinator.spec.ts` |
| FR-005 | 修复 5（恢复不抢跳/04 留 04/D-15） | T011 | `useDiscoveryTasks.spec.ts`、`useDiscoveryExecution.spec.ts`、`useDiscoveryFlowCoordinator.spec.ts`、`useDiscoveryParallelFlow.spec.ts` |
| FR-006 | 修复 6（整轮 result_status/integrity） | T004，T006（前端未筛轨道 result_status 衔接） | `tests/test_flow_result_summary.py`、`tests/test_b096_flow_api.py`、`useDiscoveryResults.spec.ts` |
| FR-007 | 修复 7（fetchMergedLatestResult 4 类/回最新） | T010（另适配 T008/T009 后相关调用） | `useDiscoveryResults.spec.ts`、`DiscoveryHistoryMode.spec.ts`、`useDiscoveryTasks.spec.ts` |
| FR-008 | 修复 8（待筛选 result_status/混合轨标注） | T006 | `useDiscoveryResults.spec.ts`、`DiscoveryView.spec.ts`、`discoveryResultSource.spec.ts` |
| FR-009 | 修复 9（未筛防重/created_at/归档） | T009 | `tests/test_result_rounds.py`、`test_scrape_only_store.py`、`test_scrape_only.py`、`test_b096_flow_history.py` |
| FR-010 | 修复 10（纯提示不跳转不锁推进） | T013 | `App.spec.ts`、`DynamicIsland.spec.ts`、`useDiscoveryIslandBridge.spec.ts` |
| FR-011 | 修复 11（未读三件套） | T015 | `useIslandNotices.spec.ts`、`useIslandCarousel.spec.ts`、`App.spec.ts` |
| FR-012 | 修复 12（双胞胎与事件去重） | T016 | `useIslandNotices.spec.ts`、`App.spec.ts`、`useDiscoveryTasks.spec.ts`、`useDiscoveryExecution.spec.ts` |
| FR-013 | 修复 13（历史期按 historyMode 缓冲） | T014 | `App.spec.ts`、`useIslandNotices.spec.ts` |
| FR-014 | 修复 14（两色芯片独立） | T018 | `DynamicIsland.spec.ts`、`discovery.spec.ts` |
| FR-015 | 修复 15（胶囊面板文案同源） | T019（复用 T018 纯函数） | `DynamicIsland.spec.ts`、`useIslandNotices.spec.ts` |
| FR-016 | 修复 16（跨轮旧 completed 标题） | T017 | `IslandNoticePanel.spec.ts`、`DynamicIsland.spec.ts` |
| FR-017 | 修复 17（sink 防抽动/同 kind 倒序） | T020 | `DynamicIsland.spec.ts`、`IslandNoticePanel.spec.ts` |
| FR-018 | 修复 18（灵动岛三源收拢，独立末批） | T022（US8 独立 Phase） | 结构检查测试 + 037/041 既有灵动岛 spec 回归 |
| FR-019 | 修复 19（三入口回填/rejectedIds 键） | T021 | `tests/test_result_feedback_backfill.py`、`test_result_history.py`、`useDiscoveryResults.spec.ts` |
| FR-020 | 修复 20（重抓三口径统一） | T007（前置 T005 helper、T006 未筛拆分） | `useDiscoveryTasks.spec.ts`、`useDiscoveryState.spec.ts`、`DiscoveryView.spec.ts` |
| FR-021 | 修复 21（历史标签/重抓保 tab/刷新） | T008 | `discovery.spec.ts`、`ResultHistoryDrawer.spec.ts`、`useDiscoveryTasks.spec.ts` |
| FR-022 | 修复 22（mismatch 归一） | T001（被 T002 导出复用） | `discovery.spec.ts`、`useDiscoveryState.spec.ts`、`JobWorkspace.spec.ts` |
| FR-023 | 通用约束：树干/唯一来源 | T001、T006、T012、T018–T019、T022（结构测试与共享函数单一实现） | `discoveryResultSource.spec.ts` 结构断言 + 各任务代码审查 |
| FR-024 | 通用约束：文件边界与行数红线 | 全部任务（T001–T022 逐条自检）+ T026 终检 | 各任务行数自检记录 + T026 `git status` / 行数核验 |
| FR-025 | 通用约束：流程与授权边界 | 全部任务（全局执行纪律）+ T023–T026 收敛门禁 | 任务汇报记录 + T023–T026 一次性全量与卫生证据 |
| SC-001 | 22 项聚焦证据与点名回归通过 | T001–T022、T023–T024 | 逐条 RED/GREEN 记录与最终全量 |
| SC-002 | 分桶/计数/CSV 一致、单平台纯净 | T001、T002、T023 | US1 测试与最终全量 |
| SC-003 | 重抓真假解决判定准确 | T003、T023 | `test_recrawl_task.py` |
| SC-004 | 回最新失败/作废不丢现场与槽位恢复 | T010、T024 | US3 测试与前端全量 |
| SC-005 | 恢复不抢跳且保留提前进 04 | T011、T024 | US3 测试与前端全量 |
| SC-006 | 岛通知唯一、角标等式、纯提示 0 跳转 | T013–T017、T022、T024 | US4–US6、US8 测试与前端全量 |
| SC-007 | 三入口收藏/反馈一致与可撤销 | T021、T023 | US7 测试与后端全量 |
| SC-008 | 文件红线与树干约束 | T001–T022 行数自检 + T026 | 行数统计与结构测试 |
| SC-009 | 收敛后一次全量/构建/卫生全过且无杂物 | T023、T024、T025、T026 | 四个最终门禁任务日志与 `git status` |

> 说明：追溯矩阵按 FR 编号排序便于查阅，**实际执行顺序一律以 Phase 分组与 T001→T026 编号递增为准**（例如 T012 修复 4、T013 修复 10、T014 修复 13、T015 修复 11、T016 修复 12、T017 修复 16、T018 修复 14、T019 修复 15、T020 修复 17、T021 修复 19、T022 修复 18）。
