# Quickstart: 050 最新一轮与历史交互小修验证指南

本指南只负责验证与运行入口，具体实现步骤由 `tasks.md` 给出。

## 前置条件

- 在仓库根目录执行后端命令；前端命令在 `webui/` 下执行。
- 浏览器核对使用**真实库临时副本**（不要直接在正式库 `~/.career-scout/webui/webui.db` 上做归档/取消等写入验证）；按项目既有临时副本方式启动本地预览。
- 开发/返修阶段只跑下面“聚焦验证”；全部任务收敛后再跑“最终门禁”。

## 1. 聚焦后端验证（开发阶段）

```powershell
uv run python -m unittest tests.test_latest_round tests.test_flow_abandon tests.test_result_history
```

覆盖点：
- 头轮占位与完成扫描：只有最新头轮是未完成/失败真实 Flow（`queued/running/paused/interrupted/failed/unknown`，含半成功 `done+failed`）才返回 `active`；`stopped`（取消）后回退只认更早的**完全完成轮**（`A completed → B failed → C stopped` 必须回退 A，不得让旧失败轮顶位）。
- completed：真实 Flow `status=done` 且有结果快照（含 0 岗位完成轮，应返回 completed/空结果态而非回退旧岗位）；legacy 只能来自当前画像严格归属的 profile 级全量历史结果行（不得使用按 platform 过滤的行；`profile_id` 为空的全局 legacy 行不参与最新归属）；legacy 按既有结果快照口径（含旧 scraped_only/partial）；legacy 去重；empty。
- 已归档最新完成聚合轮仍是 latest；更早的未归档单平台（如旧智联）轮不得顶替；半成功轮取消/放弃后其已有平台结果仍可在历史查看/导出。
- `POST /api/flows/<flow_id>/abandon`：活体任务探针（`flow_api` 注入，检查进程内 `ctx.tasks` running/queued/preflight + 持久化 running/queued 任务，不复用含 paused/interrupted 的 `flow_has_active_tracks`）命中时返回 409 `flow_has_active_tasks`；无活体任务时未完成/失败/暂停/中断轮放弃后变 `stopped`；done/stopped 幂等不改；已完成结果/历史不删除；403 鉴权、404、422 与错误码。
- 路由契约与鉴权：`GET /api/result-history/latest-round` 缺/错 `X-Boss-Token` 按 `app.py` 既有保护返回 403 `{"error": "缺少有效的本地会话令牌"}`（无 error_code）；缺 `profile_id` 422；未知画像 404；store 异常 500。
- `/api/flows/current`：按最新轮解析器返回真实 Flow（active/unfinished 或 completed 且非 legacy；最新轮为 legacy 或 empty 时返回 null，不返回更早真实 Flow）；排序随解析器为 `created_at DESC, id DESC`。
- `GET /api/result-history` 的 `is_latest`：带 `profile_id` 时基于 profile 级全量历史行解析（不按 platform 裁剪）；active 全 false；completed 仅 latest round result_run_ids 为 true（归档不影响）；旧未归档轮不再为 true；不带 `profile_id` 时保留旧兼容口径。

直接受影响相邻回归（收敛时一并跑）：

```powershell
uv run python -m unittest tests.test_flow_aggregate_history tests.test_b096_flow_api tests.test_b096_flow_store tests.test_b096_flow_history tests.test_unfinished_flow_recovery tests.test_scrape_only_store
```

## 2. 聚焦前端验证（开发阶段）

在 `webui/` 下执行（按实际测试文件路径）：

```powershell
npm test -- --run src/components/__tests__/HistoryRoundProfile.spec.ts src/components/__tests__/JobWorkspace.spec.ts src/components/__tests__/ResultHistoryDrawer.spec.ts src/composables/__tests__/useLatestRound.spec.ts src/composables/__tests__/useDiscoveryResults.spec.ts
```

再跑视图/编排级聚焦：

```powershell
npm test -- --run src/views/__tests__/DiscoveryView.spec.ts src/views/__tests__/DiscoveryHistoryMode.spec.ts src/views/__tests__/DiscoveryRecovery.spec.ts src/composables/__tests__/useDiscoveryTasks.spec.ts src/composables/__tests__/useDiscoveryFlowCoordinator.spec.ts
```

覆盖点：
- 顶栏平台切换不再渲染可见「新任务目标」文字；`aria-label`/`title` 保持原内容。
- 04 页平台筛选 DOM 顺序为 全部 → BOSS → 智联，默认「全部」。
- 本轮画像浮窗：鼠标从按钮移入浮窗/空隙保持打开、可滚动、离开整体后关闭；浮窗可聚焦。
- 回到最新固定协议：先请求 `/api/result-history/latest-round` → 应用模式/平台并同步 Flow 投影（`createLatestRoundContextApplier` 在 `useLatestRound.ts` 内实现，View 只做一行注入）→ `completed` 直读 `/api/flows/<flow_id>/results`（不要求实时 `currentFlowId` 相等）；`active` 走既有进度导航；`empty` 空态；全程不请求 `/api/latest-pipeline-result`；不恢复旧分类/筛选/滚动。
- `fetchMergedLatestResult` 保持既有 `kind: ok/empty/stale/failed` 并新增 `active`：`useDiscoveryTasks` 5 处 + `useDiscoveryResults.loadLatestResult/returnToLatest` 适配；仅 empty+无活体状态允许 025 自动开新轮；active 不自动开新轮；failed 报错不重置；stale 保持既有请求过期语义；不静默落旧 latest 接口。
- 从 BOSS/智联单平台历史点「回到最新」恢复聚合模式/`parallelAllSelected`/主题 all 与双平台功能（含已归档最新完成聚合轮、取消新轮后的上一完成轮、legacy 单平台最新、半成功取消回退、0 岗位完成轮空结果态）。
- 未完成/failed 轮取消固定顺序：先走既有活动任务取消，再对残留非 done/stopped Flow 调 `/api/flows/<flow_id>/abandon`；成功后再清场；任一步失败保留现场并报错；已完成轮开始新一轮不调用 abandon。
- 025 冷启动自动开始新一轮既有测试保持通过（本 Spec 不改该行为）。

## 3. 真实浏览器核对（功能验收，不冒充自动化单测）

临时真实库副本 + 本地预览下逐项核对：

1. **顶栏平台切换**：第 04 页顶部只显示「全部 / BOSS / 智联」三个滑块，无「新任务目标」可见文字；无障碍名称/悬停提示仍在。
2. **本轮画像浮窗**：打开历史某轮，点击「本轮画像」；慢速与快速把鼠标从按钮沿中间空隙移进浮窗，再在浮窗内滚轮上下滚动长内容——全程浮窗不关闭、滚动生效；移出整个区域后浮窗关闭。
3. **聚合流程卡悬停亮边框**：历史抽屉 →「全部」页签；鼠标悬停聚合流程卡，亮边框与 BOSS/智联单平台历史行悬停一致；移出恢复；点击/删除行为不变。
4. **04 页筛选顺序**：平台筛选显示「全部 / BOSS / 智联」，切换筛选结果与导出一致。
5. **回到最新（核心）**：
   - 打开历史抽屉选中 BOSS（或智联）单平台历史轮，核对 04 页为单平台历史；
   - 点「回到最新」：应落到**最后完成的那一轮**（例如 12-16 的 BOSS+智联聚合轮，即使已归档），页面为「全部」双平台模式，平台筛选/待确认重抓/导出/灵动岛/双平台进度等功能齐全，不再出现旧智联单平台轮；
   - 在归档最新完成轮上核对双平台功能入口存在且可操作：筛选切换、待确认重抓入口/点击行为、导出、灵动岛、双平台进度展示；重抓/补筛沿用既有业务规则（临时副本上验证，不要求改变既有规则）；
   - 确认回到最新后未恢复进入历史前的分类、筛选、滚动位置（筛选回到「全部」、分类按默认规则），这是预期行为。
6. **最新递补与取消规则**（临时副本操作）：
   - `最新完成轮已归档` → 最新区与回到最新都展示该完成轮；
   - `开始新一轮进行中/暂停/失败未取消` → 最新位归新轮，旧完成轮退位；刷新后仍为新轮状态；
   - `取消新一轮`（含从失败/暂停页点击取消或重新开始；顺序为先取消活动任务，再对残留非 done/stopped Flow 调 abandon）→ 该轮变 `stopped`，回到最新回退到上一完全完成轮；
   - 全新空画像 → 空态正常，无旧轮误回填；`A completed → B failed → C stopped` 按后端聚焦用例与可用临时副本补充验证回退 A。

## 4. 最终门禁（全部任务收敛后只跑一次）

```powershell
# 仓库根：后端全量
uv run python -m unittest discover -s tests

# webui/：前端全量 + 构建
npm test
npm run build

# 仓库根：仓库卫生
uv run python -m unittest tests.test_repo_hygiene
```

门禁规则：
- 全量失败先保存失败清单，只跑失败用例与受影响范围修复；无相关改动不得重跑全量。
- 基线既有失败（如 `DiscoveryView.vue` 1200 行红线：当前 1203 行）与本 Spec 无关，不混入本轮修改；如全量失败清单含该基线项，原样记录并说明。
- 提交前按 `AGENTS.md` 运行 `tests.test_repo_hygiene`、`git diff --check`、`git status`。
