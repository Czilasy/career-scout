# Research: 最新一轮与历史交互小修（050）

## 决策 1：最新一轮判定放在后端作为唯一权威来源，接口挂在受保护前缀下

- **Decision**：新增 `webui/latest_round.py` 解析 `LatestRoundDescriptor`，通过 `GET /api/result-history/latest-round?profile_id=...` 暴露；前端启动恢复与「回到最新」只消费该描述符；`/api/result-history` 在传入 `profile_id` 时的 `is_latest` 复用同一解析结果。
- **Rationale**：
  - 当前「最新」由两套口径决定：`/api/flows/current` 取 `updated_at` 最新 Flow；`/api/latest-pipeline-result` 取全库最新**未归档**结果快照（`archived_at IS NULL`）。加上前端 `currentFlowId` 投影受 `parallelMode` 控制，导致最后完成聚合轮归档后最新区为空、旧未归档智联轮被当最新、从单平台历史回到最新还落到旧单平台路径。
  - 只有后端同时掌握 flows/tracks/result snapshots/归档与取消状态，才能按用户规则唯一裁决。复用 `store.list_flows(profile_id, include_legacy=True)`（已按 `created_at DESC, id DESC` 排序，含 legacy 虚拟轮）与 `store.list_history_rounds(profile_id)`（有岗位结果快照集合，含归档）；解析器自行取 **profile 级、不带 platform 过滤**的完整历史行，不能复用 `list_history(platform, profile_id)` 已按平台裁剪的行（否则 `platform=boss` 时看不到最新智联 legacy/聚合轮导致 `is_latest` 错算）；不新增表、不改 schema。
  - 接口挂在 `/api/result-history/latest-round`，命中 `app.py` 既有 `/api/result-history` 本地会话令牌保护前缀；鉴权沿用 `X-Boss-Token` 请求头与缺令牌 403 `{"error": "缺少有效的本地会话令牌"}` 既有响应（无 error_code），无需改 `app.py`。
  - `profile_id` 缺省的旧全局兼容读（无画像范围）保留既有 `is_latest` 口径；真实 UI 请求均带 `profile_id`，按新口径。全局 `profile_id` 为空 legacy 行严格排除在最新轮与 `is_latest` 之外。
- **Alternatives considered**：
  - 纯前端按多个接口拼装：无法一致处理取消轮、归档轮、legacy 轮，否决。
  - 修改 `/api/latest-pipeline-result` 为最新轮口径：被既有恢复闸门与大量测试依赖单平台快照形状，保留兼容读取但不再让 UI 最新/回到最新依赖它。

## 决策 2：最新轮状态机（只有最新头轮可占位，回退只认完全完成轮）

- **Decision**：对去重后的可见轮次按 `created_at DESC, id DESC` 排序：
  1. **先看最新头轮是否占位**：仅 `head = 可见轮次[0]` 是真实 Flow 且 `status ∉ {"done","stopped"}`（`queued/running/paused/interrupted/failed/unknown`）→ 返回 `state="active"`（含半成功 `done+failed` 使 flow.status=`failed`：视为未完成当前轮占位，旧完成轮退位）。
  2. **否则只找最近完全完成轮**：从新到旧扫描，接受：
     - 真实 Flow `status == "done"` 且至少一条 track 有非空 `result_run_id`（**不要求有岗位行**；0 岗位的完成轮仍是最新完成轮，最新页展示空结果态，不回退旧岗位）；
     - 归属当前画像、未被真实 Flow 去重且存在于 `list_history_rounds(profile_id)` 的 legacy 虚拟轮（归档不影响）。
     - 跳过所有 `stopped`/`failed`/`unknown`/active 的较旧轮：构造 `A completed → B failed → C stopped` 时 C 取消后必须回退 A，而非旧的失败轮 B；半成功轮取消/放弃后同样跳过，其已有一轨结果留在历史可查看/导出。
  3. 无匹配 → `state="empty"`。
  - legacy 去重沿用 `real_result_ids` 规则；**`profile_id` 为空/全局 legacy 行不参与任何画像最新归属**，只在历史兼容展示。
  - `archived` 信息通过 `store.get_screening_run(run_id)` 读取 `archived_at` 汇总；不参与过滤（已归档最新完成轮仍是 completed）。
  - `is_latest`：仅 `state="completed"` 且 `run_id ∈ latest_round.result_run_ids` 为 true；`state="active"` 时历史轮全为 false；已归档最新完成轮仍可为 true；`profile_id` 缺省保留旧兼容口径。
- **Rationale**：
  - 修正“跳过 stopped 后旧的 failed 轮又命中 active”的边界漏洞：只有最新头轮可占位；一旦头轮是取消轮，回退目标只能是更早的完全完成轮。
  - 对齐用户原话及半成功轮假设：半成功聚合轮仍是未完成当前轮；取消后回退上一完全完成轮；历史保留其已有结果。0 岗位最后完成轮视为 completed（空结果态），避免旧轮岗位冒充最新。
  - 同一画像一次只允许一个活动 Flow，`created_at` 顺序与历史列表首轮顺序一致；legacy 只看有岗位结果快照，不依赖 legacy 派生 status。
- **Alternatives considered**：
  - 用 `archived_at IS NULL` 判定最新：正是现网 bug 根因，否决。
  - 允许更旧 failed/active 轮在取消新轮后顶到最新：违反“取消回退上一完成轮”，否决。
  - 按 `finished_at` 重排：legacy 缺统一字段且与历史首轮替补顺序冲突，否决。

## 决策 3：未完成（含 failed）新一轮只认显式取消标记，并先取消活体任务再收口

- **Decision**：
  - `failed` 轨道是终态不可再转 cancelled，`cancel_task_atomic` 对 failed 返回 `already_terminal` 且不落库；仅靠既有取消任务无法把失败/未完成轮标记为“用户已取消”，最新位会永远被失败轮占住。
  - 新增 store `abandon_flow`（`store_flow_cancel.py`）与 `webui/flow_abandon.py` 服务、`POST /api/flows/<flow_id>/abandon` 路由：
    - **前置**：`flow_abandon` 服务接收由 `flow_api` 路由注入的 `has_active_tasks(flow_id)` 探针，同时检查进程内 `ctx.tasks`（running/queued/preflight）与持久化 running/queued 任务记录；不复用 `store_flow_claims.flow_has_active_tracks`（把 paused/interrupted 也算活跃，而本接口需允许收口无活体任务的 paused/interrupted 轮）。若仍有活体任务 → 返回 409 `flow_has_active_tasks`，拒绝直接改轨道，避免 worker 迟到写入撞已取消终态；
    - 已 `done`/`stopped` → 幂等返回不改；
    - 无活体任务的未完成/失败/暂停/中断轮：把非完成轨道（`queued/running/paused/interrupted/failed/cancelled/stopped`）置 `cancelled` + `error_code=user_cancelled`，保留 `done` 轨道，Flow 派生状态变 `stopped`；不删除结果/历史；不改 `_TRACK_STATUS_TRANSITIONS` / `cancel_task_atomic`。
  - 前端固定顺序：`useDiscoveryTasks.resetWorkflowInternal / abandonRound` **先走既有活动任务取消路径**（安全停止 running/queued 任务并把活动轨道收尾），随后若当前 Flow 仍非 done/stopped（典型为残留 failed 轨道），再调用 `abandonUnfinishedFlow` 收口；任一失败则中止重置并报错、保留现场。暂停/中断且无活体任务的轮次由 abandon 直接收口。已完成轮开始新一轮不触发 abandon。
  - 独立 `flow_abandon.py` 理由：放弃整轮是新增业务策略，而 `flow_service.py` 已 593 行贴近 600 预警线、`flow_api.py` 为薄路由、`store_flow_cancel.py` 只承载 store 事务；新建独立服务并同批次登记模块地图，避免继续膨胀既有域文件。
- **Rationale**：
  - 满足“新一轮开始未跑完旧轮退位；用户取消后才回到上一完成轮”，同时不与 worker 任务取消竞态。
  - 从失败/暂停/进行中页开始新一轮走同一安全顺序；从已完成轮开始新一轮不触发 abandon，已完成轮保持 completed/latest 直到新 Flow 真正创建后退位。
- **Alternatives considered**：
  - 先 abandon 再取消任务：会让 running 轨道在 worker 仍在跑时被置 cancelled，存在冲突/孤儿快照风险，否决。
  - 把 `failed` 加进可取消转换：破坏既有终态不可变契约，否决。
  - 前端用本地存储记录“已取消”：换设备/刷新即失效，否决。

## 决策 4：前端「回到最新」与最新恢复统一按描述符执行，先同步上下文再取数

- **Decision**：
  - 新增 `webui/src/composables/useLatestRound.ts`：描述符类型、`fetchLatestRound`、`abandonUnfinishedFlow`、模式映射纯函数（`selection=all` → `parallelMode=true` + `parallelAllSelected=true`；`boss/zhilian` → `parallelMode=false` + 平台/草稿对齐）。
  - `/api/flows/current` 改由 `flow_api.py` 调用最新轮解析器选择**真实 Flow**：active/unfinished 返回该真实 Flow；否则返回最近完成真实 Flow（忽略归档、跳过 stopped）；legacy/empty 返回 `null`。不改 `store_flow_claims.get_current_flow` 与 `flow_service.py`，所有既有内部调用与单测语义不变；仅 `/api/flows/current` 消费端（前端恢复/轮询）与测试桩适配。
  - `discoveryDeps.ts` 扩展 `fetchLatestRound`、`applyLatestRoundContext(descriptor)`、`abandonUnfinishedFlow`；`applyLatestRoundContext` 全部逻辑由 `useLatestRound.ts` 的 `createLatestRoundContextApplier(ctx)` 工厂承载（设置 `parallelMode`、平台/主题、`parallelAllSelected`、同步 flow 投影），`DiscoveryView.vue` 仅保留一行依赖注入 wiring，不在 1203 行超红线 View 内追加状态判断/分支逻辑（1 行 wiring 与删可见 caption 抵消净行数，该 1 行 wiring 例外已获产品确认）；`returnToLatest` 固定协议：
    1. 取最新轮描述符（失败则保持历史现场并提示，不静默回退 legacy）；取消激活进度展示，防重入。
    2. 应用上下文（模式/平台/flow 投影）并清历史模式（`exitHistoryWithoutRestoringRound` 语义保持）。
    3. `state="active"`：同步激活 Flow 投影后走既有 `unfinishedRoundStep` / 进度页导航；不拉旧结果。
    4. `state="completed"`：调用 `fetchLatestRoundResult(descriptor)`，直接按 `descriptor.flow_id` 经 `/api/flows/<flow_id>/results` 读取并校验 profile/flow_id 与请求纪元，不要求实时 `currentFlowId === flow_id`（兼容取消轮后的旧完成 Flow 与 legacy 虚拟 Flow）；写入结果、runIds、主题与双平台功能状态；`resultPlatformFilter="all"`、分类按既有默认，不恢复滚动/筛选/分类。
    5. `state="empty"`：清场并走既有空态/上传页落点。
  - **描述符 `flow_id` 是唯一当前轮行动绑定**：`/api/flows/current` 仅作实时投影返回同一真实 Flow；归档不改变操作权限，重抓/补筛等双平台能力沿用既有业务规则（可能创建/取消新轮），本 Spec 不新增/禁用能力，并在浏览器验收确认归档最新轮上入口与点击行为。
  - `fetchMergedLatestResult` 保留既有 `FetchLatestOutcome.kind` 体系并新增 `active`：`kind: "ok" | "active" | "empty" | "stale" | "failed"`；调用方为 `useDiscoveryTasks` 5 处（L240/418/913/1065/1090）+ `useDiscoveryResults` 的 `loadLatestResult`（L227）与 `returnToLatest`（L986）逐一适配——只有 `empty` 且无本地活体状态时 025 `maybeAutoStartNewRound` 才自动开新轮；`active` 不自动开新轮（走活体/进度恢复）；`failed` 报错且不重置；`stale` 保留既有请求过期语义；`ok` 按既有 `loadLatestResult` 加载；移除 `/api/latest-pipeline-result` 调用。
  - `useDiscoveryFlowCoordinator.deps.fetchFlowResults` 透传改为 `flow.fetchFlowResults(flowId)`（不再要求等于 `flow.flow.value.id`），使任意最新轮 Flow 可读取；`useDiscoveryParallelFlow.ts` 不改，其按 id 读取已支持 cache 键含 flow 对象（跨轮不串用）。
- **Rationale**：
  - 彻底消除两个根因：单平台历史把 `parallelMode` 置 false 后未复位；`currentFlowId` 投影为空触发旧单平台 latest 兜底。
  - 先同步投影/模式再计算 `liveStep` 与拉数，避免 active 场景 `unfinishedRoundStep` 读到旧投影；completed 按描述符 flow_id 直接校验，覆盖取消轮/legacy/归档轮；共享 `fetchMergedLatestResult` 的每个调用方语义明确，不破坏 025 顺延/恢复闸门。
  - 不恢复旧内容，不加状态记忆；保持 025 冷启动自动开始新一轮（`collapseFinishedRoundOnColdStart`）行为不变——冷启动仍可落 01 页等待新轮；只要用户查看最新/点「回到最新」，最新位按 050 规则展示最后完成轮（即使归档）。记录为明确边界，避免与既有 025 测试冲突。
- **Alternatives considered**：
  - 仅补一行 `parallelMode = true`：无法处理归档轮/取消轮/单平台最新，也去不掉 legacy 兜底，否决。
  - 恢复进历史前展示状态：用户明确拒绝多余复杂度，否决。
  - 改动 `FlowService.get_current_flow`：会影响后台活跃门禁与大量既有测试，且 `flow_service.py` 近 600 行预警线；改在路由层消费解析器更小、更清晰，否决。

## 决策 5：「本轮画像」浮窗悬停/聚焦区域覆盖按钮、空隙与浮窗

- **Decision**：在 `HistoryRoundProfile.vue`：
  - 浮窗打开期间渲染不可见桥接元素（绝对定位覆盖 `top: 100%` 起的 8px 间隙，宽度与浮窗对齐，属于同一外层容器），指针穿过间隙不触发容器 `mouseleave`；
  - 外层容器统一处理 hover/focus-within：`mouseenter` 立即打开；`mouseleave` 启动约 150ms 关闭定时器，重新进入按钮/桥接/浮窗取消；`focusin` 打开；`focusout` 仅当焦点移出容器且不在悬停中才关闭；
  - 浮窗加 `tabindex="0"` 可聚焦、可用滚轮/键盘滚动；Esc 关闭；移除触发按钮上点击浮窗内容即关闭的裸 `@blur="open=false"`；
  - 保持既有视觉样式、`data-testid` 与无障碍属性；移动端 `position: fixed` 分支保留可聚焦行为。
- **Rationale**：当前 8px 空隙无元素，离开触发按钮即 `mouseleave` → `v-if` 卸载浮窗，虽有 `overflow-y:auto` 也到不了/留不住；桥接 + 关闭延迟 + focus-within 覆盖鼠标斜穿、点击滚动条、键盘用户，无持续轮询。
- **Alternatives considered**：只让浮窗 `top:100%` 贴合（改变视觉且斜向仍闪断）；只加关闭延迟（停在空隙超过延迟仍关闭），否决。

## 决策 6：聚合流程卡悬停亮边框复用单平台既有选择器与参数

- **Decision**：在 `ResultHistoryDrawer.vue` 原地扩展现有 `.history-round-row:hover` 的 `border-color` 规则选择器（当前无 transition 属性，不虚构过渡），加入卡片级 `.history-flow-card:hover`（以及必要时的 focus-within/卡片级规则）共用 `var(--brand-edge)`；注意聚合流程内的 `.history-round-row.history-flow-track-line` 把 border 设为 0，真正需要高亮的是 `.history-flow-card` 卡片级边框；不新增成块 CSS 行、不改 JS/DOM/点击行为。
- **Rationale**：单平台历史行已有 `border-color: brand-edge` 悬停亮边框；文件 1185 行已接近 1200 红线，按 VI 不得继续增长，原地扩展选择器同时满足视觉一致与行数门禁。
- **Alternatives considered**：新增选中态 JS/state（超需求）；复制一份新 CSS 规则块（增加行数越红线），否决。

## 决策 7：其余两项纯展示小改

- **删除可见「新任务目标」**：仅删除 `DiscoveryView.vue` 的 `platform-segment-caption` span 与 `styles.css` 对应样式；保留 `aria-label="新任务目标平台"`、按钮 `aria-label="新任务目标：…"`、`title` 原内容；更新 `DiscoveryView.spec.ts` 可见文案断言并保留无障碍/提示断言。
- **04 页筛选顺序**：仅调整 `JobWorkspace.vue` `PLATFORM_FILTER_OPTIONS` 为 `all → boss → zhilian`；`JobWorkspace.spec.ts` 增加顺序断言；不影响筛选/导出。
