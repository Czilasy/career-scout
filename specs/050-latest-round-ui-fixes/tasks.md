# Tasks: 最新一轮与历史交互小修（050）

**Feature**: `specs/050-latest-round-ui-fixes/spec.md`
**Plan**: `specs/050-latest-round-ui-fixes/plan.md`
**Design**: `research.md`、`data-model.md`、`contracts/latest-round.md`、`quickstart.md`

**Tests**: 本 Spec 采用先写失败测试再实现的聚焦 TDD；开发/返修阶段只跑聚焦测试与受影响回归，**全部任务收敛后只跑一次最终全量门禁**。

**执行顺序总览**：Phase 1 准备 → Phase 2 共享测试夹具 → Phase 3 US4（P1 核心，最新轮归属与回到最新）→ Phase 4 US1（P2 删可见提示）→ Phase 5 US2（P2 浮窗悬停与聚合卡亮边框）→ Phase 6 US3（P3 筛选顺序）→ Phase 7 收口审计/浏览器核对/最终门禁。US1、US2、US3 与 US4 无共享产品文件依赖，可在 US4 后端解析器稳定后并行推进；本任务清单按优先级顺序列出。

---

## Phase 1: Setup

- [x] T001 核对 `.specify/feature.json` 指向 `specs/050-latest-round-ui-fixes`，确认产品代码相对 HEAD 无未提交改动（050 spec 目录为预期未跟踪文件），并按 `specs/050-latest-round-ui-fixes/plan.md` 的 Line gate 表重测记录当前行数基线（只读核对，不修改产品代码）
- [x] T002 [P] 在 `.specify/memory/constitution.md` 模块地图登记新增模块 `webui/latest_round.py`、`webui/flow_abandon.py`、`webui/src/composables/useLatestRound.ts` 及各自一句话职责（只改模块地图，不改原则）

## Phase 2: Foundational（共享测试夹具准备，阻塞 US4 测试）

- [x] T003 [P] 在 `tests/test_latest_round.py`、`tests/test_flow_abandon.py` 建立合成库测试夹具辅助：创建 profile/真实 Flow/tracks/归档与未归档 result_snapshot/legacy 结果快照/stopped 取消态；不修改产品代码
- [x] T004 [P] 约定前端测试 fetch 桩：在 `webui/src/composables/__tests__/useLatestRound.spec.ts` 与受影响前端测试的 mock helper 中固定 `/api/result-history/latest-round`、`/api/flows/<id>/abandon` 响应约定，避免各 spec 各写一套

## Phase 3: User Story 4 - 最新一轮归属明确，从任意历史「回到最新」正确落点与模式（P1）

**Story Goal**：后端唯一解析最新轮（active 占位/取消回退/completed 含归档/legacy/empty），提供受保护查询与放弃接口；前端回到最新/启动恢复按描述符执行，恢复双平台或单平台模式与完整功能，不再落旧单平台/旧智联结果；不恢复任何旧展示状态。

**Independent Test**：按 `quickstart.md` §1/§2 的 US4 用例，从 BOSS/智联历史与聚合历史点「回到最新」，落点、模式、双平台功能、归档最新轮、进行中/失败占位与取消回退全部通过。

### 后端测试（先失败）

- [x] T005 [US4] 编写 `tests/test_latest_round.py`：只有最新头轮可 active（queued/running/paused/interrupted/failed/unknown，含半成功 done+failed）；`A completed → B failed → C stopped` 取消后回退 A；completed 仅认真实 Flow `done` 且有结果快照（含 0 岗位完成轮展示空结果态）与严格归属当前画像的 legacy 轮（使用 profile 级全量历史行，不受 platform 过滤影响；归档不影响；全局 profile_id 为空 legacy 排除）；legacy 去重；empty；`get_screening_run` 的 archived 汇总；tracks/result_run_ids 输出；`GET /api/result-history/latest-round` 缺/错 `X-Boss-Token` 返回 403 既有 `{"error": "缺少有效的本地会话令牌"}`、422/404/500；`is_latest`（active 全 false、归档不影响、跨平台请求仍正确、`profile_id` 缺省兼容口径）
- [x] T006 [US4] 编写 `tests/test_flow_abandon.py`：注入活体任务探针命中（进程内 ctx.tasks running/queued/preflight 或持久化 running/queued 任务，不把 paused/interrupted 当活体）返回 409 `flow_has_active_tasks` 且不改轨道；无活体任务时未完成/failed/暂停/中断轮放弃后变 `stopped` 且不删结果、done/stopped 幂等不改、已完成轮不误改、403 鉴权、归属 404、参数错误
- [x] T007 [US4] 按新语义更新既有后端测试桩/断言：`tests/test_result_history.py`、`tests/test_flow_aggregate_history.py`、`tests/test_b096_flow_api.py`、`tests/test_b096_flow_store.py`、`tests/test_b096_flow_history.py`、`tests/test_unfinished_flow_recovery.py`、`tests/test_scrape_only_store.py`（只改与 050 相关 mock/预期，不弱化既有业务断言）

### 后端实现

- [x] T008 [US4] 在 `webui/store_flow_cancel.py` 新增 `abandon_flow(flow_id, profile_id)` 事务方法：已 done/stopped 幂等返回；对无活体任务的未完成/failed/暂停/中断轮把非完成轨道置 `cancelled` + `error_code=user_cancelled`、保留 `done` 轨道使 Flow 变 `stopped`（不把 paused/interrupted 当活体拒绝；活体前置由服务探针传入校验）；不改 `_TRACK_STATUS_TRANSITIONS` 与 `cancel_task_atomic`
- [x] T009 [US4] 创建 `webui/latest_round.py`：实现 `resolve_latest_round(store, profile_id)`（自行调用不带 platform 过滤的 `store.list_history_rounds(profile_id)`，按 data-model §1.1：仅头轮占位、完成扫描只认真实 Flow done + 严格 profile 归属 legacy、全局 legacy 排除、0 岗位 done 轮 completed（仅真实 Flow）、`get_screening_run` archived、tracks/result_run_ids、`is_latest` 辅助、`resolve_latest_real_flow` 辅助），不 import Flask/app
- [x] T010 [US4] 创建 `webui/flow_abandon.py`：实现未完成轮放弃服务（校验 profile/flow 归属、接收注入的 `has_active_tasks(flow_id)` 探针并命中返回 409 `flow_has_active_tasks`、幂等判断、调用 store `abandon_flow`、404/500 结构化错误），作为独立策略模块同批次登记模块地图，不 import Flask/app
- [x] T011 [US4] 在 `webui/result_history_api.py` 新增 `GET /api/result-history/latest-round` 路由（复用已有注册函数与 `/api/result-history` 令牌保护前缀、沿用 `X-Boss-Token` 403 既有保护；参数校验/404/500 映射/响应组装），不改 `webui/app.py`
- [x] T012 [US4] 在 `webui/result_history.py` 让 `list_history` 在传入 `profile_id` 时调用 `resolve_latest_round` 计算 `is_latest`（解析器自行取 profile 级全量历史行，绝不复用已按 platform 过滤的行）；`profile_id is None` 保留旧口径；其他字段不变
- [x] T013 [US4] 在 `webui/flow_api.py` 新增 `POST /api/flows/<flow_id>/abandon` 路由（渲染 `X-Boss-Token` 既有保护；向服务注入检查 `ctx.tasks` running/queued/preflight + 持久化 running/queued 任务的 `has_active_tasks` 探针，不复用 `flow_has_active_tracks`）；将 `GET /api/flows/current` 改为按 `resolve_latest_real_flow` 选择真实 Flow（active 真实 Flow 或 completed 且非 legacy 的真实 Flow；最新轮为 legacy/empty 时返回 null，不返回更早真实 Flow；排序随解析器 `created_at DESC, id DESC`）；不改 `webui/flow_service.py`、`webui/store_flow_claims.py`、`webui/app.py`
- [x] T014 [US4] 运行并提供后端聚焦验证：`uv run python -m unittest tests.test_latest_round tests.test_flow_abandon tests.test_result_history tests.test_flow_aggregate_history tests.test_b096_flow_api tests.test_b096_flow_store tests.test_b096_flow_history tests.test_unfinished_flow_recovery tests.test_scrape_only_store`；失败仅做聚焦返修

### 前端测试（先失败）

- [x] T015 [US4] 新增 `webui/src/composables/__tests__/useLatestRound.spec.ts`：`fetchLatestRound` 成功/HTTP 错误/网络异常抛错且不 fallback、`latestRoundMode` 映射、`abandonUnfinishedFlow` 调用与错误传播
- [x] T016 [US4] 扩充 `webui/src/composables/__tests__/useDiscoveryResults.spec.ts`：按固定协议（描述符→应用上下文→同步投影→加载）覆盖 active（含半成功）/completed 归档聚合/单平台与 legacy/0 岗位 completed（空结果态）/empty；completed 按 descriptor.flow_id 直读且不要求实时 currentFlowId 相等；`fetchMergedLatestResult` 保持既有 `kind: ok/empty/stale/failed` 并新增 `active` 的判别与 `loadLatestResult`/`returnToLatest` 适配；不调用 `/api/latest-pipeline-result`；不恢复分类/筛选/滚动；描述符失败保持历史现场；并发防重入
- [x] T017 [US4] 更新 `webui/src/views/__tests__/DiscoveryHistoryMode.spec.ts` 与 `webui/src/views/__tests__/DiscoveryView.spec.ts`：从 BOSS 单平台历史「回到最新」落到已归档最新聚合轮、恢复全部双平台模式/主题/功能、不落旧智联；补 active/failed/半成功占位、取消回退上一完全完成轮、empty 场景；确认描述符 flow_id 行动绑定与归档入口可用
- [x] T018 [US4] 更新 `webui/src/composables/__tests__/useDiscoveryTasks.spec.ts` 与 `webui/src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts`：放弃未完成/failed 轮必须先走既有活动任务取消、再对残留 Flow 调 abandon；abandon 409/失败中止重置并保留现场；已完成/已取消/无 Flow 不调用；`fetchMergedLatestResult` `kind: ok/active/empty/stale/failed` 在 `useDiscoveryTasks` 5 处（约 L240/418/913/1065/1090）的语义（025 仅 empty+无活体自动开新轮，active 不自动开，failed 报错不重置，stale 保持请求过期）；任意 flowId 结果透传与模式同步
- [x] T019 [US4] 更新其余受影响前端测试桩（仅补 `/api/result-history/latest-round`、`/api/flows/<id>/abandon`、`/api/flows/current` mock，不改业务断言）：`webui/src/__tests__/App.spec.ts`、`webui/src/views/__tests__/DiscoveryRecovery.spec.ts`、`webui/src/views/__tests__/DiscoveryScrapeOnly.spec.ts`、`webui/src/components/__tests__/RecrawlContinue.spec.ts`、`webui/src/components/__tests__/TaskContinue.spec.ts`

### 前端实现

- [x] T020 [US4] 创建 `webui/src/composables/useLatestRound.ts`：`LatestRoundDescriptor` 类型、`fetchLatestRound`（共享 api client 自动带本地令牌，非 2xx/ok=false/网络异常抛错）、`abandonUnfinishedFlow`、`latestRoundMode` 纯函数、`createLatestRoundContextApplier(ctx)` 工厂（全部上下文应用逻辑放此处，供 View 一行注入）
- [x] T021 [US4] 更新 `webui/src/composables/discoveryDeps.ts`：新增 `fetchLatestRound`、`applyLatestRoundContext`、`abandonUnfinishedFlow` 依赖契约与类型注释，保持调用时读取成员
- [x] T022 [US4] 更新 `webui/src/composables/useDiscoveryResults.ts`：`returnToLatest` 与 `fetchMergedLatestResult` 按 `contracts/latest-round.md` §5 固定协议执行；`fetchMergedLatestResult` 保持既有 `kind: ok/empty/stale/failed` 并新增 `active`，同步适配 `loadLatestResult`；描述符结果直读校验 profile/flow_id/请求纪元，不走旧 projection 等式；移除 `/api/latest-pipeline-result` 调用；`resultPlatformFilter="all"` 且不恢复分类/筛选/滚动；净行数不增
- [x] T023 [US4] 更新 `webui/src/composables/useDiscoveryFlowCoordinator.ts`：`deps.fetchFlowResults` 改为直接透传 `flow.fetchFlowResults(flowId)`；在恢复/回到最新路径应用描述符上下文并同步 flow 投影；不改 `useDiscoveryParallelFlow.ts`，不改 025 冷启动逻辑
- [x] T024 [US4] 更新 `webui/src/views/DiscoveryView.vue`：仅用一行构造/注入 `createLatestRoundContextApplier` 返回的 `applyLatestRoundContext`，**不在 View 内新增状态判断/分支逻辑**；配合删除可见 caption 抵消新增行，保持净行数不增（基线 1203 行红线失败属既知遗留；该 1 行 wiring 例外已获产品确认，按 plan Complexity Tracking 执行，不得借此追加任何状态判断/分支逻辑）；不恢复旧展示状态
- [x] T025 [US4] 更新 `webui/src/composables/useDiscoveryTasks.ts`：`resetWorkflowInternal`/`abandonRound` **先**走既有活动任务取消，再对残留非 done/stopped Flow 调用 `abandonUnfinishedFlow`，成功继续清场、失败中止并保留现场；已完成轮开始新轮不调用 abandon；同时按 `fetchMergedLatestResult` 既有 `kind` 体系适配 5 处调用方（L240/418/913/1065/1090：仅 empty+无活体状态允许 025 自动开新轮；active 不自动开；failed 报错不重置；stale 保持；分支 helper 放 `useLatestRound.ts`）
- [x] T026 [US4] 运行 US4 聚焦前端测试并返修到全绿：`cd webui && npm test -- --run src/composables/__tests__/useLatestRound.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryRecovery.spec.ts src/views/__tests__/DiscoveryScrapeOnly.spec.ts src/components/__tests__/RecrawlContinue.spec.ts src/components/__tests__/TaskContinue.spec.ts src/__tests__/App.spec.ts`

## Phase 4: User Story 1 - 顶栏平台切换只保留三个滑块（P2）

**Story Goal**：删除可见「新任务目标」文字及样式，恢复「全部 / BOSS / 智联」三个滑块；无障碍名称与悬停提示保持原内容。

**Independent Test**：`DiscoveryView.spec.ts` 断言可见滑块 3 个、无可见「新任务目标」、aria-label/title 原样；页面人工观察三滑块。

- [x] T027 [US1] 更新 `webui/src/views/__tests__/DiscoveryView.spec.ts`：断言不再渲染可见「新任务目标」文字、可见平台滑块数为 3（全部/BOSS/智联）、`aria-label`/`title` 保持原内容（先写失败测试）
- [x] T028 [US1] 修改 `webui/src/views/DiscoveryView.vue` 删除可见 `platform-segment-caption` span，保留 `aria-label="新任务目标平台"`、按钮 `aria-label="新任务目标：…"`、`title` 原样；修改 `webui/src/styles.css` 仅删除 `.platform-segment-caption` 规则（净删行）
- [x] T029 [US1] 运行聚焦验证：`cd webui && npm test -- --run src/views/__tests__/DiscoveryView.spec.ts` 并确认 US1 断言通过、无相邻回归

## Phase 5: User Story 2 - 「本轮画像」浮窗可移入滚动，聚合流程卡有悬停亮边框（P2）

**Story Goal**：按钮、按钮与浮窗间 8px 空隙、浮窗内部组成连续悬停/聚焦区域，移入及滚轮滚动不关闭；历史抽屉「全部」页签聚合流程卡复用单平台历史行同款悬停亮边框且不增行数。

**Independent Test**：`HistoryRoundProfile.spec.ts` 悬停/聚焦/桥接/离开延迟/Esc/可聚焦滚动结构测试通过；`ResultHistoryDrawer.vue` 悬停 CSS 人工/真实浏览器核对一致；组件现有测试不回归。

- [x] T030 [US2] 新建 `webui/src/components/__tests__/HistoryRoundProfile.spec.ts`：`mouseenter` 打开、移入桥接/浮窗保持、`mouseleave` 延迟后关闭且重入取消、`focusin/focusout` 容器内焦点保持、Esc 关闭、浮窗具 `tabindex="0"` 与可滚动容器结构（先写失败测试）
- [x] T031 [US2] 修改 `webui/src/components/HistoryRoundProfile.vue`：增加覆盖 8px 间隙的不可见桥接元素、容器级 hover/focus-within 状态与约 150ms 关闭定时器、浮窗 `tabindex="0"`、移除触发按钮裸 `@blur="open=false"`、Esc 关闭；保持现有样式/testid 与既有移动端样式代码不变（桌面端验收）
- [x] T032 [US2] 修改 `webui/src/components/ResultHistoryDrawer.vue`：在既有 `.history-round-row:hover` 的 `border-color` 规则选择器原地加入卡片级 `.history-flow-card:hover`（复用 `var(--brand-edge)`；不虚构不存在的 transition；注意聚合内 `.history-round-row.history-flow-track-line` border 为 0，需高亮卡片本身）；不新增成块 CSS 行、不改 JS/DOM/点击与删除行为
- [x] T033 [US2] 运行聚焦验证：`cd webui && npm test -- --run src/components/__tests__/HistoryRoundProfile.spec.ts src/components/__tests__/ResultHistoryDrawer.spec.ts`；仅在桩数据受 `is_latest` 新口径影响时最小同步

## Phase 6: User Story 3 - 第 04 页结果平台筛选顺序统一（P3）

**Story Goal**：第 04 页结果平台筛选显示顺序改为「全部 / BOSS / 智联」，默认全部，其他行为不变。

**Independent Test**：`JobWorkspace.spec.ts` 断言筛选按钮 DOM 顺序与默认选中；点击筛选结果/导出无回归。

- [x] T034 [US3] 更新 `webui/src/components/__tests__/JobWorkspace.spec.ts`：断言平台筛选按钮 DOM 顺序为 全部→BOSS→智联、默认选中全部（先写失败测试）
- [x] T035 [US3] 修改 `webui/src/components/JobWorkspace.vue`：仅重排 `PLATFORM_FILTER_OPTIONS` 为 `all → boss → zhilian`（行数不增）
- [x] T036 [US3] 运行聚焦验证：`cd webui && npm test -- --run src/components/__tests__/JobWorkspace.spec.ts src/views/__tests__/DiscoveryView.spec.ts`

## Phase 7: Polish & Cross-Cutting Concerns

- [x] T037 [P] 更新 `CHANGELOG.md`：在 `[未发布]` 段按既有条目格式补充 050 用户可见变化（不新增多余空行/不改历史版本内容）；核对 `.specify/memory/constitution.md` 模块地图登记完整
- [x] T038 [P] 文件边界与行数审计：对照 `specs/050-latest-round-ui-fixes/plan.md` 的 Allowed/Forbidden/Line gate，检查 `git diff --name-only` 无 `webui/app.py`、`webui/flow_service.py`、`webui/store_flow_claims.py`、`webui/src/composables/useDiscoveryParallelFlow.ts`、归档写入逻辑等禁止改动；运行 `git diff --check` 通过；`DiscoveryView.vue`/`ResultHistoryDrawer.vue`/`useDiscoveryResults.ts` 净行数符合门禁
- [x] T039 [P] 真实浏览器核对（临时真实库副本 + 本地预览，按 `specs/050-latest-round-ui-fixes/quickstart.md` §3 六项）：①三滑块且无可见「新任务目标」；②浮窗按钮→空隙→浮窗移入与滚轮滚动全程不关；③聚合流程卡悬停亮边框与单平台行一致；④04 筛选顺序 全部/BOSS/智联；⑤从 BOSS 历史回到最新落到最新已归档聚合轮，恢复双平台完整功能，并核对归档轮上筛选/待确认重抓入口与点击行为、导出、灵动岛、双平台进度，不落旧智联；⑥进行中/失败/半成功占位、先取消任务再 abandon 收口（含失败轮）回退上一完全完成轮、未授权 `X-Boss-Token` 返回 403；记录实测结果，不修改正式库
- [x] T040 最终收敛门禁（全部实现与聚焦返修通过后仅跑一次）：仓库根 `uv run python -m unittest discover -s tests`；`webui/` 下 `npm test` 与 `npm run build`；仓库根 `uv run python -m unittest tests.test_repo_hygiene`（新增文件按项目惯例先 staging 以满足卫生检查，**不 commit、不 push**）；全量失败保存失败清单，仅对失败/受影响范围做聚焦返修，重新收敛后才允许再次全量确认（验证依据：`specs/050-latest-round-ui-fixes/quickstart.md` §4、`tests/test_repo_hygiene.py`）

---

## Dependencies & Execution Order

1. **Phase 1 → Phase 2**：T001/T002 先完成模块登记与基线核对；T003/T004 测试夹具先于 US4 测试。
2. **Phase 3（US4）**：T005–T007 后端测试先失败 → T008–T013 后端实现 → T014 聚焦跑绿；T015–T019 前端测试先失败 → T020–T025 前端实现 → T026 聚焦跑绿。US4 是核心逻辑，建议作为 MVP 首先交付。
3. **Phase 4（US1）、Phase 5（US2）、Phase 6（US3）**：与 US4 产品文件无重叠，US4 后端稳定后可与 US4 前端并行；每个故事独立测试跑绿后再进入下一故事。
4. **Phase 7**：T037/T038/T039 在全部故事实现跑绿后执行；T040 最终门禁只在整个交付链收敛后执行一次。

## Parallel Execution Examples

- **Phase 1/2**：T002（模块地图）与 T003（后端测试夹具）、T004（前端 mock 约定）可并行。
- **Phase 3 测试**：T005 与 T006 后端测试文件独立可并行；T015 与 T018 前端测试不同文件可并行；T019 多个既有 spec 的 mock 更新可分批并行。
- **Phase 4/5/6**：US1（DiscoveryView/styles）、US2（HistoryRoundProfile/ResultHistoryDrawer）、US3（JobWorkspace）互不冲突，可三条线并行开发测试；各自验证命令独立。
- **Phase 7**：T037（CHANGELOG）、T038（边界审计）、T039（浏览器核对）互不冲突可并行；T040 必须最后执行。

## Implementation Strategy

- **MVP**：先完成 US4（P1）：后端最新轮解析 + 两接口 + 前端回到最新协议修复；可独立验证“从 BOSS 历史回到最新落到归档聚合轮、恢复双平台功能、取消回退”核心链路。
- **增量交付**：US4 跑绿后，并行完成 US1（删可见提示）、US2（浮窗/亮边框）、US3（筛选顺序），每个故事独立跑通对应聚焦测试后再合并验证。
- **验证纪律**：开发/返修阶段只跑聚焦测试与受影响范围；禁止每个 Task 重复跑后端全量；T040 仅在全部收敛后运行一次最终全量 + 构建 + 卫生检查；不自动 commit/push。
